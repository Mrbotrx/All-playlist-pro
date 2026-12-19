import os
import re
import json
import base64
import logging
from urllib.parse import urlparse
from collections import deque

import requests


# =====================================================
# CONFIG
# =====================================================

API_URL = os.getenv("DEEPTO_API_URL", "").strip()
API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "").strip()

OUTPUT_FILE = "movie/deeptoplay/kb.m3u"

TIMEOUT = 45
MAX_PAGES = 10000

HEADERS = {
    "User-Agent": "Mozilla/5.0 DeepToPlay-Playlist-Generator",
    "Accept": "application/json",
}

if API_TOKEN:
    HEADERS["Authorization"] = f"Bearer {API_TOKEN}"


# =====================================================
# LOGGING
# =====================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("DEEPTO")


# =====================================================
# SESSION
# =====================================================

session = requests.Session()
session.headers.update(HEADERS)

CHANNELS = []
SEEN_STREAMS = set()
SEEN_PAGES = set()


# =====================================================
# URL HELPERS
# =====================================================

def normalize_url(value):

    if not isinstance(value, str):
        return ""

    value = value.strip()

    # Markdown URL support
    match = re.search(r"https?://[^\s)\]]+", value)

    if match:
        value = match.group(0)

    value = value.strip('"\' ')

    return value


def is_media_url(url):

    url = normalize_url(url)

    if not url.startswith(("http://", "https://")):
        return False

    path = urlparse(url).path.lower()

    extensions = (
        ".m3u8",
        ".mp4",
        ".m4v",
        ".mpd",
    )

    return any(path.endswith(ext) for ext in extensions)


# =====================================================
# MEDIA EXTRACTION
# =====================================================

MEDIA_KEYS = {
    "url",
    "video_url",
    "stream_url",
    "hls_url",
    "playback_url",
    "manifest_url",
    "file_url",
    "source_url",
    "download_url",
}


def extract_media(data, results=None):

    if results is None:
        results = []

    if isinstance(data, dict):

        for key, value in data.items():

            key_lower = str(key).lower()

            if key_lower in MEDIA_KEYS:

                url = normalize_url(value)

                if is_media_url(url):
                    results.append(url)

            elif isinstance(value, (dict, list)):

                extract_media(value, results)

    elif isinstance(data, list):

        for item in data:
            extract_media(item, results)

    return list(dict.fromkeys(results))


# =====================================================
# METADATA
# =====================================================

def get_metadata(item):

    content = item.get("content", {})

    if not isinstance(content, dict):
        content = {}

    metadata = {
        "title": item.get("title") or content.get("title", "Unknown"),
        "content_type": item.get("content_type", ""),
        "type": content.get("type", ""),
        "slug": content.get("slug", ""),
        "language": content.get("language", ""),
        "description": content.get("description", ""),
        "route_uri": content.get("route_uri", ""),
        "release_date": content.get("release_date", ""),
        "publish_date": content.get("publish_date", ""),
        "content_access": content.get("content_access", ""),
        "duration": content.get("duration", ""),
        "episode_number": content.get("episode_number", ""),
        "series_id": content.get("series_id", ""),
        "season_id": content.get("season_id", ""),

        # Keep all image fields
        "images": {
            "tv_cover": content.get("tv_cover"),
            "thumbnail_background": content.get("thumbnail_background"),
            "poster_background": content.get("poster_background"),
            "thumbnail": content.get("thumbnail"),
            "poster": content.get("poster"),
            "mnemonic": content.get("mnemonic"),
        },

        # Keep full original content
        "original_content": content,
    }

    return metadata


# =====================================================
# PROCESS ITEM
# =====================================================

def process_item(item):

    if not isinstance(item, dict):
        return

    content = item.get("content", {})

    if not isinstance(content, dict):
        content = {}

    title = (
        item.get("title")
        or content.get("title")
        or "Unknown"
    )

    metadata = get_metadata(item)

    media_urls = []

    # Main content media
    media_urls.extend(extract_media(content))

    # Clips / trailers
    clips = content.get("clips", [])

    if isinstance(clips, list):

        for clip in clips:

            media_urls.extend(extract_media(clip))

    # Direct item media
    media_urls.extend(extract_media(item))

    media_urls = list(dict.fromkeys(media_urls))

    for stream_url in media_urls:

        if stream_url in SEEN_STREAMS:
            continue

        if not is_media_url(stream_url):
            continue

        SEEN_STREAMS.add(stream_url)

        CHANNELS.append({
            "title": title,
            "url": stream_url,
            "metadata": metadata,
        })

        log.info("FOUND: %s", title)


# =====================================================
# FIND SECTIONS
# =====================================================

def find_sections(data):

    found = []

    if isinstance(data, dict):

        sections = data.get("sections")

        if isinstance(sections, list):
            found.extend(sections)

        for key, value in data.items():

            if key == "sections":
                continue

            if isinstance(value, (dict, list)):
                found.extend(find_sections(value))

    elif isinstance(data, list):

        for item in data:
            found.extend(find_sections(item))

    return found


# =====================================================
# SCAN ALL ITEMS
# =====================================================

def scan_sections(data):

    sections = find_sections(data)

    for section in sections:

        if not isinstance(section, dict):
            continue

        items = section.get("items", [])

        if not isinstance(items, list):
            continue

        log.info(
            "SECTION: %s | ITEMS: %s",
            section.get("title", "Unknown"),
            len(items)
        )

        for item in items:
            process_item(item)


# =====================================================
# FIND NEXT PAGINATION URLS
# =====================================================

def find_next_urls(data, results=None):

    if results is None:
        results = []

    if isinstance(data, dict):

        for key, value in data.items():

            key_lower = str(key).lower()

            if key_lower == "next":

                # next can be a URL string
                if isinstance(value, str):

                    url = normalize_url(value)

                    if url.startswith(("http://", "https://")):
                        results.append(url)

                # next can also be an object
                elif isinstance(value, dict):

                    results.extend(
                        find_next_urls(value)
                    )

            elif isinstance(value, (dict, list)):

                results.extend(
                    find_next_urls(value)
                )

    elif isinstance(data, list):

        for item in data:

            results.extend(
                find_next_urls(item)
            )

    return list(dict.fromkeys(results))


# =====================================================
# FETCH API PAGE
# =====================================================

def fetch_page(url):

    log.info("FETCHING: %s", url)

    response = session.get(
        url,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    try:
        return response.json()

    except ValueError:

        log.error("API DID NOT RETURN VALID JSON")

        raise RuntimeError(
            "Invalid JSON response from API"
        )


# =====================================================
# FETCH ALL PAGINATION
# =====================================================

def fetch_all_pages():

    if not API_URL:
        raise RuntimeError(
            "DEEPTO_API_URL GitHub Secret is missing"
        )

    queue = deque([API_URL])

    page_number = 0

    while queue and page_number < MAX_PAGES:

        current_url = queue.popleft()

        if current_url in SEEN_PAGES:
            continue

        SEEN_PAGES.add(current_url)

        page_number += 1

        log.info(
            "========== PAGE %s ==========",
            page_number
        )

        data = fetch_page(current_url)

        if isinstance(data, dict):

            log.info(
                "API ROOT KEYS: %s",
                list(data.keys())
            )

        # Scan all sections and items
        before = len(CHANNELS)

        scan_sections(data)

        after = len(CHANNELS)

        log.info(
            "PAGE %s COMPLETE | NEW CONTENT: %s | TOTAL: %s",
            page_number,
            after - before,
            after
        )

        # Find every next pagination URL
        next_urls = find_next_urls(data)

        for next_url in next_urls:

            if next_url not in SEEN_PAGES:
                queue.append(next_url)

        log.info(
            "NEXT LINKS FOUND: %s",
            len(next_urls)
        )

    if queue:

        log.warning(
            "MAX PAGE LIMIT REACHED: %s",
            MAX_PAGES
        )

    log.info(
        "ALL PAGES SCANNED: %s",
        page_number
    )


# =====================================================
# EXPORT M3U
# =====================================================

def export_playlist():

    os.makedirs(
        os.path.dirname(OUTPUT_FILE),
        exist_ok=True
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("#EXTM3U\n")

        # Permanent first channel
        file.write(
            '#EXTINF:-1 tvg-id="" tvg-name="IPTV LINKS" '
            'tvg-logo="https://raw.githubusercontent.com/'
            'Mrbotrx/Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg" '
            'group-title="IPTV",IPTV LINKS\n'
        )

        file.write(
            "https://github.com/Mrbotrx/Mrbotrx/raw/refs/heads/main/"
            "IPTV_LINKS_VIDEO.mp4\n"
        )

        for channel in CHANNELS:

            title = str(channel["title"])

            title = title.replace("\n", " ").replace(",", " ")

            metadata_json = json.dumps(
                channel["metadata"],
                ensure_ascii=False
            )

            metadata_encoded = base64.b64encode(
                metadata_json.encode("utf-8")
            ).decode("ascii")

            file.write(
                f'#EXTINF:-1 group-title="DeepToPlay",{title}\n'
            )

            file.write(
                channel["url"] + "\n"
            )

            # Complete metadata, including all image fields
            file.write(
                "#KB-METADATA:" + metadata_encoded + "\n"
            )

    log.info("PLAYLIST EXPORTED: %s", OUTPUT_FILE)

    log.info("TOTAL CHANNELS: %s", len(CHANNELS))


# =====================================================
# MAIN
# =====================================================

def main():

    log.info("DEEPTO PLAY GENERATOR STARTED")

    fetch_all_pages()

    if not CHANNELS:

        raise RuntimeError(
            "No playable media found. "
            "Check API structure and media URL fields."
        )

    export_playlist()

    log.info("GENERATOR SUCCESS")


if __name__ == "__main__":

    try:
        main()

    except Exception:

        log.exception("GENERATOR FAILED")

        raiseraise
