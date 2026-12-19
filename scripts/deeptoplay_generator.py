import os
import json
import re
from pathlib import Path
from urllib.parse import urlparse

# ==================================
# DEEPTO PLAYLIST GENERATOR
# MADE BY KALLYAN BISWAS
# ==================================

OUTPUT = Path("movie/deeptoplay/kb.m3u")

SOURCE = Path(
    "movie/deeptoplay/authorized.json"
)

API_URL = os.getenv("DEEPTO_API_URL", "")

API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "")

LOGO = (
    "https://raw.githubusercontent.com/Mrbotrx/"
    "Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

PERMANENT_VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/"
    "refs/heads/main/IPTV_LINKS_VIDEO.mp4"
)

FACEBOOK = "www.Facebook.com/kallyan.biswas.29"

TELEGRAM = "https://t.me/iptvlinksm3u8"

TELEGRAM_GROUP = (
    "https://t.me/+3jQXyzee8EBiMjE1"
)


def clean(value):

    value = str(value or "")

    value = value.replace('"', "'")

    value = re.sub(r"[\r\n]+", " ", value)

    return value.strip()


def valid_url(url):

    try:

        parsed = urlparse(url)

        return (
            parsed.scheme == "https"
            and bool(parsed.netloc)
        )

    except Exception:

        return False


def load_movies():

    if not SOURCE.exists():

        return []

    with open(
        SOURCE,
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    if not isinstance(data, list):

        raise ValueError(
            "authorized.json must contain a list"
        )

    return data


def generate():

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    movies = load_movies()

    entries = []

    seen = set()

    # ==================================
    # PERMANENT CHANNEL
    # ==================================

    entries.append(
        f'''#EXTINF:-1 tvg-id=""
tvg-name="IPTV LINKS"
tvg-logo="{LOGO}"
group-title="IPTV",IPTV LINKS
{PERMANENT_VIDEO}'''
    )

    seen.add(PERMANENT_VIDEO)

    # ==================================
    # MOVIES
    # ==================================

    for movie in movies:

        if not isinstance(movie, dict):

            continue

        title = clean(movie.get("title"))

        url = clean(movie.get("url"))

        logo = clean(movie.get("logo"))

        subtitle = clean(
            movie.get("subtitle")
        )

        group = clean(
            movie.get("group", "Movies")
        )

        if not title or not valid_url(url):

            continue

        if url in seen:

            continue

        if logo and not valid_url(logo):

            logo = ""

        if subtitle and not valid_url(subtitle):

            subtitle = ""

        path = urlparse(url).path.lower()

        if path.endswith(".m3u8"):

            media_type = "HLS"

        elif path.endswith(".mp4"):

            media_type = "MP4"

        else:

            continue

        entry = (
            f'#EXTINF:-1 '
            f'tvg-name="{title}" '
            f'tvg-logo="{logo}" '
            f'group-title="{group}",'
            f'{title} [{media_type}]\n'
        )

        if subtitle:

            entry += (
                f'#EXTVLCOPT:sub-file={subtitle}\n'
            )

        entry += url

        entries.append(entry)

        seen.add(url)

    # ==================================
    # HEADER
    # ==================================

    total = len(entries)

    header = f"""#EXTM3U
# =====================================
# DEEPTO PLAYLIST KB
# TOTAL CONTENTS: {total}
# MADE BY: KALLYAN BISWAS
# FACEBOOK: {FACEBOOK}
# TELEGRAM: {TELEGRAM}
# TELEGRAM GROUP: {TELEGRAM_GROUP}
# UPDATE: AUTOMATIC DAILY
# PERMANENT CHANNEL: IPTV LINKS
# =====================================
"""

    OUTPUT.write_text(
        header + "\n".join(entries) + "\n",
        encoding="utf-8"
    )

    print("================================")
    print("DEEPTO PLAYLIST GENERATOR")
    print("================================")

    print("Total:", total)

    print("Output:", OUTPUT)

    print("Status: SUCCESS")


if __name__ == "__main__":

    generate()
