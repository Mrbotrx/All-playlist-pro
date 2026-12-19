import os
import re
import json
import base64
import logging
import hashlib

from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, urljoin
from collections import deque

import requests


# ============================================================
#                    CONFIGURATION
# ============================================================

API_URL = os.getenv("DEEPTO_API_URL", "").strip()
API_TOKEN = os.getenv("DEEPTO_API_TOKEN", "").strip()

OUTPUT_FILE = "movie/deeptoplay/kb.m3u"

MAX_PAGES = 10000
TIMEOUT = 45

PLAYLIST_NAME = "DEEPTO PLAY"
GENERATOR_VERSION = "3.0"

CREATOR = "KALLYAN BISWAS"

FACEBOOK = "https://www.facebook.com/kallyan.biswas.29"

TELEGRAM_CHANNEL = "https://t.me/iptvlinksm3u8"

TELEGRAM_GROUP = "https://t.me/+3jQXyzee8EBiMjE1"

PERMANENT_LOGO = (
    "https://raw.githubusercontent.com/Mrbotrx/Mrbotrx/"
    "refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

PERMANENT_VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/refs/heads/main/"
    "IPTV_LINKS_VIDEO.mp4"
)

NOTICE = "সব সময় app এ কাজ চলছে আরো ভালো কিছু পাবেন।"


# ============================================================
#                       LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

log = logging.getLogger("DEEPTO-GENERATOR")


# ============================================================
#                       HTTP SESSION
# ============================================================

session = requests.Session()

session.headers.update({
    "User-Agent": "Mozilla/5.0 KBPRO DeepToPlay Generator",
    "Accept": "application/json",
})

if API_TOKEN:
    session.headers.update({
        "Authorization": f"Bearer {API_TOKEN}"
    })


# ============================================================
#                       GLOBAL DATA
# ============================================================

CHANNELS = []

SEEN_STREAMS = set()

SEEN_PAGES = set()

SEEN_ITEMS = set()


# ============================================================
#                       URL HELPERS
# ============================================================

def normalize_url(value):

    if not isinstance(value, str):
        return ""

    value = value.strip()

    match = re.search(
        r"https?://[^\s)\]\"']+",
        value
    )

    if match:
        value = match.group(0)

    return value.strip()


def is_http_url(url):

    return url.startswith(("http://", "https://"))


def is_media_url(url):

    url = normalize_url(url)

    if not is_http_url(url):
        return False

    path = urlparse(url).path.lower()

    extensions = (
        ".m3u8",
        ".mp4",
        ".m4v",
        ".mpd",
    )

    return path.endswith(extensions)


def media_format(url):

    path = urlparse(url).path.lower()

    if path.endswith(".m3u8"):
        return "HLS"

    if path.endswith(".mpd"):
        return "DASH"

    if path.endswith((".mp4", ".m4v")):
        return "MP4"

    return "UNKNOWN"


# ============================================================
#                     MEDIA EXTRACTION
# ============================================================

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
    "video",
    "playback",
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


# ============================================================
#                     METADATA EXTRACTION
# ============================================================

def get_metadata(item):

    content = item.get("content", {})

    if not isinstance(content, dict):
        content = {}

    metadata = {

        "title": (
            item.get("title")
            or content.get("title")
            or "Unknown"
        ),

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

        # All image fields

        "images": {

            "tv_cover": content.get("tv_cover"),

            "thumbnail_background": content.get(
                "thumbnail_background"
            ),

            "poster_background": content.get(
                "poster_background"
            ),

            "thumbnail": content.get("thumbnail"),

            "poster": content.get("poster"),

            "mnemonic": content.get("mnemonic"),

        },

        # Complete original API content

        "original_content": content,

        # Original API item

        "original_item": item,

    }

    return metadata


# ============================================================
#                     PROCESS ITEM
# ============================================================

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

    media_urls.extend(
        extract_media(content)
    )

    # Clips / trailers

    clips = content.get("clips", [])

    if isinstance(clips, list):

        for clip in clips:

            media_urls.extend(
                extract_media(clip)
            )

    # Direct item media

    media_urls.extend(
        extract_media(item)
    )

    media_urls = list(
        dict.fromkeys(media_urls)
    )

    if not media_urls:
        log.debug("NO MEDIA: %s", title)
        return

    for stream_url in media_urls:

        if stream_url in SEEN_STREAMS:
            continue

        if not is_media_url(stream_url):
            continue

        SEEN_STREAMS.add(stream_url)

        CHANNELS.append({

            "title": title,

            "url": stream_url,

            "format": media_format(stream_url),

            "metadata": metadata,

        })

        log.info(
            "FOUND: %s | %s",
            title,
            media_format(stream_url)
        )


# ============================================================
#                     FIND ALL SECTIONS
# ============================================================

def find_sections(data, results=None):

    if results is None:
        results = []

    if isinstance(data, dict):

        sections = data.get("sections")

        if isinstance(sections, list):

            results.extend(sections)

        for key, value in data.items():

            if key == "sections":
                continue

            if isinstance(value, (dict, list)):

                find_sections(value, results)

    elif isinstance(data, list):

        for item in data:

            find_sections(item, results)

    return results


# ============================================================
#                     SCAN ALL SECTIONS
# ============================================================

def scan_sections(data):

    sections = find_sections(data)

    log.info(
        "SECTIONS FOUND: %s",
        len(sections)
    )

    for section in sections:

        if not isinstance(section, dict):
            continue

        section_title = section.get(
            "title",
            "Unknown"
        )

        items = section.get("items", [])

        if not isinstance(items, list):
            continue

        log.info(
            "SECTION: %s | ITEMS: %s",
            section_title,
            len(items)
        )

        for item in items:

            process_item(item)


# ============================================================
#                 FIND ALL NEXT PAGINATION URLS
# ============================================================

def find_next_urls(data, results=None):

    if results is None:
        results = []

    if isinstance(data, dict):

        for key, value in data.items():

            key_lower = str(key).lower()

            if key_lower == "next":

                if isinstance(value, str):

                    url = normalize_url(value)

                    if is_http_url(url):
                        results.append(url)

                elif isinstance(value, dict):

                    # Support next: {"url": "..."}
                    for nested_key in (
                        "url",
                        "href",
                        "link",
                    ):

                        nested_url = normalize_url(
                            value.get(nested_key, "")
                        )

                        if is_http_url(nested_url):
                            results.append(nested_url)

                    # Search inside next object too

                    results.extend(
                        find_next_urls(value)
                    )

                elif isinstance(value, list):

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


# ============================================================
#                     FETCH API PAGE
# ============================================================

def fetch_page(url):

    log.info("FETCHING PAGE: %s", url)

    response = session.get(
        url,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    try:

        data = response.json()

    except ValueError:

        raise RuntimeError(
            "API returned invalid JSON"
        )

    if isinstance(data, dict):

        log.info(
            "API ROOT KEYS: %s",
            list(data.keys())
        )

    return data


# ============================================================
#                     FETCH ALL PAGES
# ============================================================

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

        before = len(CHANNELS)

        # Scan every section

        scan_sections(data)

        after = len(CHANNELS)

        log.info(
            "PAGE %s COMPLETE | NEW CONTENT: %s | TOTAL: %s",
            page_number,
            after - before,
            after
        )

        # Find every next link in the JSON

        next_urls = find_next_urls(data)

        log.info(
            "NEXT LINKS FOUND: %s",
            len(next_urls)
        )

        for next_url in next_urls:

            # Resolve relative URLs

            next_url = urljoin(
                current_url,
                next_url
            )

            if next_url not in SEEN_PAGES:

                queue.append(next_url)

                log.info(
                    "NEXT PAGE QUEUED: %s",
                    next_url
                )

        log.info(
            "PAGES LEFT IN QUEUE: %s",
            len(queue)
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


# ============================================================
#                 BANGLADESH DATE AND TIME
# ============================================================

def get_bangladesh_time():

    bd_timezone = timezone(
        timedelta(hours=6)
    )

    return datetime.now(
        bd_timezone
    )


# ============================================================
#                 ADVANCED HEADER GENERATOR
# ============================================================

def generate_header():

    bd_time = get_bangladesh_time()

    generated_time = bd_time.strftime(
        "%d-%m-%Y | %I:%M:%S %p"
    )

    deepto_count = len(CHANNELS)

    permanent_count = 1

    total_count = deepto_count + permanent_count

    header = [

        "#EXTM3U",

        "",

        "# ==================================================",
        "#                 IPTV LINKS VIP",
        "# ==================================================",

        "# PLAYLIST NAME: DEEPTO PLAY",

        "# PLAYLIST TYPE: IPTV / OTT / VOD",

        "# GENERATOR: KBPRO ADVANCED PLAYLIST GENERATOR",

        f"# VERSION: {GENERATOR_VERSION}",

        "",

        "# ---------------- CHANNEL STATISTICS ----------------",

        f"# TOTAL CHANNELS: {total_count}",

        f"# DEEPTO PLAY CHANNELS: {deepto_count}",

        f"# PERMANENT CHANNELS: {permanent_count}",

        f"# LAST GENERATED: {generated_time}",

        "# STATUS: AUTOMATICALLY UPDATED",

        "",

        "# ---------------- CREATOR INFORMATION ----------------",

        f"# MADE BY: {CREATOR}",

        f"# FACEBOOK: {FACEBOOK}",

        f"# TELEGRAM CHANNEL: {TELEGRAM_CHANNEL}",

        f"# TELEGRAM GROUP: {TELEGRAM_GROUP}",

        "",

        "# ---------------- IMPORTANT NOTICE ----------------",

        f"# NOTICE: {NOTICE}",

        "# SUPPORT: FOLLOW OUR TELEGRAM CHANNEL FOR UPDATES",

        "",

        "# ---------------- PLAYLIST INFORMATION ----------------",

        "# AUTO PAGINATION: ENABLED",

        "# AUTO DUPLICATE REMOVAL: ENABLED",

        "# AUTO MEDIA DETECTION: ENABLED",

        "# METADATA PRESERVATION: ENABLED",

        "",

        "# ==================================================",

        "#                 PLAYLIST START",

        "# ==================================================",

        "",

    ]

    return "\n".join(header) + "\n"


# ============================================================
#                     EXPORT M3U PLAYLIST
# ============================================================

def export_playlist():

    os.makedirs(
        os.path.dirname(OUTPUT_FILE),
        exist_ok=True
    )

    log.info("GENERATING ADVANCED HEADER")

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        # Advanced header

        file.write(
            generate_header()
        )

        # ----------------------------------------------------
        # PERMANENT FIRST CHANNEL
        # ----------------------------------------------------

        file.write(
            '#EXTINF:-1 tvg-id="" '
            'tvg-name="IPTV LINKS" '
            f'tvg-logo="{PERMANENT_LOGO}" '
            'group-title="IPTV LINKS",IPTV LINKS\n'
        )

        file.write(
            PERMANENT_VIDEO + "\n"
        )

        file.write("\n")

        # ----------------------------------------------------
        # DEEPTO PLAY CHANNELS
        # ----------------------------------------------------

        for index, channel in enumerate(
            CHANNELS,
            start=1
        ):

            title = str(
                channel.get("title", "Unknown")
            )

            title = (
                title.replace("\n", " ")
                .replace("\r", " ")
                .replace(",", " ")
                .strip()
            )

            stream_url = channel["url"]

            metadata_json = json.dumps(
                channel.get("metadata", {}),
                ensure_ascii=False
            )

            metadata_encoded = base64.b64encode(
                metadata_json.encode("utf-8")
            ).decode("ascii")

            file.write(
                f'#EXTINF:-1 '
                f'tvg-id="KB{index:05d}" '
                f'tvg-name="{title}" '
                f'group-title="DeepToPlay",'
                f'{title}\n'
            )

            file.write(
                stream_url + "\n"
            )

            # Preserve complete API metadata

            file.write(
                "#KB-METADATA:" +
                metadata_encoded +
                "\n"
            )

            file.write("\n")

        # ----------------------------------------------------
        # FOOTER
        # ----------------------------------------------------

        file.write(
            "# ==================================================\n"
        )

        file.write(
            "#                  END OF PLAYLIST\n"
        )

        file.write(
            "# ==================================================\n"
        )

        file.write(
            f"# MADE BY: {CREATOR}\n"
        )

        file.write(
            "# IPTV LINKS VIP | KBPRO\n"
        )

    log.info("==========================================")

    log.info("ADVANCED PLAYLIST GENERATED")

    log.info(
        "TOTAL CHANNELS: %s",
        len(CHANNELS) + 1
    )

    log.info(
        "DEEPTO CHANNELS: %s",
        len(CHANNELS)
    )

    log.info(
        "OUTPUT FILE: %s",
        OUTPUT_FILE
    )

    log.info("==========================================")


# ============================================================
#                     MAIN FUNCTION
# ============================================================

def main():

    log.info("==========================================")

    log.info("DEEPTO PLAY GENERATOR STARTED")

    log.info("KBPRO ADVANCED SYSTEM")

    log.info("==========================================")

    # Scan every API page

    fetch_all_pages()

    # Check result

    if not CHANNELS:

        raise RuntimeError(
            "No playable media found. "
            "Check API response, sections and media URL fields."
        )

    # Export playlist

    export_playlist()

    log.info("GENERATOR SUCCESS")

    log.info("ALL TASKS COMPLETED")


# ============================================================
#                     EXECUTION
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except Exception:

        log.exception(
            "GENERATOR FAILED"
        )

        raise
