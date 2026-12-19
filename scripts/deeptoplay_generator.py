import os
import json
import requests

from pathlib import Path
from urllib.parse import urlparse

# =====================================
# DEEPTO PLAYLIST GENERATOR
# MADE BY KALLYAN BISWAS
# =====================================

API_URL = os.getenv("DEEPTO_API_URL", "")
API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "")

OUTPUT = Path("movie/deeptoplay/kb.m3u")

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
TELEGRAM_GROUP = "https://t.me/+3jQXyzee8EBiMjE1"

TIMEOUT = 30
MAX_PAGES = 1000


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
        "User-Agent": "KB-Playlist-Generator/1.0"
    })

    if API_TOKEN:
        session.headers["Authorization"] = (
            f"Bearer {API_TOKEN}"
        )

    return session


def scan_catalog(session):

    if not API_URL:
        raise RuntimeError(
            "DEEPTO_API_URL is not configured"
        )

    current_url = API_URL

    visited = set()
    catalog = []

    for page in range(MAX_PAGES):

        if not valid_url(current_url):
            raise RuntimeError(
                "Invalid pagination URL"
            )

        if current_url in visited:
            break

        visited.add(current_url)

        response = session.get(
            current_url,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data, dict):
            raise RuntimeError(
                "Unexpected API response"
            )

        sections = data.get("sections", [])

        if isinstance(sections, list):

            for section in sections:

                if not isinstance(section, dict):
                    continue

                items = section.get("items", [])

                if not isinstance(items, list):
                    continue

                for item in items:

                    if isinstance(item, dict):
                        catalog.append(item)

        paginator = data.get(
            "sections_paginator", {}
        )

        links = paginator.get("links", {})

        next_url = links.get("next")

        if not next_url:
            break

        current_url = next_url

    return catalog


def select_poster(item):

    return (
        item.get("poster")
        or item.get("tv_cover")
        or item.get("thumbnail")
        or item.get("thumbnail_background")
        or ""
    )


def build_metadata(item):

    return {
        "id": item.get("id"),
        "title": item.get("title", ""),
        "type": item.get("type", ""),
        "language": item.get("language", ""),
        "poster": select_poster(item),
        "content_access": item.get(
            "content_access"
        ),
        "clips": len(item.get("clips", []))
    }


def main():

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    session = get_session()

    catalog = scan_catalog(session)

    print("Catalog items:", len(catalog))

    metadata = []

    for item in catalog:

        metadata.append(
            build_metadata(item)
        )

    # Keep catalog metadata separate from
    # authorized stream publication.

    metadata_path = OUTPUT.parent / "catalog.json"

    metadata_path.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    header = f"""#EXTM3U
# PLAYLIST: DEEPTO PLAY KB
# MADE BY: KALLYAN BISWAS
# FACEBOOK: {FACEBOOK}
# TELEGRAM: {TELEGRAM}
# TELEGRAM GROUP: {TELEGRAM_GROUP}
# CATALOG ITEMS: {len(metadata)}
# UPDATE: DAILY
"""

    permanent = f"""
#EXTINF:-1 tvg-id="" tvg-name="IPTV LINKS" tvg-logo="{LOGO}" group-title="IPTV",IPTV LINKS
{PERMANENT_VIDEO}
"""

    OUTPUT.write_text(
        header + permanent,
        encoding="utf-8"
    )

    print("==============================")
    print("DEEPTO GENERATOR SUCCESS")
    print("Catalog:", len(metadata))
    print("Output:", OUTPUT)
    print("==============================")


if __name__ == "__main__":
    main()
