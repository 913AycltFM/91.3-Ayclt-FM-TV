import json
import os
from datetime import datetime, timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo
import time
import ssl
import re
from pathlib import Path

AZURACAST_BASE_URL = "https://radio.913aycltfm.com"
TIMEZONE = ZoneInfo("America/Chicago")
DAYS_AHEAD = 7
XML_OUTPUT = "91.3_Ayclt_FM_radio_guide.xml"
JSON_OUTPUT = "epg.json"
TUNARR_M3U_URL = "http://tv.913aycltfm.com/api/channels.m3u"
TUNARR_XMLTV_URL = "http://tv.913aycltfm.com/api/xmltv.xml"
PLAYLIST_OUTPUT = "91.3_Ayclt_FM_radio_playlist.m3u"
RADIO_CHANNEL_IDS = {"913AycltFM", "913AycltFMHD2", "913AycltFMHD3", "913AycltFMHD4", "GamingCentralRadio", "913AycltFMLiveStudioCam", "913AycltFMMobileStudioCam"}

STATIONS = {
    "913AycltFM": "91.3_ayclt_fm",
    "913AycltFMHD2": "91.3_ayclt_fm_hd2",
    "913AycltFMHD3": "91.3_ayclt_fm_hd3",
    "913AycltFMHD4": "91.3_ayclt_fm_hd4",
    "GamingCentralRadio": "gaming_central_radio",
}

def station_base_url(station_slug):
    return AZURACAST_BASE_URL

CHANNELS = [
    {"id": "913AycltFM", "display": "1", "name": "91.3 Ayclt FM", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/album_art.1794485401.png", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/background.1794491246.jpg"},
    {"id": "913AycltFMHD2", "display": "1.2", "name": "91.3 Ayclt FM HD2", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd2/album_art.1794485423.png", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd2/background.1794491282.jpg"},
    {"id": "913AycltFMHD3", "display": "1.3", "name": "91.3 Ayclt FM HD3", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd3/album_art.1794485456.png", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd3/background.1794491309.jpg"},
    {"id": "913AycltFMHD4", "display": "1.4", "name": "91.3 Ayclt FM HD4", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd4/album_art.1794880587.jpg", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm_hd4/background.1794880715.jpg"},
    {"id": "GamingCentralRadio", "display": "1.5", "name": "Gaming Central Radio", "description": "Your game, our community. Gaming Central, for gamers and music together!", "icon": "https://radio.913aycltfm.com/static/uploads/gaming_central_radio/album_art.1794878937.png", "background": "https://radio.913aycltfm.com/static/uploads/gaming_central_radio/background.1793638432.png"},
    {"id": "913AycltFMLiveStudioCam", "display": "1.6", "name": "91.3 Ayclt FM Live Studio Cam", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/album_art.1794485401.png", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/background.1794491246.jpg"},
    {"id": "913AycltFMMobileStudioCam", "display": "1.7", "name": "91.3 Ayclt FM Mobile Studio Cam", "description": "La Marque TX #1 Hit Music Station", "icon": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/album_art.1794485401.png", "background": "https://radio.913aycltfm.com/static/uploads/91.3_ayclt_fm/background.1794491246.jpg"},
]

def fetch_json(url):
    refresh_url = f"{url}{'&' if '?' in url else '?'}epg_refresh={int(time.time())}"
    headers = {"User-Agent": "91.3-Ayclt-FM-EPG/1.3", "Cache-Control": "no-cache, no-store, max-age=0", "Pragma": "no-cache", "Accept": "application/json", "Connection": "close"}
    # All stations use the same AzuraCast base URL and repository API key.
    trusted_base_urls = {AZURACAST_BASE_URL}
    api_key = os.getenv("AZURACAST_API_KEY", "").strip() if any(url.startswith(base.rstrip("/") + "/") for base in trusted_base_urls) else ""
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        headers["X-API-Key"] = api_key
    request = Request(refresh_url, headers=headers)
    # Keep TLS verification enabled. If an AzuraCast origin uses a private or
    # self-signed CA, provide its PEM certificate chain in the
    # AZURACAST_CA_CERT GitHub Actions secret. Never bypass certificate checks
    # because this request carries the AzuraCast API key.
    ca_certificate = os.getenv("AZURACAST_CA_CERT", "").strip()
    try:
        ssl_context = ssl.create_default_context(cadata=ca_certificate or None)
    except (ssl.SSLError, ValueError) as error:
        raise RuntimeError("AZURACAST_CA_CERT is not a valid PEM CA certificate.") from error
    last_error = None
    for attempt in range(1, 4):
        try:
            print(f"Fetching AzuraCast API (attempt {attempt}/3): {url}")
            with urlopen(request, timeout=90, context=ssl_context) as response:
                return json.loads(response.read().decode("utf-8-sig"))
        except (HTTPError, URLError, TimeoutError, ConnectionError, OSError) as error:
            last_error = error
            if attempt == 3:
                break
            delay = 5 * attempt
            print(f"AzuraCast request failed: {type(error).__name__}: {error}. Retrying in {delay}s...")
            time.sleep(delay)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"AzuraCast API returned invalid JSON: {url}") from error
    raise RuntimeError(f"AzuraCast API request failed after 3 attempts: {url}") from last_error


def find_schedule_list(data):
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    keys = ["schedule", "schedules", "data", "items", "results"]
    for key in keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            for nested_key in keys:
                nested = value.get(nested_key)
                if isinstance(nested, list):
                    return nested
    return []

def get_field(item, names):
    if not isinstance(item, dict):
        return None
    for name in names:
        if name in item and item[name] is not None:
            return item[name]
    return None

def parse_datetime(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=ZoneInfo("UTC")).astimezone(TIMEZONE)
        except Exception:
            return None
    value = str(value).strip()
    if not value:
        return None
    if value.isdigit():
        try:
            timestamp = int(value)
            if timestamp > 100000000000:
                timestamp /= 1000
            return datetime.fromtimestamp(timestamp, tz=ZoneInfo("UTC")).astimezone(TIMEZONE)
        except Exception:
            pass
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TIMEZONE)
        return dt.astimezone(TIMEZONE)
    except Exception:
        pass
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"]:
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=TIMEZONE)
        except Exception:
            continue
    return None

def station_datetime(dt):
    """Normalize every generated timestamp to America/Chicago.

    Naive AzuraCast timestamps are interpreted as station-local time;
    aware timestamps are converted while preserving the actual instant.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=TIMEZONE)
    return dt.astimezone(TIMEZONE)


def parse_xmltv_datetime(value):
    """Parse XMLTV timestamps such as 20261203083454 +0000."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y%m%d%H%M%S %z").astimezone(TIMEZONE)
    except (TypeError, ValueError):
        return None


def fetch_text(url, accept):
    request = Request(url, headers={"User-Agent": "91.3-Ayclt-FM-EPG/1.4", "Cache-Control": "no-cache, no-store, max-age=0", "Pragma": "no-cache", "Accept": accept, "Connection": "close"})
    last_error = None
    for attempt in range(1, 4):
        try:
            print(f"Fetching Tunarr feed (attempt {attempt}/3): {url}")
            with urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8-sig")
        except (HTTPError, URLError, TimeoutError, ConnectionError, OSError) as error:
            last_error = error
            if attempt == 3:
                raise RuntimeError(f"Tunarr feed request failed after 3 attempts: {url}") from last_error
            time.sleep(5 * attempt)
    raise RuntimeError(f"Tunarr feed request failed: {url}") from last_error


def parse_tunarr_m3u(content):
    """Parse channel metadata and preserve each original stream entry."""
    lines, entries, index = content.splitlines(), [], 0
    while index < len(lines):
        if not lines[index].strip().startswith("#EXTINF:"):
            index += 1
            continue
        block = [lines[index].rstrip()]
        index += 1
        while index < len(lines) and not lines[index].strip().startswith("#EXTINF:"):
            if lines[index].strip():
                block.append(lines[index].rstrip())
            index += 1
        attributes = dict(re.findall(r'([A-Za-z0-9_-]+)="([^"]*)"', block[0]))
        channel_id = attributes.get("tvg-id") or attributes.get("channel-id")
        if not channel_id:
            raise RuntimeError(f"Tunarr M3U entry has no tvg-id/channel-id: {block[0]}")
        title = block[0].split(",", 1)[1].strip() if "," in block[0] else ""
        name = attributes.get("tvg-name") or title or channel_id
        icon = attributes.get("tvg-logo", "")
        if not any(not line.strip().startswith("#") for line in block[1:]):
            raise RuntimeError(f"Tunarr channel {channel_id} has no stream URL.")
        # Keep djay CM TV on channel 2. Number every other Tunarr
        # channel sequentially from 2.1, then 2.2 ... 2.9, 3.1, etc.
        if name.strip().casefold() == "djay cm tv":
            display_number = "2"
        else:
            channel_number = 1 + sum(
                item["display"] != "2" for item in entries
            )
            display_number = f"{2 + (channel_number - 1) // 9}.{(channel_number - 1) % 9 + 1}"
        if re.search(r'tvg-chno="[^"]*"', block[0]):
            block[0] = re.sub(r'tvg-chno="[^"]*"', f'tvg-chno="{display_number}"', block[0], count=1)
        else:
            block[0] = block[0].replace(",", f' tvg-chno="{display_number}",', 1)
        # Use Tunarr's numeric live HLS endpoint for each imported channel.
        # Stream endpoint IDs are sequential (1, 2, 3, ...), independent
        # of the display numbers assigned above (2, 2.1, 2.2, ...).
        stream_id = len(entries) + 1
        stream_url = f"http://tv.913aycltfm.com/stream/channels/{stream_id}.m3u8"
        block = [
            stream_url if not line.strip().startswith("#") else line
            for line in block
        ]
        entries.append({"id": channel_id, "display": display_number, "name": name, "description": name, "icon": icon, "background": icon, "source": "tunarr", "m3u_block": block})
    if not entries:
        raise RuntimeError("Tunarr M3U contains no #EXTINF channel entries.")
    ids = [item["id"] for item in entries]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Tunarr M3U contains duplicate channel IDs.")
    collisions = sorted(set(ids) & RADIO_CHANNEL_IDS)
    if collisions:
        raise RuntimeError(f"Tunarr channel IDs conflict with fixed radio IDs: {collisions}")
    return entries


def update_combined_playlist(tunarr_channels):
    """Retain the seven fixed radio entries and replace the Tunarr section."""
    path = Path(PLAYLIST_OUTPUT)
    existing = path.read_text(encoding="utf-8") if path.exists() else "#EXTM3U"
    lines = existing.splitlines()
    header = next((line for line in lines if line.startswith("#EXTM3U")), "#EXTM3U")
    if "url-tvg=" in header.lower() or "x-tvg-url=" in header.lower():
        header = "#EXTM3U"
    blocks, block = [], []
    for line in lines:
        if line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF:"):
            if block:
                blocks.append(block)
            block = [line]
        elif block:
            block.append(line)
    if block:
        blocks.append(block)
    radio_blocks = [item for item in blocks if any(f'tvg-id="{channel_id}"' in item[0] for channel_id in RADIO_CHANNEL_IDS)]
    output = [header]
    for item in radio_blocks:
        output.extend(item)
    for channel in tunarr_channels:
        output.extend(channel["m3u_block"])
    # Add a blank line between channel blocks for easier playlist readability.
    spaced_output = []
    for line in output:
        if line.startswith("#EXTINF:") and spaced_output and spaced_output[-1] != "":
            spaced_output.append("")
        spaced_output.append(line)
    path.write_text("\n".join(spaced_output).rstrip() + "\n", encoding="utf-8")
    print(f"Updated combined M3U with {len(tunarr_channels)} Tunarr channels.")


def fetch_tunarr_channels_and_schedule(minimum, maximum):
    """Discover all Tunarr channels from M3U and import their XMLTV programmes."""
    tunarr_channels = parse_tunarr_m3u(fetch_text(TUNARR_M3U_URL, "application/vnd.apple.mpegurl,audio/x-mpegurl,*/*"))
    try:
        root = ET.fromstring(fetch_text(TUNARR_XMLTV_URL, "application/xml,text/xml,*/*"))
    except ET.ParseError as error:
        raise RuntimeError("Tunarr XMLTV feed is not valid XML.") from error
    xml_channels = {item.get("id"): item for item in root.findall("channel") if item.get("id")}
    missing = sorted(channel["id"] for channel in tunarr_channels if channel["id"] not in xml_channels)
    if missing:
        raise RuntimeError(f"Tunarr M3U channels are missing from XMLTV: {missing}")
    events_by_channel = {channel["id"]: [] for channel in tunarr_channels}
    channel_lookup = {channel["id"]: channel for channel in tunarr_channels}
    for channel in tunarr_channels:
        xml_channel = xml_channels[channel["id"]]
        if not channel["icon"]:
            icon_element = xml_channel.find("icon")
            if icon_element is not None:
                channel["icon"] = icon_element.get("src", "")
                channel["background"] = channel["icon"]
    for programme in root.findall("programme"):
        channel_id = programme.get("channel")
        if channel_id not in channel_lookup:
            continue
        channel = channel_lookup[channel_id]
        start, end = parse_xmltv_datetime(programme.get("start")), parse_xmltv_datetime(programme.get("stop"))
        if start is None or end is None or end <= start or end <= minimum or start >= maximum:
            continue
        clipped_start, clipped_end = max(start, minimum), min(end, maximum)
        source_programme = ET.fromstring(ET.tostring(programme, encoding="unicode"))
        source_programme.set("start", xmltv_datetime(clipped_start))
        source_programme.set("stop", xmltv_datetime(clipped_end))
        title = (programme.findtext("title") or channel["name"]).strip()
        description = (programme.findtext("desc") or channel["name"]).strip()
        icon_element = programme.find("icon")
        icon = icon_element.get("src") if icon_element is not None else channel["icon"]
        events_by_channel[channel_id].append({"channel_id": channel_id, "channel_name": channel["name"], "title": title, "description": description, "start": clipped_start, "end": clipped_end, "icon": icon, "fallback": False, "live_program": programme.find("live") is not None, "source_xml": source_programme})
    print(f"Discovered {len(tunarr_channels)} Tunarr channels and {sum(map(len, events_by_channel.values()))} programmes.")
    return tunarr_channels, events_by_channel


def xmltv_datetime(dt):
    dt = station_datetime(dt)
    offset = dt.utcoffset() or timedelta(0)
    minutes = int(offset.total_seconds() / 60)
    sign = "+" if minutes >= 0 else "-"
    minutes = abs(minutes)
    return f"{dt:%Y%m%d%H%M%S} {sign}{minutes // 60:02d}{minutes % 60:02d}"

def get_program_title(item, channel_name):
    value = get_field(item, ["name", "title", "program_name", "show_name", "playlist_name", "streamer_name", "dj_name"])
    if isinstance(value, dict):
        value = get_field(value, ["name", "title"])
    return str(value).strip() if value else channel_name

def normalize_streamer_name(value):
    return " ".join(str(value).strip().lower().split()).replace("dj ", "", 1)

def fetch_streamer_directory(station_slug, base_url=None):
    """Fetch the current AzuraCast streamer directory for a station."""
    base_url = base_url or station_base_url(station_slug)
    data = fetch_json(f"{base_url}/api/station/{station_slug}/streamers")
    def find_streamers(value):
        if isinstance(value, list):
            return value if any(isinstance(item, dict) for item in value) else []
        if isinstance(value, dict):
            for key in ("streamers", "data", "items", "results"):
                if key in value:
                    found = find_streamers(value[key])
                    if found:
                        return found
            for nested in value.values():
                found = find_streamers(nested)
                if found:
                    return found
        return []
    return find_streamers(data)

def streamer_art_url(station_slug, streamer_id, base_url=None):
    if streamer_id is None or str(streamer_id).strip() == "":
        return None
    base_url = base_url or station_base_url(station_slug)
    return f"{base_url}/api/station/{station_slug}/streamer/{str(streamer_id).strip()}/art"

def build_streamer_directory(station_slug, base_url=None):
    """Build name/ID lookups directly from the live AzuraCast Streamers API."""
    lookup = {}
    base_url = base_url or station_base_url(station_slug)
    streamers = fetch_streamer_directory(station_slug, base_url)
    for streamer in streamers:
        if not isinstance(streamer, dict):
            continue
        streamer_id = get_field(streamer, ["id", "streamer_id", "streamerId"])
        name = get_field(streamer, ["name", "display_name", "displayName", "username"])
        username = get_field(streamer, ["username"])
        if streamer_id is None or not name:
            continue
        entry = {"id": str(streamer_id), "name": str(name), "username": str(username or "")}
        for value in (name, username):
            if value:
                lookup[normalize_streamer_name(value)] = entry
    return lookup, streamers

def get_streamer_info(item):
    if not isinstance(item, dict):
        return "", ""
    streamer_id = get_field(item, ["streamer_id", "streamerId", "dj_id", "djId", "presenter_id", "presenterId"])
    streamer = get_field(item, ["streamer_name", "streamerName", "dj_name", "djName", "presenter_name", "presenterName", "streamer", "dj", "presenter"])
    name = ""
    if isinstance(streamer, dict):
        if streamer_id is None:
            streamer_id = get_field(streamer, ["id", "streamer_id", "streamerId", "dj_id", "djId", "presenter_id", "presenterId"])
        name = get_field(streamer, ["name", "display_name", "displayName", "username", "title", "streamer_name", "streamerName", "dj_name", "djName"])
    elif streamer:
        name = str(streamer).strip()
    for key in ("schedule", "data", "user", "presenter", "dj", "streamer"):
        nested = item.get(key)
        if not isinstance(nested, dict):
            continue
        if streamer_id is None:
            streamer_id = get_field(nested, ["id", "streamer_id", "streamerId", "dj_id", "djId", "presenter_id", "presenterId"])
        if not name:
            name = get_field(nested, ["name", "display_name", "displayName", "username", "title", "streamer_name", "streamerName", "dj_name", "djName"])
    return name, str(streamer_id).strip() if streamer_id is not None else ""

def get_streamer_art(item, station_slug, streamer_directory=None, base_url=None):
    """Return the current AzuraCast streamer artwork URL; no local cache is used."""
    name, streamer_id = get_streamer_info(item)
    candidates = []
    def add_candidate(value):
        if value is None:
            return
        value = str(value).strip()
        if not value:
            return
        key = normalize_streamer_name(value)
        if key and key not in candidates:
            candidates.append(key)
    add_candidate(name)
    title = get_field(item, ["name", "title", "program_name", "show_name", "playlist_name"])
    if isinstance(title, dict):
        title = get_field(title, ["name", "title"])
    add_candidate(title)
    description = get_field(item, ["description", "desc"])
    if description:
        desc_text = str(description).strip()
        if ":" in desc_text:
            add_candidate(desc_text.split(":", 1)[1])
    if streamer_directory:
        for key in candidates:
            entry = streamer_directory.get(key)
            if entry and entry.get("id"):
                return streamer_art_url(station_slug, entry["id"], base_url)
    if streamer_id:
        return streamer_art_url(station_slug, streamer_id, base_url)

    return None

def is_live_program(item):
    for name in ("is_live", "live", "is_live_dj", "live_dj"):
        value = get_field(item, [name])
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in {"true", "yes", "1"}:
            return True
        if isinstance(value, str) and value.strip().lower() in {"false", "no", "0"}:
            return False
    streamer = get_field(item, ["streamer_name", "streamer", "dj_name", "dj", "presenter_name", "presenter"])
    if isinstance(streamer, dict):
        streamer = get_field(streamer, ["name", "title", "display_name"])
    if streamer and str(streamer).strip():
        return True
    description = get_field(item, ["description", "desc"])
    if description:
        description = str(description).strip()
        if description.lower().startswith(("streamer:", "live dj:")):
            return bool(description.split(":", 1)[1].strip())
    return False

def set_live_metadata(programme, is_live):
    if not is_live:
        return
    ET.SubElement(programme, "live")
    ET.SubElement(programme, "category", {"lang": "en"}).text = "Radio Show"
    ET.SubElement(programme, "sub-title", {"lang": "en"}).text = "LIVE"
    ET.SubElement(programme, "new")

def get_description(item, channel_description):
    value = get_field(item, ["description", "desc"])
    if value:
        text = str(value).strip()
        if text.lower().startswith("streamer:"):
            return "Live DJ:" + text.split(":", 1)[1]
        return text
    return channel_description

def fetch_station_schedule(station_slug, start_date, end_date, base_url=None):
    """
    Fetch the station schedule for the requested window.

    AzuraCast's schedule endpoint defaults to a small result set when the
    "rows" parameter is omitted. That can silently return only a handful of
    schedule entries, causing the rest of the EPG to be filled with fallback
    blocks. Request a large result set explicitly and de-duplicate entries
    locally because AzuraCast has also historically returned entries outside
    the requested date range.
    """
    schedules = []
    current_date = start_date
    base_url = base_url or station_base_url(station_slug)

    while current_date <= end_date:
        chunk_end = min(current_date + timedelta(days=6), end_date)
        query = urlencode(
            {
                "start": current_date.isoformat(),
                "end": chunk_end.isoformat(),
                "rows": 1000,
            }
        )
        url = f"{base_url}/api/station/{station_slug}/schedule?{query}"
        data = fetch_json(url)
        chunk = find_schedule_list(data)
        schedules.extend(chunk)
        print(
            f"Schedule fetch {station_slug}: "
            f"{current_date.isoformat()} -> {chunk_end.isoformat()} "
            f"returned {len(chunk)} entries"
        )
        current_date = chunk_end + timedelta(days=1)

    # AzuraCast may return entries outside the requested window. Keep the
    # complete response here; convert_schedule performs the authoritative
    # timestamp filtering against the EPG window.
    unique = []
    seen = set()
    for item in schedules:
        if not isinstance(item, dict):
            continue
        key = (
            str(item.get("id", "")),
            str(get_field(item, ["start", "start_time", "start_datetime", "startDateTime", "starts_at", "start_at"])),
            str(get_field(item, ["end", "end_time", "end_datetime", "endDateTime", "ends_at", "end_at"])),
            str(get_field(item, ["name", "title", "program_name", "show_name", "playlist_name", "streamer_name", "dj_name"])),
        )
        if key not in seen:
            seen.add(key)
            unique.append(item)

    print(f"Schedule total {station_slug}: {len(unique)} unique entries")
    return unique

def log_schedule_timestamp_formats(station_slug, schedules):
    """Report AzuraCast timestamp formats without exposing credentials."""
    fields = (
        ("start", "start_time", "start_datetime", "startDateTime", "starts_at", "start_at"),
        ("end", "end_time", "end_datetime", "endDateTime", "ends_at", "end_at"),
    )
    counts = {}
    examples = {}
    for item in schedules:
        if not isinstance(item, dict):
            continue
        for names in fields:
            value = get_field(item, names)
            if value is None:
                continue
            if isinstance(value, (int, float)):
                kind = "unix_numeric"
            else:
                raw = str(value).strip()
                if raw.isdigit():
                    kind = "unix_numeric_string"
                else:
                    try:
                        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                        kind = "iso_with_offset" if parsed.tzinfo is not None else "iso_without_offset"
                    except ValueError:
                        kind = "other_string"
            counts[kind] = counts.get(kind, 0) + 1
            examples.setdefault(kind, str(value))
    print(f"AzuraCast timestamp formats for {station_slug}: {counts or 'no timestamps found'}")
    for kind, example in examples.items():
        print(f"  timestamp example ({kind}): {example}")


def convert_schedule(channel, schedules, minimum, maximum, station_slug, streamer_directory=None, base_url=None):
    events = []
    for item in schedules:
        if not isinstance(item, dict):
            continue
        start = parse_datetime(get_field(item, ["start", "start_time", "start_datetime", "startDateTime", "starts_at", "start_at"]))
        end = parse_datetime(get_field(item, ["end", "end_time", "end_datetime", "endDateTime", "ends_at", "end_at"]))
        if start is None or end is None or end <= start or end < minimum or start > maximum:
            continue
        live_program = is_live_program(item)
        icon = get_streamer_art(item, station_slug, streamer_directory, base_url) if live_program else None
        # Never substitute the station background for a LIVE DJ. If AzuraCast's
        # streamer artwork cannot be resolved, leave the programme icon absent.
        # This prevents a stale/static station image from being published as DJ art.
        programme_icon = icon if live_program else channel["background"]
        events.append({"channel_id": channel["id"], "channel_name": channel["name"], "title": get_program_title(item, channel["name"]), "description": get_description(item, channel["description"]), "start": max(start, minimum), "end": min(end, maximum), "icon": programme_icon, "fallback": False, "live_program": live_program})
    return events

def add_filler_blocks(result, channel, start_time, end_time):
    """Fill schedule gaps using clock-aligned hourly boundaries.

    The first/last block may be shorter when the rolling EPG window or a
    scheduled programme begins/ends between hours. This keeps filler entries
    aligned to :00 instead of drifting with the 5-minute EPG refresh time.
    """
    current = start_time
    while current < end_time:
        next_hour = current.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        end = min(next_hour, end_time)
        result.append({"channel_id": channel["id"], "channel_name": channel["name"], "title": channel["name"], "description": channel["description"], "start": current, "end": end, "icon": channel["background"], "fallback": True, "live_program": False, "live": False})
        current = end

def fill_schedule_gaps(channel, events, start_time, end_time):
    scheduled = sorted(events, key=lambda x: (x["start"], -(x["end"] - x["start"]).total_seconds(), x["title"]))
    real_events = []
    for event in scheduled:
        event = dict(event)
        if real_events and event["start"] < real_events[-1]["end"]:
            if event["start"] == real_events[-1]["start"]:
                if event["end"] <= real_events[-1]["end"]:
                    continue
                real_events[-1] = event
                continue
            event["start"] = real_events[-1]["end"]
            if event["end"] <= event["start"]:
                continue
        real_events.append(event)
    result = []
    current = start_time
    for event in real_events:
        if event["start"] > current:
            add_filler_blocks(result, channel, current, event["start"])
        if event["end"] > current:
            event["start"] = max(event["start"], current)
            if event.get("source_xml") is not None:
                event["source_xml"].set("start", xmltv_datetime(event["start"]))
                event["source_xml"].set("stop", xmltv_datetime(event["end"]))
            result.append(event)
            current = event["end"]
    if current < end_time:
        add_filler_blocks(result, channel, current, end_time)
    return result

def create_no_schedule_channel(channel, start_time, end_time):
    return [{"channel_id": channel["id"], "channel_name": channel["name"], "title": channel["name"], "description": channel["description"], "start": start_time, "end": end_time, "icon": channel["background"], "fallback": True, "live_program": False, "live": False}]

def clean_events(events):
    events = [event for event in events if event.get("start") is not None and event.get("end") is not None and event["end"] > event["start"]]
    events.sort(key=lambda x: (x["channel_id"], x["start"], x["end"], x["title"]))
    seen = set()
    result = []
    for event in events:
        key = (event["channel_id"], event["start"].isoformat(), event["end"].isoformat(), event["title"])
        if key not in seen:
            seen.add(key)
            result.append(event)
    return result

def validate_timelines(events):
    grouped = {}
    for event in events:
        grouped.setdefault(event["channel_id"], []).append(event)
    valid = True
    for channel_id, channel_events in grouped.items():
        channel_events.sort(key=lambda x: (x["start"], x["end"]))
        previous = None
        for event in channel_events:
            if event["end"] <= event["start"]:
                print(f"Invalid timeline: {channel_id}: {event['title']} {event['start'].isoformat()} -> {event['end'].isoformat()}")
                valid = False
                continue
            if previous and event["start"] < previous["end"]:
                print(f"Overlap: {channel_id}: '{previous['title']}' {previous['start'].isoformat()} -> {previous['end'].isoformat()} overlaps '{event['title']}' {event['start'].isoformat()} -> {event['end'].isoformat()}")
                valid = False
            previous = event
    return valid

def generate_xml(events):
    root = ET.Element("tv", {"generator-info-name": "RadioEPG"})
    for channel in CHANNELS:
        channel_element = ET.SubElement(root, "channel", {"id": channel["id"]})
        ET.SubElement(channel_element, "display-name").text = channel["display"]
        ET.SubElement(channel_element, "display-name").text = channel["name"]
        if channel.get("icon"):
            ET.SubElement(channel_element, "icon", {"src": channel["icon"]})
    for event in events:
        programme = ET.SubElement(root, "programme", {"start": xmltv_datetime(event["start"]), "stop": xmltv_datetime(event["end"]), "channel": event["channel_id"]})
        is_live = event.get("live_program", False)
        ET.SubElement(programme, "title", {"lang": "en"}).text = event["title"]
        ET.SubElement(programme, "desc", {"lang": "en"}).text = event["description"]
        if event.get("icon"):
            ET.SubElement(programme, "icon", {"src": event["icon"]})
        set_live_metadata(programme, is_live)
    try:
        ET.indent(root, space="  ")
    except AttributeError:
        pass
    path = Path(XML_OUTPUT)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    xml = path.read_text(encoding="utf-8")
    xml = xml.replace("<?xml version='1.0' encoding='utf-8'?>", '<?xml version="1.0" encoding="utf-8"?>', 1)
    if "<!DOCTYPE tv SYSTEM" not in xml:
        xml = xml.replace('<?xml version="1.0" encoding="utf-8"?>', '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE tv SYSTEM "xmltv.dtd">', 1)
    xml = xml.replace("<live />", "<live/>").replace("<new />", "<new/>")
    path.write_text(xml, encoding="utf-8")

def generate_json(events):
    output = []
    for event in events:
        # Use the same station-local conversion as XMLTV so both feeds agree.
        start = station_datetime(event["start"])
        end = station_datetime(event["end"])
        output.append({"channel_id": event["channel_id"], "station_name": event["channel_name"], "title": event["title"], "description": event["description"], "start": start.isoformat(), "end": end.isoformat(), "icon": event["icon"], "fallback": event["fallback"], "live": event.get("live_program", False), "live_badge": "LIVE" if event.get("live_program", False) else "", "display_title": event["title"]})
    Path(JSON_OUTPUT).write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

def validate_xml():
    try:
        ET.parse(XML_OUTPUT)
        return True
    except Exception as error:
        print(f"XML validation FAILED: {error}")
        return False

def main():
    now = datetime.now(TIMEZONE)
    # Keep the rolling window aligned to the 5-minute update cadence.
    # This allows each GitHub Actions run to advance the EPG instead of
    # keeping the window fixed at the top of the hour.
    start_time = now.replace(
        minute=(now.minute // 5) * 5,
        second=0,
        microsecond=0,
    )
    end_time = start_time + timedelta(days=DAYS_AHEAD)
    schedule_start_date = start_time.date() - timedelta(days=1)
    all_events = []
    schedule_cache = {}
    streamer_directories = {}
    tunarr_channels, tunarr_events = fetch_tunarr_channels_and_schedule(start_time, end_time)
    CHANNELS.extend(tunarr_channels)
    update_combined_playlist(tunarr_channels)
    for station_slug in STATIONS.values():
        try:
            directory, _raw_streamers = build_streamer_directory(station_slug, station_base_url(station_slug))
            streamer_directories[station_slug] = directory
            print(f"Discovered {len(directory)} streamer name/ID mappings for {station_slug}")
        except Exception as error:
            print(f"Streamer directory fetch failed for {station_slug}: {error}")
            streamer_directories[station_slug] = {}
    for channel in CHANNELS:
        channel_id = channel["id"]
        if channel.get("source") == "tunarr":
            all_events.extend(fill_schedule_gaps(channel, tunarr_events[channel_id], start_time, end_time))
            continue
        if channel_id not in STATIONS:
            all_events.extend(create_no_schedule_channel(channel, start_time, end_time))
            continue
        station_slug = STATIONS[channel_id]
        if station_slug not in schedule_cache:
            api_base = station_base_url(station_slug)
            schedule_endpoint = f"{api_base}/api/station/{station_slug}/schedule"
            print(f"Loading {channel['name']} directly from AzuraCast schedule API: {schedule_endpoint}")
            schedule_cache[station_slug] = fetch_station_schedule(station_slug, schedule_start_date, end_time.date(), api_base)
            log_schedule_timestamp_formats(station_slug, schedule_cache[station_slug])
            print(f"Loaded {len(schedule_cache[station_slug])} schedule entries from {channel['name']} AzuraCast API.")
        actual_events = convert_schedule(channel, schedule_cache[station_slug], start_time, end_time, station_slug, streamer_directories.get(station_slug), station_base_url(station_slug))
        all_events.extend(fill_schedule_gaps(channel, actual_events, start_time, end_time))
    live_cam = next(channel for channel in CHANNELS if channel["id"] == "913AycltFMLiveStudioCam")
    mobile_cam = next(channel for channel in CHANNELS if channel["id"] == "913AycltFMMobileStudioCam")
    fm_channel = next(channel for channel in CHANNELS if channel["id"] == "913AycltFM")
    all_events = [event for event in all_events if event["channel_id"] not in {live_cam["id"], mobile_cam["id"]}]
    fm_station_slug = STATIONS["913AycltFM"]
    fm_events = convert_schedule(fm_channel, schedule_cache[fm_station_slug], start_time, end_time, fm_station_slug, streamer_directories.get(fm_station_slug), station_base_url(fm_station_slug))
    live_cam_events = []
    for event in fm_events:
        cam_event = dict(event)
        cam_event["channel_id"] = live_cam["id"]
        cam_event["channel_name"] = live_cam["name"]
        # Preserve AzuraCast DJ artwork for live shows; use the main
        # station background only for non-live scheduled programmes.
        if not cam_event.get("live_program"):
            cam_event["icon"] = fm_channel["background"]
        live_cam_events.append(cam_event)
    all_events.extend(fill_schedule_gaps(live_cam, live_cam_events, start_time, end_time))
    mobile_cam_events = []
    for event in fm_events:
        cam_event = dict(event)
        cam_event["channel_id"] = mobile_cam["id"]
        cam_event["channel_name"] = mobile_cam["name"]
        # Preserve AzuraCast DJ artwork for live shows; use the main
        # station background only for non-live scheduled programmes.
        if not cam_event.get("live_program"):
            cam_event["icon"] = fm_channel["background"]
        mobile_cam_events.append(cam_event)
    all_events.extend(fill_schedule_gaps(mobile_cam, mobile_cam_events, start_time, end_time))
    all_events = clean_events(all_events)
    if not validate_timelines(all_events):
        raise RuntimeError("EPG timeline validation failed")
    generate_xml(all_events)
    generate_json(all_events)
    if not validate_xml():
        raise RuntimeError("Generated XML validation failed")
    print(f"Generated {len(all_events)} EPG programmes.")

if __name__ == "__main__":
    main()
