import os
import re
import requests
import hashlib
import concurrent.futures

from datetime import datetime, timezone
from collections import defaultdict
from urllib.parse import urlparse

# =====================================
# KBPRO FAST PLAYLIST GENERATOR
# =====================================

API_URL = os.environ.get("IPTV_SOURCE_URL", "").strip()

OUTPUT = "KB/TVBOX.m3u"
REPORT = "tvbox.txt"

WORKERS = 20

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 7

LOGO = (
    "https://raw.githubusercontent.com/Mrbotrx/"
    "Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/"
    "refs/heads/main/IPTV_LINKS_VIDEO.mp4"
)

SESSION_HEADERS = {
    "User-Agent": "Mozilla/5.0 KBPRO-TV/2.0",
    "Accept": "application/json"
}

# =====================================
# HELPERS
# =====================================

def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def get_value(data, keys):

    if not isinstance(data, dict):
        return ""

    for key in keys:
        value = data.get(key)

        if value is not None and value != "":
            return value

    return ""


def normalize_name(name):

    name = clean(name)

    name = re.sub(
        r"\s*™KB$",
        "",
        name,
        flags=re.I
    )

    return re.sub(r"\s+", " ", name).strip()


def valid_url(url):

    try:
        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
        )

    except Exception:
        return False


def is_toffee(name, group):

    return "toffee" in (
        name + " " + group
    ).lower()


# =====================================
# API EXTRACTION
# =====================================

def extract_channels(data):

    if isinstance(data, list):
        return [
            x for x in data
            if isinstance(x, dict)
        ]

    if isinstance(data, dict):

        for key in (
            "channels",
            "data",
            "results",
            "items",
            "channel_list"
        ):

            value = data.get(key)

            if isinstance(value, list):
                return extract_channels(value)

        for value in data.values():

            if isinstance(value, list):
                return extract_channels(value)

    return []


# =====================================
# STREAM CHECK
# =====================================

def check_stream(channel):

    url = channel["url"]

    headers = {
        "User-Agent": (
            channel["user_agent"]
            or SESSION_HEADERS["User-Agent"]
        )
    }

    if channel["referrer"]:
        headers["Referer"] = channel["referrer"]

    try:

        with requests.get(
            url,
            headers=headers,
            timeout=(
                CONNECT_TIMEOUT,
                READ_TIMEOUT
            ),
            stream=True,
            allow_redirects=True
        ) as response:

            if response.status_code in (200, 206):

                # Read only a small amount.
                # Do not download the complete video.

                for chunk in response.iter_content(
                    chunk_size=1024
                ):

                    if chunk:
                        return True

                return False

            return False

    except requests.RequestException:
        return False


# =====================================
# CHANNEL PARSER
# =====================================

def parse_channel(channel):

    name = normalize_name(get_value(
        channel,
        ["name", "title", "channel_name", "channelName"]
    ))

    url = clean(get_value(
        channel,
        ["url", "stream_url", "stream", "link", "m3u8", "file"]
    ))

    logo = clean(get_value(
        channel,
        ["logo", "logo_url", "image", "thumbnail"]
    ))

    group = clean(get_value(
        channel,
        ["group", "category", "group_title", "genre"]
    ))

    if not name:
        return None

    if is_toffee(name, group):
        return None

    if not valid_url(url):
        return {
            "dead": True,
            "name": name
        }

    streams = channel.get("streams", [])

    if isinstance(streams, list) and streams:

        for stream in streams:

            if not isinstance(stream, dict):
                continue

            stream_url = clean(get_value(
                stream,
                ["url", "stream_url", "link"]
            ))

            if valid_url(stream_url):

                channel = {**channel, **stream}
                url = stream_url
                break

    return {
        "name": name,
        "url": url,
        "logo": logo or LOGO,
        "group": group or "All",

        "referrer": clean(get_value(
            channel,
            ["referrer", "referer", "http_referrer"]
        )),

        "user_agent": clean(get_value(
            channel,
            ["user_agent", "userAgent", "ua"]
        )),

        "annotations": channel.get("annotations", []),

        "extvlcopt": channel.get("extvlcopt", [])
    }


# =====================================
# M3U WRITER
# =====================================

def add_permanent(lines):

    lines.append(
        '#EXTINF:-1 tvg-id="" '
        'tvg-name="IPTV LINKS KB" '
        f'tvg-logo="{LOGO}" '
        'group-title="All",PRO TV'
    )

    lines.append(VIDEO)


def add_channel(lines, channel, index):

    name = channel["name"] + " ™KB"

    channel_id = f"{index:03d}"

    lines.append(
        f'#EXTINF:-1 tvg-id="{channel_id}" '
        f'tvg-name="{name}" '
        f'tvg-logo="{channel["logo"]}" '
        f'group-title="{channel["group"]}",{name}'
    )

    if channel["referrer"]:

        lines.append(
            "#EXTVLCOPT:http-referrer="
            + channel["referrer"]
        )

    if channel["user_agent"]:

        lines.append(
            "#EXTVLCOPT:http-user-agent="
            + channel["user_agent"]
        )

    annotations = channel["annotations"]

    if isinstance(annotations, list):

        for item in annotations:

            lines.append("# " + clean(item))

    elif isinstance(annotations, str) and annotations:

        lines.append("# " + annotations)

    options = channel["extvlcopt"]

    if isinstance(options, list):

        for option in options:

            option = clean(option)

            if option.startswith("#EXTVLCOPT:"):
                lines.append(option)

    elif isinstance(options, str):

        for option in options.splitlines():

            option = option.strip()

            if option.startswith("#EXTVLCOPT:"):
                lines.append(option)

    lines.append(channel["url"])


# =====================================
# MAIN
# =====================================

def generate():

    if not API_URL:
        raise RuntimeError(
            "IPTV_SOURCE_URL Secret missing"
        )

    os.makedirs("KB", exist_ok=True)

    print("KBPRO FAST GENERATOR STARTED")

    # API FETCH

    response = requests.get(
        API_URL,
        headers=SESSION_HEADERS,
        timeout=20
    )

    response.raise_for_status()

    channels = extract_channels(response.json())

    if not channels:
        raise RuntimeError("No API channels found")

    print("API Channels:", len(channels))

    working = []
    dead = []

    prepared = []
    seen_urls = set()

    # PARSE CHANNELS

    for channel in channels:

        item = parse_channel(channel)

        if not item:
            continue

        if item.get("dead"):

            dead.append(item["name"])
            continue

        url = item["url"]

        if url in seen_urls:
            continue

        seen_urls.add(url)

        prepared.append(item)

    print("Checking:", len(prepared))
    print("Workers:", WORKERS)

    # =================================
    # PARALLEL CHECK
    # =================================

    with concurrent.futures.ThreadPoolExecutor(
        max_workers=WORKERS
    ) as executor:

        futures = {
            executor.submit(check_stream, item): item
            for item in prepared
        }

        completed = 0

        for future in concurrent.futures.as_completed(
            futures
        ):

            item = futures[future]

            completed += 1

            try:
                result = future.result()
            except Exception:
                result = False

            if result:
                working.append(item)
            else:
                dead.append(item["name"])

            if completed % 25 == 0:

                print(
                    f"Progress: {completed}/{len(prepared)}"
                )

    # =================================
    # DUPLICATE NAME HANDLING
    # =================================

    groups = defaultdict(list)

    for item in working:

        groups[item["name"].lower()].append(item)

    final = []

    for group in groups.values():

        for index, item in enumerate(group, 1):

            if len(group) > 1:

                item["name"] += f" {index:02d}"

            final.append(item)

    final.sort(
        key=lambda x: x["name"].lower()
    )

    # =================================
    # CREATE M3U
    # =================================

    now = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    total = len(final) + 1

    lines = [
        "#EXTM3U",
        "#PLAYLIST:ALL PLAYLIST PRO",
        f"# Total Channels: {total}",
        f"# Updated: {now}",
        ""
    ]

    add_permanent(lines)

    for index, item in enumerate(final, 1):

        add_channel(lines, item, index)

    with open(
        OUTPUT,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("\n".join(lines) + "\n")

    # =================================
    # DEAD REPORT
    # =================================

    dead = sorted(
        set(dead),
        key=str.lower
    )

    report = [
        "================================",
        "       KBPRO TVBOX REPORT",
        "================================",
        f"Updated: {now}",
        f"API Channels: {len(channels)}",
        f"Working Channels: {len(final)}",
        f"Dead Channels: {len(dead)}",
        f"Total Playlist: {total}",
        "",
        "---------- DEAD CHANNELS ----------",
        ""
    ]

    if dead:

        for index, name in enumerate(dead, 1):

            report.append(
                f"{index:03d}. {name}"
            )

    else:

        report.append("No dead channels found.")

    report.extend([
        "",
        "================================",
        "END REPORT"
    ])

    with open(
        REPORT,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("\n".join(report) + "\n")

    print("\n========== SUCCESS ==========")

    print("Working:", len(final))
    print("Dead:", len(dead))
    print("Playlist:", OUTPUT)
    print("Report:", REPORT)


if __name__ == "__main__":
    generate()
