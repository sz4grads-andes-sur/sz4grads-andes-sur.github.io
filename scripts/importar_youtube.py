#!/usr/bin/env python3
"""Crea una ficha en content/events/ por cada video nuevo del canal de YouTube.

Uso: python3 scripts/importar_youtube.py
Lee el feed RSS del canal (últimos ~15 videos) y omite los que ya están en el sitio.
Solo importa videos cuyo título empieza con "[...]" (ej. "[CyS]", "[Ciclo de Charlas 2025]"),
para no meter Shorts ni avisos en Charlas.
"""
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_ID = "UCDrr6Z-kAIXjAyR5B2rSm0g"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
EVENTS = Path(__file__).resolve().parent.parent / "content" / "events"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
      "media": "http://search.yahoo.com/mrss/"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:60].rstrip("-")


def parse_title(raw):
    """'[CyS] Título - Expositora' o '[Ciclo de Charlas 2025] Expositora | Título' -> (serie, título, expositor)."""
    m = re.match(r"\s*\[([^\]]+)\]\s*(.*)", raw)
    if not m:
        return None
    tag, rest = m.groups()
    series = "Ciencia y Sociedad" if re.search(r"cys|ciencia", tag, re.I) else re.sub(r"\s*\d{4}$", "", tag).strip()
    if " | " in rest:
        speaker, title = rest.split(" | ", 1)
    elif " - " in rest:
        title, speaker = rest.rsplit(" - ", 1)
    else:
        title, speaker = rest, ""
    return series, title.strip(), re.sub(r"^(Dr|Dra|Mg|Msc)\.?\s+", "", speaker.strip(), flags=re.I)


def yaml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def existing_ids():
    ids = set()
    for f in EVENTS.glob("*/index.md"):
        ids.update(re.findall(r"(?:watch\?v=|embed/)([A-Za-z0-9_-]{11})", f.read_text(encoding="utf8")))
    return ids


def page(vid, date, series, title, speaker, desc):
    year = date[:4]
    summary = " · ".join(x for x in (speaker, series) if x)
    desc = re.sub(r"(https?://\S+?)([.,;)]?)(\s|$)", r"<\1>\2\3", desc.strip())  # enlaces clicables
    return f"""---
title: {yaml_str(title)}
summary: {yaml_str(summary)}
date: '{date}'
event_name: {yaml_str(series)}
location: Online (YouTube)
event_start: '{date}'  # fecha de publicación del video
event_end: '{date}'
event_all_day: false
tags: [{yaml_str(year)}, {yaml_str(series)}]
image:
  caption: ''
  focal_point: Smart
links:
  - icon: brands/youtube
    name: Ver en YouTube
    url: https://www.youtube.com/watch?v={vid}
---

<div style="position:relative;padding-bottom:56.25%;height:0;overflow:hidden;border-radius:0.75rem">
  <iframe src="https://www.youtube-nocookie.com/embed/{vid}" title={yaml_str(title)} style="position:absolute;top:0;left:0;width:100%;height:100%;border:0" allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen loading="lazy"></iframe>
</div>

{f"**Expositor/a:** {speaker}" if speaker else ""}

{desc}
"""


def main():
    root = ET.fromstring(get(FEED))
    have = existing_ids()
    created = 0
    for e in root.findall("a:entry", NS):
        vid = e.find("yt:videoId", NS).text
        raw = e.find("a:title", NS).text or ""
        parsed = parse_title(raw)
        if vid in have or not parsed:
            continue
        series, title, speaker = parsed
        date = e.find("a:published", NS).text[:19] + "Z"
        desc = e.find("media:group/media:description", NS).text or ""
        surname = speaker.split()[-2] if len(speaker.split()) > 2 else (speaker.split() or [""])[-1]
        d = EVENTS / slugify(f"{surname} {title}")
        if d.exists():
            d = d.with_name(d.name + "-" + vid.lower())
        d.mkdir(parents=True)
        (d / "index.md").write_text(page(vid, date, series, title, speaker, desc), encoding="utf8")
        for q in ("maxresdefault", "hqdefault"):
            try:
                (d / "featured.jpg").write_bytes(get(f"https://i.ytimg.com/vi/{vid}/{q}.jpg"))
                break
            except Exception:
                pass
        print(f"Creado: {d.relative_to(EVENTS.parent.parent)}  ({raw})")
        created += 1
    print(f"{created} video(s) nuevo(s).")


if __name__ == "__main__":
    # ponytail: self-check del parser de títulos; corre con `python3 scripts/importar_youtube.py --test`
    if sys.argv[1:] == ["--test"]:
        assert parse_title("[CyS] La música - Francisca Vergara P.") == ("Ciencia y Sociedad", "La música", "Francisca Vergara P.")
        assert parse_title("[Ciclo de Charlas 2025] Dr. Gabriela Badi | Conocer volcanes") == ("Ciclo de Charlas", "Conocer volcanes", "Gabriela Badi")
        assert parse_title("Short sin etiqueta") is None
        assert slugify("Rodríguez Cartografía y percepción") == "rodriguez-cartografia-y-percepcion"
        print("ok")
    else:
        main()
