"""Meta: what an image is (fruit, country, site, date, ...). Export lays folders out by it; the GUI's collection menu
lists it under Data.

Each image's meta is gathered from three settings of its source, later ones adding to earlier ones:
    meta        the same values for every image, e.g. {fruit: oranges, scene: day}
    path_meta   values read from the levels of its source path, e.g. "{company}/{site}/{field}/{date}"
    name_meta   values read from the parts of its source file name, e.g. "vid_*_{time}_*" for vid_261027_184323_C.avi
    lookups     values found from another field, e.g. {country: {from: company, values: {LDC: brazil}}}
and the source itself (where the image came from) is kept under "source".
Images from MinIO follow the company's flight folders, so for them the three default to the constants below.
"""
import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

# How the company stores flights on MinIO, e.g. LDC/Monte.Belo.Farm/Orange.Valencia.415/2026-10-27/mpu-602/r433/3/10/
# vid_261027_184323_C.avi (checked on the gcs-downloaded bucket, 2026-12-10: LDC, Mesfruits, Rivoira).
MINIO_PATH = "{company}/{site}/{field}/{date}/{unit}/{drone}/{flight}/{segment}"
MINIO_NAME = "vid_*_{time}_*"  # the video's start time, e.g. 184323
COUNTRIES = {"LDC": "brazil", "Rivoira": "italy", "Mesfruits": "france"}  # company -> country (RND mixes countries)
TIMEZONES = {"brazil": "America/Sao_Paulo", "italy": "Europe/Rome", "france": "Europe/Paris"}  # country -> its farms' time zone
MINIO_LOOKUPS = {"country": {"from": "company", "values": COUNTRIES}}
# A video's folder name in the data root's layout (its README.md): <drone>_<flight>_<segment>_vid_<YYMMDD>_<HHMMSS>,
# X for a part not known. The file name already carries vid_<YYMMDD>_<HHMMSS>, after it the channel (_C colour).
# Images that are no video frames are one folder per collection, X_X_X_<collection> (never split, same README).
VIDEO_PARTS = ("drone", "flight", "segment")
RECORDING_FILE = "recording.json"  # the share's description of a recording, in its folder (core/export.py writes it)


def path_fields(template, path, sep="/"):
    """Values read from a source path (or a name) by a template of its first levels, split by sep: {name} keeps that
    level under name, * skips it, levels past the template are ignored."""
    fields = {}
    for want, got in zip(template.strip(sep).split(sep), path.strip(sep).split(sep)):
        if want.startswith("{") and want.endswith("}"):
            fields[want[1:-1]] = got
    return fields


def looked_up(fields, lookups):
    """Values found from other fields, e.g. the country of the company; a value the table lacks is left out."""
    found = {}
    for name, rule in lookups.items():
        value = rule["values"].get(fields.get(rule["from"]))
        if value is not None:
            found[name] = value
    return found


def of(source, meta=None, path_meta=None, lookups=None, name_meta=None, collection=""):
    """An image's meta from its source (where it came from) and its source's meta settings; a setting left out
    falls back to the company's MinIO convention for MinIO images, else to nothing. Its video is the folder it is
    exported to (needs the collection's name for images that are no video frames)."""
    minio = source.get("type") == "minio"
    path_meta = path_meta if path_meta is not None else (MINIO_PATH if minio else "")
    name_meta = name_meta if name_meta is not None else (MINIO_NAME if minio else "")
    lookups = lookups if lookups is not None else (MINIO_LOOKUPS if minio else {})
    path = source.get("path", "")
    stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    fields = {**(meta or {}), **path_fields(path_meta, path),
              **(path_fields(name_meta, stem, "_") if name_meta else {})}
    if "fps" in source:
        fields.setdefault("video", video_name(fields, stem))
    elif collection:
        fields.setdefault("video", recorded_in(path) or recording_id(fields, collection))
    return {**fields, **looked_up(fields, lookups), "source": source}


@lru_cache(maxsize=None)
def recorded_in(path):
    """The recording a file of the training data share is in: its folder's name when the folder holds a
    recording.json (a collection fetched back from the share keeps its recordings), else ""."""
    folder = Path(path).parent
    return folder.name if path and (folder / RECORDING_FILE).is_file() else ""


def shared_recording(source):
    """A recording's description as the share's recording.json gives it, for a frame fetched back from the share (its
    counts left out: export counts again); None for any other image."""
    if source.get("type") != "local" or not recorded_in(source.get("path", "")):
        return None
    info = json.loads((Path(source["path"]).parent / RECORDING_FILE).read_text())
    return {k: v for k, v in info.items() if k not in ("frames", "boxes")}


def recording_id(meta, collection):
    """The recording an image belongs to, named as its folder in the share: its video, else the collection's one
    folder of images (X_X_X_<collection>)."""
    return meta.get("video") or "_".join(["X"] * len(VIDEO_PARTS) + [collection])


def video_name(fields, stem):
    """A video frame's folder name in the share's layout, e.g. r433_3_10_vid_261027_184323."""
    name = stem.rsplit("_", 1)[0] if re.search(r"_[A-Z]+$", stem) else stem  # drop the channel, e.g. _C
    return "_".join([*(fields.get(k) or "X" for k in VIDEO_PARTS), name])


def flight_folder(source):
    """The flight's folder in the bucket a MinIO frame came from (its video is in one of the flight's segments)."""
    return "/".join(source.get("path", "").split("/")[:len(MINIO_PATH.split("/")) - 1])


def video_file(cache, source):
    """The video on this machine that a frame was cut from (its meta's source)."""
    path = Path(source.get("path", ""))
    return Path(cache) / "minio" / source.get("bucket", "") / path if source.get("type") == "minio" else path


def camera(cache, source):
    """The camera that took a MinIO flight's frames, from the flight's systemConfig.json in the cache (fetch downloads
    it): its type, resolution and frame rate; None when it is not there."""
    path = Path(cache) / "minio" / source.get("bucket", "") / flight_folder(source) / "systemConfig.json"
    if source.get("type") != "minio" or not path.is_file():
        return None
    cam = json.loads(path.read_text())["DEVICES"]["CAMERAS"]["FRONT_CAMERA"]  # the colour video (_C) is its
    return {"type": cam["HEADER"]["TYPE"], "resolution": cam["INIT_VALUES"]["RESOLUTION"],
            "fps": cam["INIT_VALUES"]["FPS"]}


def flight_zone(cache, source, drone):
    """The zone a drone flew in its flight, from the flight's FLIGHT_ZONES.json in the cache (fetch downloads it): its
    number, how many zones the field was split into, and the drones of the others; None when it is not there."""
    path = Path(cache) / "minio" / source.get("bucket", "") / flight_folder(source) / "FLIGHT_ZONES.json"
    if source.get("type") != "minio" or not path.is_file():
        return None
    text = path.read_text()
    count = re.search(r'"NUM_ZONES"\s*:\s*"?(\d+)', text)  # the drone writes the zones' map unescaped: not JSON
    zones = dict(re.findall(r'"(\d+)"\s*:\s*"([^"]+)"', text))
    zone = next((z for z, d in zones.items() if d == drone), None)
    return {"zone": zone and int(zone), "of": int(count.group(1)) if count else len(zones),
            "others": [d for z, d in sorted(zones.items(), key=lambda x: int(x[0])) if d != drone]}


def tags(cache, source):
    """The events tagged during a MinIO frame's segment (e.g. an emergency landing), from its TagDescription.txt in
    the cache: each with its time, reason and description; [] when there are none."""
    path = Path(cache) / "minio" / source.get("bucket", "") / Path(source.get("path", "")).parent / "TagDescription.txt"
    if source.get("type") != "minio" or not path.is_file():
        return []
    found = []
    for block in path.read_text().split("---"):
        fields = dict(line.split(": ", 1) for line in block.strip().splitlines() if ": " in line)
        tag = {"at": fields.get("tagged at"), "reason": fields.get("reason"), "description": fields.get("description")}
        if fields and tag not in found:  # the drone may write the same tag more than once
            found.append(tag)
    return found


def local_time(date, time, country):
    """When a recording started at the farm, e.g. "2026-12-02 17:12", from its file name's date and time (the drone's
    clock, UTC); "" when they are no date and time, or the country's time zone is not known."""
    if country not in TIMEZONES:
        return ""
    try:
        utc = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return ""
    return utc.astimezone(ZoneInfo(TIMEZONES[country])).strftime("%Y-%m-%d %H:%M")


def recording(metas, cache):
    """A recording (one video of one segment of a drone's flight, or a folder of images) as its images' metas tell
    it: where and how it was made, where it is stored, its camera and the events tagged during it. Export writes it
    as recording.json; the collection menu shows it. duration_s: the whole video's length in seconds; flight_zone: the
    zone of the field its drone flew."""
    meta, src = metas[0], metas[0].get("source", {})
    if (shared := shared_recording(src)) is not None:
        return shared
    time = meta.get("time") or ""
    where = src.get("path", "") if "fps" in src else str(Path(src.get("path", "")).parent)  # its video, or its folder
    return {**{k: v for k, v in meta.items() if k not in ("source", "video", "fruit", "time")},
            **({"time": f"{time[:2]}:{time[2:4]}:{time[4:6]}" if len(time) == 6 and time.isdigit() else time}
               if time else {}),
            **({"local_time": local} if (local := local_time(meta.get("date"), time, meta.get("country"))) else {}),
            src.get("type", "source"): "/".join(filter(None, [src.get("bucket"), where])),
            **({"duration_s": round(src["frames"] / src["fps"], 1)} if "fps" in src and src.get("frames") else {}),
            "frames_picked": (f"every {src['frame_step']}th frame of a {src['fps']:g} fps video"
                              + (f", the sharpest of {src['sharpest_of']} there" if "sharpest_of" in src else "")
                              + "; frame = frame number"
                              if "fps" in src else "images, not video frames: one folder, never split"),
            "camera": camera(cache, src), "flight_zone": flight_zone(cache, src, meta.get("drone")),
            "tags": tags(cache, src)}

