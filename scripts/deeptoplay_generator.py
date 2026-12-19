#!/usr/bin/env python3

# ============================================================
# KB DEEPToPLAY ADVANCED GENERATOR
# MADE BY : KALLYAN BISWAS
# Repository: Mrbotrx/All-playlist-pro
# ============================================================

import os
import re
import sys
import json
import time
import base64
import logging
from urllib.parse import urljoin, urlparse

import requests


# ============================================================
# CONFIG
# ============================================================

API_URL = os.getenv("DEEPTO_API_URL", "").strip()
API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "").strip()

OUTPUT_FILE = "movie/deeptoplay/kb.m3u"

MAX_PAGES = 500
TIMEOUT = 45

IPTV_LOGO = (
    "https://raw.githubusercontent.com/"
    "Mrbotrx/Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

IPTV_VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/"
    "refs/heads/main/IPTV_LINKS_VIDEO.mp4"
)

FACEBOOK = "https://www.facebook.com/kallyan.biswas.29"

TELEGRAM = "https://t.me/iptvlinksm3u8"

TELEGRAM_GROUP = "https://t.me/+3jQXyzee8EBiMjE1"

NOTICE = "সব সময় app এ কাজ চলছে আরো ভালো কিছু পাবেন।"


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("KB-DEEPTO")


# ============================================================
# HTTP SESSION
# ============================================================

session = requests.Session()

session.headers.update({
    "User-Agent": "KB-DeepToPlay-Generator/4.0",
    "Accept": "application/json",
    "Connection": "keep-alive"
})

if API_TOKEN:
    session.headers["Authorization"] = (
        f"Bearer {API_TOKEN}"
    )


# ============================================================
# GLOBAL
# ============================================================

CHANNELS = []

SEEN_URLS = set()

SEEN_CONTENT = set()

SEEN_PAGES = set()

STATS = {
    "pages": 0,
    "sections": 0,
    "items": 0,
    "clips": 0,
    "duplicates": 0,
    "invalid": 0,
    "hls": 0,
    "mp4": 0
}


# ============================================================
# CLEANER
# ============================================================

def clean(value):

    if value is None:
        return ""

    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            ensure_ascii=False
        )

    return str(value).strip()


def normalize_url(value):

    if not isinstance(value, str):
        return ""

    value = value.strip()

    match = re.search(
        r"\]\((https?://[^)]+)\)",
        value
    )

    if match:
        value = match.group(1)

    return value.strip()


def valid_url(value):

    if not value:
        return False

    parsed = urlparse(value)

    return (
        parsed.scheme in ("http", "https")
        and bool(parsed.netloc)
    )


# ============================================================
# MEDIA VALIDATION
# ============================================================

def media_type(url):

    if not valid_url(url):
        return ""

    path = urlparse(url).path.lower()

    if path.endswith(".m3u8"):
        return "HLS"

    if path.endswith(".mp4"):
        return "MP4"

    if path.endswith(".m4v"):
        return "MP4"

    if path.endswith(".mpd"):
        return "DASH"

    return ""


# ============================================================
# IMAGE FIELDS
# ============================================================

IMAGE_FIELDS = [
    "lg_image",
    "sm_image",
    "tv_cover",
    "thumbnail_background",
    "poster_background",
    "thumbnail",
    "thumbnail2",
    "poster",
    "poster2",
    "poster_animated",
    "mnemonic",
    "gif"
]


def extract_logo(item):

    if not isinstance(item, dict):
        return ""

    for field in IMAGE_FIELDS:

        value = normalize_url(
            item.get(field)
        )

        if valid_url(value):
            return value

    return ""


# ============================================================
# COMPLETE METADATA
# ============================================================

def get_metadata(item):

    content = item.get("content", {})

    if not isinstance(content, dict):
        content = {}

    return {
        "id": item.get("id"),

        "title": item.get("title"),

        "classname": item.get("classname"),

        "route_uri": item.get("route_uri"),

        "content_id": item.get("content_id"),

        "content_type": item.get("content_type"),

        "template": item.get("template"),

        "feature_clip": item.get("feature_clip"),

        "content": content,

        "all_images": {
            field: (
                content.get(field)
                or item.get(field)
            )
            for field in IMAGE_FIELDS
        },

        "description": content.get("description"),

        "language": content.get("language"),

        "release_date": content.get("release_date"),

        "publish_date": content.get("publish_date"),

        "duration": content.get("duration"),

        "type": content.get("type"),

        "slug": content.get("slug"),

        "episode_number": content.get("episode_number"),

        "season_id": content.get("season_id"),

        "series_id": content.get("series_id"),

        "subtitles": content.get("subtitles", []),

        "clips": content.get("clips", []),

        "sprite": content.get("sprite"),

        "access_control": content.get("access_control"),

        "content_access": content.get("content_access"),

        "content_access_label": content.get(
            "content_access_label"
        ),

        "ad_campaign": content.get("ad_campaign"),

        "original_api_item": item
    }


# ============================================================
# RECURSIVE MEDIA EXTRACTION
# ============================================================

MEDIA_KEYS = {
    "url",
    "video_url",
    "stream_url",
    "hls_url",
    "playback_url",
    "manifest_url"
}


def extract_media(data):

    found = []

    if isinstance(data, dict):

        for key, value in data.items():

            if key.lower() in MEDIA_KEYS:

                url = normalize_url(value)

                if media_type(url):
                    found.append(url)

            elif isinstance(value, (dict, list)):

                found.extend(
                    extract_media(value)
                )

    elif isinstance(data, list):

        for item in data:

            found.extend(
                extract_media(item)
            )

    return list(dict.fromkeys(found))


# ============================================================
# ADD CONTENT
# ============================================================

def add_content(title, url, logo, metadata):

    global CHANNELS

    url = normalize_url(url)

    kind = media_type(url)

    if not kind:

        STATS["invalid"] += 1
        return

    if url in SEEN_URLS:

        STATS["duplicates"] += 1
        return

    SEEN_URLS.add(url)

    if kind == "HLS":
        STATS["hls"] += 1

    elif kind == "MP4":
        STATS["mp4"] += 1

    CHANNELS.append({
        "title": clean(title),
        "url": url,
        "logo": logo,
        "type": kind,
        "metadata": metadata
    })

    log.info(
        "ADDED [%s]: %s",
        kind,
        title
    )


# ============================================================
# PROCESS API ITEM
# ============================================================

def process_item(item):

    if not isinstance(item, dict):
        return

    STATS["items"] += 1

    content = item.get("content", {})

    if not isinstance(content, dict):
        content = {}

    title = (
        clean(content.get("title"))
        or clean(item.get("title"))
        or "Unknown Content"
    )

    content_id = (
        str(item.get("content_id") or "")
        or str(item.get("id") or "")
    )

    if content_id:
        SEEN_CONTENT.add(content_id)

    logo = (
        extract_logo(content)
        or extract_logo(item)
    )

    metadata = get_metadata(item)

    # Main video URLs
    urls = extract_media(item)

    for url in urls:

        add_content(
            title,
            url,
            logo,
            metadata
        )

    # Clips
    clips = content.get("clips", [])

    if isinstance(clips, list):

        for clip in clips:

            if not isinstance(clip, dict):
                continue

            STATS["clips"] += 1

            clip_title = (
                clean(clip.get("title"))
                or title
            )

            clip_url = normalize_url(
                clip.get("url")
            )

            clip_metadata = {
                **metadata,
                "clip": clip
            }

            add_content(
                clip_title,
                clip_url,
                logo,
                clip_metadata
            )


# ============================================================
# PROCESS SECTIONS
# ============================================================

def process_response(data):

    if not isinstance(data, dict):
        return

    sections = data.get("sections", [])

    if not isinstance(sections, list):
        return

    for section in sections:

        if not isinstance(section, dict):
            continue

        STATS["sections"] += 1

        section_title = clean(
            section.get("title")
        )

        log.info(
            "SECTION: %s",
            section_title
        )

        items = section.get("items", [])

        if isinstance(items, list):

            for item in items:
                process_item(item)


# ============================================================
# PAGINATION
# ============================================================

def get_next_url(data, current_url):

    if not isinstance(data, dict):
        return None

    paginator = data.get(
        "sections_paginator",
        {}
    )

    if not isinstance(paginator, dict):
        paginator = {}

    links = paginator.get("links", {})

    if not isinstance(links, dict):
        links = {}

    next_url = (
        links.get("next")
        or paginator.get("next_page_url")
    )

    if not next_url:
        return None

    next_url = urljoin(
        current_url,
        str(next_url)
    )

    return next_url


# ============================================================
# API FETCH
# ============================================================

def fetch_api():

    if not API_URL:

        raise RuntimeError(
            "DEEPTO_API_URL Secret is missing."
        )

    current_url = API_URL

    for page in range(1, MAX_PAGES + 1):

        if not current_url:
            break

        if current_url in SEEN_PAGES:

            log.warning(
                "Duplicate pagination detected."
            )

            break

        SEEN_PAGES.add(current_url)

        log.info(
            "FETCHING PAGE: %s",
            page
        )

        response = session.get(
            current_url,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        try:
            data = response.json()

        except ValueError:

            raise RuntimeError(
                "Invalid JSON response from API."
            )

        STATS["pages"] += 1

        process_response(data)

        current_url = get_next_url(
            data,
            current_url
        )

        log.info(
            "PAGE %s COMPLETE | CONTENT %s",
            page,
            len(CHANNELS)
        )

        time.sleep(0.3)

    if STATS["pages"] == 0:

        raise RuntimeError(
            "No API pages received."
        )


# ============================================================
# HEADER
# ============================================================

def build_header():

    return [
        "#EXTM3U",

        "# =====================================",

        "# KB DEEPToPLAY",

        "# MADE BY : KALLYAN BISWAS",

        f"# FACEBOOK : {FACEBOOK}",

        f"# TELEGRAM : {TELEGRAM}",

        f"# TELEGRAM GROUP : {TELEGRAM_GROUP}",

        f"# NOTICE : {NOTICE}",

        f"# TOTAL CONTENT : {len(CHANNELS)}",

        "# =====================================",

        ""
    ]


# ============================================================
# PERMANENT CHANNEL
# ============================================================

def permanent_channel():

    return [
        '#EXTINF:-1 tvg-id="" '
        'tvg-name="IPTV LINKS" '
        f'tvg-logo="{IPTV_LOGO}" '
        'group-title="IPTV",IPTV LINKS',

        IPTV_VIDEO,

        ""
    ]


# ============================================================
# METADATA ENCODING
# ============================================================

def encode_metadata(metadata):

    raw = json.dumps(
        metadata,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str
    )

    return base64.b64encode(
        raw.encode("utf-8")
    ).decode("ascii")


# ============================================================
# EXPORT PLAYLIST
# ============================================================

def export_playlist():

    directory = os.path.dirname(
        OUTPUT_FILE
    )

    os.makedirs(
        directory,
        exist_ok=True
    )

    lines = build_header()

    lines.extend(
        permanent_channel()
    )

    for channel in CHANNELS:

        title = channel["title"]

        title = title.replace('"', "'")

        title = title.replace("\n", " ")

        logo = channel["logo"].replace(
            '"', "%22"
        )

        metadata = encode_metadata(
            channel["metadata"]
        )

        lines.append(
            f'#EXTINF:-1 '
            f'tvg-name="{title}" '
            f'tvg-logo="{logo}" '
            f'group-title="DEEPTO PLAY",'
            f'{title}'
        )

        # Standard player-compatible URL immediately follows EXTINF.
        lines.append(
            channel["url"]
        )

        # Complete original API metadata.
        lines.append(
            "#KB-METADATA:" + metadata
        )

        lines.append("")

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            "\n".join(lines)
        )

        file.write("\n")

    log.info(
        "PLAYLIST SAVED: %s",
        OUTPUT_FILE
    )


# ============================================================
# STATISTICS
# ============================================================

def show_statistics():

    print("\n")
    print("=" * 50)

    print("KB DEEPToPLAY GENERATOR")

    print("=" * 50)

    for key, value in STATS.items():

        print(
            f"{key.upper():20}: {value}"
        )

    print(
        f"{'TOTAL CONTENT':20}: {len(CHANNELS)}"
    )

    print(
        f"{'OUTPUT':20}: {OUTPUT_FILE}"
    )

    print("=" * 50)


# ============================================================
# MAIN
# ============================================================

def main():

    print("\n")
    print("KB DEEPToPLAY ADVANCED GENERATOR")
    print("MADE BY : KALLYAN BISWAS")
    print("-" * 50)

    fetch_api()

    if not CHANNELS:

        raise RuntimeError(
            "No playable media found."
        )

    export_playlist()

    show_statistics()

    print("\nGENERATION SUCCESS!")


if __name__ == "__main__":

    try:

        main()

    except Exception:

        log.exception(
            "GENERATOR FAILED"
        )

        sys.exit(1)
