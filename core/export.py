"""Export: copy each finished image into its folder of the layout and write its labels there in every format asked.
A file describes the folder it is in, so a folder can be moved or copied whole (rules in the fruit folder's README.md):
    <collection>/collection.json                why these flights were grouped (their links), labelling, export
    <collection>/recordings.csv                 one line per recording, made from the files below (never edited)
    <collection>/<recording>/recording.json     where and how it was recorded (company ... flight, segment), camera, tags
    <collection>/<recording>/frames.csv         one row per frame: its boxes and md5
    <collection>/<recording>/<frame>.png + labels
A recording is one video of one segment of one drone's flight, its folder named <drone>_<flight>_<segment>_vid_<date>_<time>.

New collections are exported into the company's data root, <DATA_ROOT>/<task>/<fruit>/<pool|test>/<collection>/<video>/.
The layout is a path template over an image's metadata
plus the export's part (the dataset split, e.g. pool), e.g. "{video}".

A first export writes a new folder. A collection already exported is exported again only when asked, replacing its
folder in place with only what changed (images are never changed, so only missing ones are copied; label files and
the json files are compared; deleted images go). There is no second copy beside it: each frame is in the data once.

Before writing, images already in the fruit folder stop the export (core/duplicates.py); skip_existing leaves them
out instead. After it, the fruit folder's frames.csv is brought up to date.
"""
import csv
import getpass
import hashlib
import json
import shutil
import tempfile
from collections import defaultdict
from dataclasses import astuple
from datetime import datetime
from pathlib import Path

from core import config, duplicates, meta as image_meta, plugins, share
from core.review import FINISHED, unfinished

COLLECTION_FILE, RECORDINGS_FILE = "collection.json", "recordings.csv"
RECORDING_FILE, FRAMES_FILE = image_meta.RECORDING_FILE, "frames.csv"
RECORDINGS_COLUMNS = ["recording", "company", "site", "field", "date", "drone", "flight", "segment", "frames", "boxes",
                      "tags"]  # the overview's columns, read from each recording.json
EXPORTED = ("accepted", "edited")  # box review states that go out: approved or adjusted by a person
AGAIN = ("replace",)  # how an exported collection is exported again


def latest(out, exports):
    """The collection's current export folder: the last one noted, else out (the config's)."""
    return Path(exports[-1]["to"]) if exports else Path(out)


def is_exported(out):
    """True once the collection was exported: its export folder exists (False while it cannot be reached)."""
    return bool(out) and share.exists(out)


def fingerprint(records):
    """A short digest of what an export is made of (each image's status, its boxes, their review states), to tell
    later whether the collection changed since it was exported."""
    state = sorted((r.id, r.status, [(a.label, astuple(a.shape), a.status) for a in r.annotations]) for r in records)
    return hashlib.sha1(json.dumps(state).encode()).hexdigest()[:16]


def changed_since(records, last):
    """True when the review work differs from the last export (last: its log entry). Exports noted before
    fingerprints were kept are compared by the time of each box change instead."""
    if not last:
        return False
    if "state" in last:
        return fingerprint(records) != last["state"]
    at = datetime.fromisoformat(last["at"]).astimezone()
    return any(a.changed_at and datetime.fromisoformat(a.changed_at) > at for r in records for a in r.annotations)


def going_out(records, only_done=False):
    """The images an export takes: all of them, or with only_done those finished, leaving out the ones in review."""
    return [r for r in records if r.status in FINISHED] if only_done else list(records)


def problem(records, out, again=None):
    """Why the collection cannot be exported to out now, in words for a person, or "" when it can."""
    if left := unfinished(records):
        return f"{len(left)} images are not done yet: complete them first, or export only the done ones."
    if not any(r.status == "done" for r in records):
        return "No image is done yet."
    if is_exported(out) and again not in AGAIN:
        return f"It is already exported to {share.where(out)}; export it again replacing that one."
    return share.unreachable(out)


def side(cfg, part=None):
    """The side (pool or test) the collection is exported to: the one its config fixed, else part, which its first
    export picks; ValueError when there is neither."""
    part = cfg["export"].get("part") or part
    if part not in config.PARTS:
        raise ValueError("Choose pool (trained on) or test (only for scoring models) for its first export.")
    return part


def export(cfg, again=None, skip_existing=False, part=None, only_done=False):
    """The finished collection into its export folder, noted in the collection; a first export fixes its side (part:
    pool or test) in its config. Images already in the training data stop it (duplicates.Clash, saying which and
    where), unless skip_existing: then they are left out of the export. only_done: images still in review are left out
    too, instead of stopping it."""
    e, store = cfg["export"], config.store(cfg)
    everything, described = list(store.records()), store.recordings()
    records = going_out(everything, only_done)
    part = side(cfg, part)
    out = latest(config.export_folder(e["out"], part), store.exports())
    if why := problem(records, out, again):
        raise ValueError(why)
    found = duplicates.clashes(records, out, cfg["name"], md5)
    if found and not skip_existing:
        raise duplicates.Clash(duplicates.message(records, found))
    out = build([r for r in records if r.id not in found], [plugins.create("exporters", {"name": f}) for f in e["formats"]],
                list(cfg["classes"]), e.get("layout", ""), part, out, again, cfg["source"],
                lambda group: described.get(image_meta.recording_id(group[0].meta, cfg["name"])))
    duplicates.update(out)
    if not e.get("part"):
        config.set_part(cfg["_file"], part)
    store.log_export({"at": datetime.now().isoformat(timespec="minutes"), "by": getpass.getuser(),
                      "how": again or "first", "to": str(out), "state": fingerprint(everything),
                      **({"left_out": len(found)} if found else {}),
                      **({"not_done": len(everything) - len(records)} if only_done else {})})
    print(f"exported to {share.where(out)}" + (f", {len(found)} images already in the training data left out" if found else ""),
          flush=True)


def build(records, exporters, classes, layout, part, out, again=None, source=None, described=None):
    """Export the finished collection into out and return it; ValueError with the reason, in words for a person, when it cannot. source: the collection's source settings (its links and
    the cache where fetch keeps the flights' side files); described: a folder's images -> their recording.json kept
    by fetch (None: made from the images' meta now)."""
    source = source or {}
    records = list(records)
    if why := problem(records, out, again):
        raise ValueError(why)
    new = Path(out)
    try:
        if new.exists():
            update(records, exporters, classes, layout, part, new, source, described)
        else:
            write_new(records, exporters, classes, layout, part, new, source, described)
    except OSError as err:
        raise ValueError(f"could not write to {share.where(new)}: {err.strerror or err}. "
                         "Check the folder can be written, then export again.") from None
    return new


def write_new(records, exporters, classes, layout, part, root, source, described=None):
    """The export in the new folder root; on any failure the folder is removed, so no half export counts as done."""
    root.mkdir(parents=True)
    try:
        write(records, exporters, classes, layout, part, root, source, described=described)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def update(records, exporters, classes, layout, part, out, source, described=None):
    """Bring an earlier export up to date with only what changed: the export is made in a local folder with links to
    the images, then synced into out."""
    staging = Path(tempfile.mkdtemp(prefix="export-"))
    try:
        write(records, exporters, classes, layout, part, staging, source, link=True, collection=out.name,
              described=described)
        n = sync(staging, out)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    print(f"replaced: {n['images']} images added, {n['labels']} label files updated, {n['removed']} files removed",
          flush=True)


def sync(staging, out):
    """Make out hold exactly what staging holds, writing only what differs: an image (a link) when missing or of
    another size, a small file (labels, json) when its bytes differ; files staging lacks are removed."""
    n = {"images": 0, "labels": 0, "removed": 0}
    want = {p.relative_to(staging) for p in staging.rglob("*") if p.is_file()}
    for rel in sorted(want):
        src, dst = staging / rel, out / rel
        image = src.is_symlink()
        if dst.exists() and (dst.stat().st_size == src.stat().st_size if image else dst.read_bytes() == src.read_bytes()):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        n["images" if image else "labels"] += 1
    for p in sorted(out.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if p.is_file() and p.relative_to(out) not in want:
            p.unlink()
            n["removed"] += 1
        elif p.is_dir() and not any(p.iterdir()):
            p.rmdir()
    return n


def folder(layout, record, part):
    """The image's folder under the export root, from its metadata and the part."""
    try:
        return layout.format(**{**record.meta, "part": part})
    except KeyError as e:
        raise ValueError(f"image {record.path} has no '{e.args[0]}' in its metadata, needed by the layout") from None


def kept(record, classes):
    """The annotations to export: a known class, approved or adjusted by a person."""
    return [a for a in record.annotations if a.label in classes and a.status in EXPORTED]


def write(records, exporters, classes, layout, part, root, source, link=False, collection=None, described=None):
    """Every image not deleted, with its labels, into its recording's folder under root with the folder's
    recording.json (as fetch kept it, see build) and frames.csv; then the collection's collection.json and
    recordings.csv (images linked, not copied, with link; collection: its name, else root's)."""
    cache = source.get("cache", "cache")
    groups = defaultdict(list)
    for r in records:
        if r.status != "deleted":
            groups[folder(layout, r, part)].append(r)
    recordings = []
    for sub, group in sorted(groups.items()):
        out_dir = root / sub
        out_dir.mkdir(parents=True, exist_ok=True)
        items = [(copy_image(r, out_dir, link), r, kept(r, classes)) for r in group]
        for exporter in exporters:
            exporter.write(items, classes, out_dir)
        frames = sorted(({"frame": name, "boxes": len(k), "md5": md5(r.path)} for name, r, k in items),
                        key=lambda f: f["frame"])
        write_csv(out_dir / FRAMES_FILE, frames, ["frame", "boxes", "md5"])
        about = (described and described(group)) or image_meta.recording([r.meta for r in group], cache)
        info = recording_info(about, frames)
        write_json(out_dir / RECORDING_FILE, info)
        recordings.append({"recording": sub, **info})
    kept_records = [r for g in groups.values() for r in g]
    write_json(root / COLLECTION_FILE, collection_info(collection or root.name, kept_records, recordings, source))
    write_csv(root / RECORDINGS_FILE, [overview(r) for r in recordings], RECORDINGS_COLUMNS)


def write_json(path, data):
    """A json file the way every export writes one."""
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def write_csv(path, rows, columns):
    """A csv file of rows with these columns (other keys left out)."""
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def md5(path):
    """A file's fingerprint: the same md5 means the same bytes, so the same image shows up in two places."""
    with open(path, "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()


def recording_info(about, frames):
    """A recording's recording.json: its description (core/meta.py, kept by fetch) and its counts."""
    return {**about,
            "frames": len(frames), "boxes": sum(f["boxes"] for f in frames)}


def collection_info(name, records, recordings, source):
    """The collection's collection.json: what its creator chose (its description, its links: the flights it was made
    from), how it was labelled, who checked it, when it was exported, and its totals. Where each recording was made is in its own
    recording.json: a collection may join flights of any company, site or drone."""
    models = sorted({a.made_by.split(":")[0] for r in records for a in r.annotations if not a.made_by.startswith("human")})
    people = sorted({h["by"] for r in records for h in r.history if not h.get("event")})
    return {"collection": name, **({"description": source["description"]} if source.get("description") else {}),
            "links": config.sources(source),
            "labels": f"{', '.join(models) or 'no model'} pre-labels, checked by hand in DataAnnotator",
            "checked_by": people, "exported": datetime.now().isoformat(timespec="minutes"),
            "exported_by": getpass.getuser(), "recordings": len(recordings),
            "frames": sum(r["frames"] for r in recordings), "boxes": sum(r["boxes"] for r in recordings)}


def overview(recording):
    """A recording's line in recordings.csv: the fields people scan for, its tags as their reasons."""
    return {**recording, "tags": "; ".join(t["reason"] for t in recording.get("tags", []) if t.get("reason"))}


def copy_image(record, out_dir, link=False):
    """Copy the image into out_dir under its own name (or link to it); two images of one folder may not share a name."""
    src = Path(record.path)
    dst = out_dir / src.name
    if dst.exists():
        raise ValueError(f"two images named {src.name} land in {out_dir}: add a layout level that tells them apart")
    if link:
        dst.symlink_to(src.resolve())
    else:
        shutil.copyfile(src, dst)  # bytes only: network shares (GVFS) refuse copying permissions
    return dst.name
