import os
import re
import requests
from datetime import datetime, timezone
from collections import defaultdict
from urllib.parse import urlparse

# =====================================
# KB ALL PLAYLIST PRO
# =====================================

OUTPUT = "KB/TVBOX.m3u"
REPORT = "tvbox.txt"

API_URL = os.environ.get("IPTV_SOURCE_URL", "").strip()

LOGO = (
    "https://raw.githubusercontent.com/Mrbotrx/"
    "Mrbotrx/refs/heads/main/IPTV_LINKS_LOGO.jpg"
)

VIDEO = (
    "https://github.com/Mrbotrx/Mrbotrx/raw/"
    "refs/heads/main/IPTV_LINKS_VIDEO.mp4"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 KBPRO-TV/1.0",
    "Accept": "application/json"
}

TIMEOUT = 15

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

    name = re.sub(r"\s+", " ", name)

    return name.strip()


def is_toffee(name, group):

    return "toffee" in (
        name + " " + group
    ).lower()


def valid_url(url):

    try:

        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
        )

    except Exception:

        return False


# =====================================
# API DATA EXTRACTION
# =====================================

def extract_channels(data):

    if isinstance(data, list):

        return [
            x for x in data
            if isinstance(x, dict)
        ]

    if isinstance(data, dict):

        for key in [
            "channels",
            "data",
            "results",
            "items",
            "channel_list"
        ]:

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

def check_stream(url, channel):

    if not valid_url(url):
        return False

    stream_headers = {
        "User-Agent": clean(
            get_value(
                channel,
                ["user_agent", "userAgent", "ua"]
            )
        ) or HEADERS["User-Agent"]
    }

    referrer = get_value(
        channel,
        ["referrer", "referer", "http_referrer"]
    )

    if referrer:
        stream_headers["Referer"] = clean(referrer)

    try:

        response = requests.get(
            url,
            headers=stream_headers,
            timeout=TIMEOUT,
            stream=True,
            allow_redirects=True
        )

        status = response.status_code

        response.close()

        return status in (200, 206)

    except requests.RequestException:

        return False


# =====================================
# CHANNEL CONVERSION
# =====================================

def convert_channel(channel):

    name = clean(get_value(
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

    name = normalize_name(name)

    if is_toffee(name, group):
        return {"skip": True}

    if not url:
        return {
            "dead": True,
            "name": name
        }

    if not valid_url(url):
        return {
            "dead": True,
            "name": name
        }

    # Preserve nested stream metadata if present.

    stream_data = {}

    streams = channel.get("streams", [])

    if isinstance(streams, list) and streams:

        for stream in streams:

            if not isinstance(stream, dict):
                continue

            stream_url = clean(get_value(
                stream,
                ["url", "stream_url", "link"]
            ))

            if stream_url and check_stream(
                stream_url, stream
            ):

                stream_data = stream
                url = stream_url
                break

    metadata = {**channel, **stream_data}

    return {
        "name": name,
        "url": url,
        "logo": logo or LOGO,
        "group": group or "All",
        "referrer": clean(get_value(
            metadata,
            ["referrer", "referer", "http_referrer"]
        )),
        "user_agent": clean(get_value(
            metadata,
            ["user_agent", "userAgent", "ua"]
        )),
        "annotations": metadata.get("annotations", []),
        "extvlcopt": metadata.get("extvlcopt", []),
    }


# =====================================
# M3U OUTPUT
# =====================================

def safe(value):

    return clean(value).replace('"', "'")


def add_permanent_channel(lines):

    lines.append(
        '#EXTINF:-1 tvg-id="" '
        'tvg-name="IPTV LINKS KB" '
        f'tvg-logo="{LOGO}" '
        'group-title="All",PRO TV'
    )

    lines.append(VIDEO)


def add_channel(lines, channel, index):

    channel_id = f"{index:03d}"

    name = safe(channel["name"])

    logo = safe(channel["logo"])

    group = safe(channel["group"])

    lines.append(
        f'#EXTINF:-1 tvg-id="{channel_id}" '
        f'tvg-name="{name}" '
        f'tvg-logo="{logo}" '
        f'group-title="{group}",{name}'
    )

    # Referrer

    if channel["referrer"]:

        lines.append(
            "#EXTVLCOPT:http-referrer="
            + channel["referrer"]
        )

    # User Agent

    if channel["user_agent"]:

        lines.append(
            "#EXTVLCOPT:http-user-agent="
            + channel["user_agent"]
        )

    # Annotations

    annotations = channel["annotations"]

    if isinstance(annotations, list):

        for annotation in annotations:

            lines.append("# " + clean(annotation))

    elif isinstance(annotations, str) and annotations:

        lines.append("# " + annotations)

    # EXTVLCOPT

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
# MAIN GENERATOR
# =====================================

def generate():

    if not API_URL:

        raise RuntimeError(
            "IPTV_SOURCE_URL GitHub Secret missing!"
        )

    print("KBPRO ALL PLAYLIST GENERATOR")

    print("Fetching private API...")

    response = requests.get(
        API_URL,
        headers=HEADERS,
        timeout=40
    )

    response.raise_for_status()

    data = response.json()

    channels = extract_channels(data)

    if not channels:

        raise RuntimeError(
            "API returned no channel data."
        )

    print("Total API channels:", len(channels))

    working = []

    dead = []

    seen_urls = set()

    for number, channel in enumerate(channels, 1):

        item = convert_channel(channel)

        if not item:
            continue

        if item.get("skip"):
            continue

        if item.get("dead"):

            dead.append(item["name"])

            continue

        url = item["url"]

        # Remove duplicate URLs

        if url in seen_urls:
            continue

        seen_urls.add(url)

        # Test stream

        if check_stream(url, channel):

            working.append(item)

        else:

            dead.append(item["name"])

        if number % 25 == 0:

            print(
                f"Checked {number}/{len(channels)}"
            )

    # =================================
    # DUPLICATE NAME NUMBERING
    # =================================

    name_groups = defaultdict(list)

    for channel in working:

        key = channel["name"].lower()

        name_groups[key].append(channel)

    final_channels = []

    for key, group in name_groups.items():

        for position, channel in enumerate(group, 1):

            if len(group) > 1:

                channel["name"] += (
                    f" {position:02d}"
                )

            channel["name"] += " ™KB"

            final_channels.append(channel)

    # =================================
    # SORT CHANNELS
    # =================================

    final_channels.sort(
        key=lambda x: x["name"].lower()
    )

    # =================================
    # CREATE M3U
    # =================================

    os.makedirs("KB", exist_ok=True)

    total = len(final_channels) + 1

    now = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "#EXTM3U",
        "#PLAYLIST:ALL PLAYLIST PRO",
        f"# Total Channels: {total}",
        f"# Updated: {now}",
        ""
    ]

    add_permanent_channel(lines)

    for index, channel in enumerate(
        final_channels, 1
    ):

        add_channel(
            lines,
            channel,
            index
        )

    with open(
        OUTPUT,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("\n".join(lines) + "\n")

    # =================================
    # DEAD CHANNEL REPORT
    # =================================

    dead_unique = sorted(
        set(dead),
        key=str.lower
    )

    report = [
        "================================",
        "       KBPRO TVBOX REPORT",
        "================================",
        f"Updated: {now}",
        "",
        f"API Channels: {len(channels)}",
        f"Working Channels: {len(final_channels)}",
        f"Dead Channels: {len(dead_unique)}",
        f"Total Playlist: {total}",
        "",
        "---------- DEAD CHANNELS ----------",
        ""
    ]

    if dead_unique:

        for index, name in enumerate(
            dead_unique, 1
        ):

            report.append(
                f"{index:03d}. {name}"
            )

    else:

        report.append(
            "No dead channels found."
        )

    report.extend([
        "",
        "================================",
        "          END REPORT",
        "================================"
    ])

    with open(
        REPORT,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("\n".join(report) + "\n")

    # =================================
    # SUMMARY
    # =================================

    print("\nGENERATION SUCCESS")

    print("Working:", len(final_channels))

    print("Dead:", len(dead_unique))

    print("M3U:", OUTPUT)

    print("Report:", REPORT)


if __name__ == "__main__":

    generate()
