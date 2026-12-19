import json
import os
from pathlib import Path
from urllib.parse import urlparse

OUTPUT = Path("movie/deeptoplay/kb.m3u")
SOURCE = Path("movie/deeptoplay/authorized.json")

LOGO = (
    "https://raw.githubusercontent.com/Mrbotrx/"
    "Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

PERMANENT_VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/refs/heads/"
    "main/IPTV_LINKS_VIDEO.mp4"
)

def valid_url(url):
    try:
        p = urlparse(url)
        return p.scheme == "https" and bool(p.netloc)
    except Exception:
        return False

def main():

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    if SOURCE.exists():
        with open(SOURCE, encoding="utf-8") as f:
            movies = json.load(f)
    else:
        movies = []

    entries = []
    seen = set()

    # Permanent channel first
    entries.append(
        '#EXTINF:-1 tvg-id="" tvg-name="IPTV LINKS" '
        f'tvg-logo="{LOGO}" group-title="IPTV",IPTV LINKS\n'
        f'{PERMANENT_VIDEO}'
    )

    seen.add(PERMANENT_VIDEO)

    for movie in movies:

        title = str(movie.get("title", "Unknown")).strip()
        url = str(movie.get("url", "")).strip()
        logo = str(movie.get("logo", "")).strip()
        subtitle = str(movie.get("subtitle", "")).strip()
        group = str(movie.get("group", "Movies")).strip()

        if not title or not valid_url(url):
            continue

        if url in seen:
            continue

        path = urlparse(url).path.lower()

        if not (
            path.endswith(".m3u8")
            or path.endswith(".mp4")
        ):
            continue

        if logo and not valid_url(logo):
            logo = ""

        if subtitle and not valid_url(subtitle):
            subtitle = ""

        title = title.replace('"', "'")
        group = group.replace('"', "'")

        entry = (
            f'#EXTINF:-1 tvg-name="{title}" '
            f'tvg-logo="{logo}" '
            f'group-title="{group}",{title}\n'
        )

        if subtitle:
            entry += f'#EXTVLCOPT:sub-file={subtitle}\n'

        entry += url

        entries.append(entry)
        seen.add(url)

    count = len(entries)

    header = f"""#EXTM3U
# PLAYLIST: DEEPTOPLAY KB
# TOTAL CONTENTS: {count}
# MADE BY: KALLYAN BISWAS
# FACEBOOK: www.Facebook.com/kallyan.biswas.29
# TELEGRAM: https://t.me/iptvlinksm3u8
# TELEGRAM GROUP: https://t.me/+3jQXyzee8EBiMjE1
# AUTO UPDATE: DAILY
# PERMANENT CHANNEL: IPTV LINKS
"""

    OUTPUT.write_text(
        header + "\n".join(entries) + "\n",
        encoding="utf-8"
    )

    print("================================")
    print("DEEPTO PLAYLIST GENERATOR")
    print("================================")
    print("Total contents:", count)
    print("Output:", OUTPUT)
    print("Status: SUCCESS")

if __name__ == "__main__":
    main()
