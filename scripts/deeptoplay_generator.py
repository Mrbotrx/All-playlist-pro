import os
import re
import json
import requests

from pathlib import Path
from urllib.parse import urlparse

# ==========================================
# DEEPTO PLAY ADVANCED CATALOG GENERATOR
# MADE BY KALLYAN BISWAS
# ==========================================

API_URL = os.getenv("DEEPTO_API_URL", "")
API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "")

OUTPUT = Path("movie/deeptoplay/kb.m3u")
CATALOG = Path("movie/deeptoplay/catalog.json")

MAX_PAGES = 1000
TIMEOUT = 30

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
GROUP = "https://t.me/+3jQXyzee8EBiMjE1"


def clean(value):

    value = str(value or "")

    return re.sub(
        r"[\r\n]+",
        " ",
        value
    ).strip()


def valid_url(url):

    if not isinstance(url, str):
        return False

    parsed = urlparse(url)

    return (
        parsed.scheme == "https"
        and bool(parsed.netloc)
    )


def get_session():

    session = requests.Session()

    session.headers.update({
        "Accept": "application/json",
        "User-Agent": "KB-Deepto-Catalog/1.0"
    })

    if API_TOKEN:

        session.headers["Authorization"] = (
            f"Bearer {API_TOKEN}"
        )

    return session


def scan_pages(session):

    if not API_URL:

        raise RuntimeError(
            "DEEPTO_API_URL missing"
        )

    current = API_URL

    visited = set()
    records = []

    for page in range(MAX_PAGES):

        if not valid_url(current):

            raise RuntimeError(
                "Invalid API pagination URL"
            )

        if current in visited:
            break

        visited.add(current)

        response = session.get(
            current,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            break

        sections = data.get(
            "sections",
            []
        )

        for section in sections:

            if not isinstance(section, dict):
                continue

            items = section.get(
                "items",
                []
            )

            for item in items:

                if not isinstance(item, dict):
                    continue

                content = item.get(
                    "content"
                )

                if isinstance(content, dict):

                    records.append(content)

                else:

                    records.append(item)

        paginator = data.get(
            "sections_paginator",
            {}
        )

        links = paginator.get(
            "links",
            {}
        )

        next_url = links.get("next")

        if not next_url:
            break

        current = next_url

    return records


def get_logo(item):

    return (
        item.get("poster")
        or item.get("tv_cover")
        or item.get("thumbnail")
        or item.get("poster_background")
        or item.get("thumbnail_background")
        or ""
    )


def build_catalog(records):

    output = []
    seen = set()

    for item in records:

        item_id = str(
            item.get("id", "")
        )

        if item_id in seen:
            continue

        seen.add(item_id)

        output.append({

            "id": item_id,

            "title": clean(
                item.get("title")
            ),

            "type": clean(
                item.get("type")
            ),

            "language": clean(
                item.get("language")
            ),

            "poster": get_logo(item),

            "content_access": item.get(
                "content_access"
            ),

            "release_date": item.get(
                "release_date"
            ),

            "route_uri": item.get(
                "route_uri"
            ),

            "clip_count": len(
                item.get("clips", [])
            )

        })

    return output


def write_playlist():

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    CATALOG.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    session = get_session()

    records = scan_pages(session)

    catalog = build_catalog(records)

    CATALOG.write_text(
        json.dumps(
            catalog,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    # Permanent channel first.
    permanent = (
        f'#EXTINF:-1 tvg-id="" '
        f'tvg-name="IPTV LINKS" '
        f'tvg-logo="{LOGO}" '
        f'group-title="IPTV",IPTV LINKS\n'
        f'{PERMANENT_VIDEO}'
    )

    header = f"""#EXTM3U
# =====================================
# DEEPTO PLAY KB
# MADE BY: KALLYAN BISWAS
# FACEBOOK: {FACEBOOK}
# TELEGRAM: {TELEGRAM}
# TELEGRAM GROUP: {GROUP}
# TOTAL CATALOG: {len(catalog)}
# UPDATE: DAILY AUTOMATIC
# =====================================
"""

    OUTPUT.write_text(
        header + "\n" + permanent + "\n",
        encoding="utf-8"
    )

    print("================================")
    print("DEEPTO PLAY GENERATOR")
    print("================================")
    print("Catalog:", len(catalog))
    print("Playlist:", OUTPUT)
    print("Status: SUCCESS")


if __name__ == "__main__":

    write_playlist()
