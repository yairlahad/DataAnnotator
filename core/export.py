"""Export: copy each finished image into its folder of the layout and write its labels there in every format asked.
Every folder also gets a video.json: where its video came from and how it was labelled.

New collections are exported into the company's data root, <DATA_ROOT>/<task>/<fruit>/<pool|test>/<collection>/<video>/
(rules in its README.md), whose index is rebuilt afterwards. The layout is a path template over an image's metadata
plus the export's part (the dataset split, e.g. pool), e.g. "{video}".

A first export writes a new folder. A collection already exported is exported again only when asked: "new" into the
next free folder beside it, or "replace", which updates the old folder in place with only what changed (images are
never changed, so only missing ones are copied; label files and video.json are compared; deleted images go).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import astuple
from datetime import datetime
from pathlib import Path

from core.review import unfinished

EXPORTED = ("accepted", "edited")  # box review states that go out: approved or adjusted by a person
AGAIN = ("new", "replace")  # how an exported collection is exported again
# The company's training data root (layout in its README.md). It differs per computer and may move to another
# machine, so .env can set it (DATA_ROOT); this is where it is today.
DATA_ROOT = os.environ.get("DATA_ROOT") or \
    "/run/user/1000/gvfs/smb-share:server=10.10.20.160,share=rnd/Development/AI/data/training_data_updated"
GVFS_SHARE = re.compile(r"smb-share:server=([^,/]+),share=([^,/]+)")  # how the file manager names a mounted share


def place(path):
    """Where a path lives, as a person would name it: smb://server/share for a network share, else the path."""
    m = GVFS_SHARE.search(str(path))
    return f"smb://{m[1]}/{m[2]}" if m else str(path)


def machine(path):
    """The short name people call a network share's machine, e.g. 160 for 10.10.20.160; "" when not on a share."""
    m = GVFS_SHARE.search(str(path))
    return (m[1].rsplit(".", 1)[-1] if re.fullmatch(r"[\d.]+", m[1]) else m[1]) if m else ""


def where(out):
    """An export folder as a person reads it, e.g. "160: OD/oranges/pool/x" (its levels under the data root); else
    the path."""
    if str(out).startswith(DATA_ROOT):
        rel = "/".join(Path(out).relative_to(DATA_ROOT).parts)
        return f"{machine(DATA_ROOT)}: {rel}" if machine(DATA_ROOT) else rel
    return place(out)


def latest(out, exports):
    """The collection's current export folder: the last one noted, else out (the config's)."""
    return Path(exports[-1]["to"]) if exports else Path(out)


def exists(path, kind="any"):
    """Whether path is there ("dir": as a folder); False when it cannot be checked, e.g. a network share mounted
    but out of reach (off the VPN), which raises an I/O error instead of saying no."""
    try:
        return Path(path).is_dir() if kind == "dir" else Path(path).exists()
    except OSError:
        return False


def is_exported(out):
    """True once the collection was exported: its export folder exists (False while it cannot be reached)."""
    return bool(out) and exists(out)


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


def unreachable(out):
    """Why the data root cannot take an export to out, or "": not connected, or no such task/fruit folder (making
    one would scatter its layout). Exports elsewhere are not checked."""
    if not str(out).startswith(DATA_ROOT):
        return ""
    if not exists(DATA_ROOT, "dir"):
        hint = (" Connect it in the file manager (Other Locations), then export again." if GVFS_SHARE.search(DATA_ROOT)
                else " Check that its drive is connected, or set DATA_ROOT in .env.")
        return f"The export location {place(DATA_ROOT)} is not reachable from this computer.{hint}"
    fruit = Path(out).parents[1]
    return "" if exists(fruit, "dir") else f"The export location has no folder {fruit.relative_to(DATA_ROOT)} for this task and fruit."


def problem(records, out, again=None):
    """Why the collection cannot be exported to out now, in words for a person, or "" when it can."""
    if left := unfinished(records):
        return f"{len(left)} images are not done yet: complete them first."
    if is_exported(out) and again not in AGAIN:
        return f"It is already exported to {where(out)}; export it again as a new folder or replacing that one."
    return unreachable(out)


def next_version(out):
    """The first free folder beside an export, for exporting it again apart: <collection>_v2, _v3, ... counted from
    the collection's first folder, whichever version out is."""
    base = re.sub(r"_v\d+$", "", str(out))
    n = 2
    while Path(f"{base}_v{n}").exists():
        n += 1
    return Path(f"{base}_v{n}")


def target(out, again):
    """The folder an export goes to: out itself (first time, or replacing), else beside it."""
    out = Path(out)
    return next_version(out) if out.exists() and again == "new" else out


def run(records, exporters, classes, layout, part, out, again=None):
    """Export the finished collection and return the folder it went to (beside out for again="new"); ValueError
    with the reason, in words for a person, when it cannot."""
    records = list(records)
    if why := problem(records, out, again):
        raise ValueError(why)
    new = target(out, again)
    try:
        if new.exists():
            update(records, exporters, classes, layout, part, new)
        else:
            write_new(records, exporters, classes, layout, part, new)
    except OSError as err:
        raise ValueError(f"could not write to {where(new)}: {err.strerror or err}. "
                         "Check the folder can be written, then export again.") from None
    return new


def write_new(records, exporters, classes, layout, part, root):
    """The export in the new folder root; on any failure the folder is removed, so no half export counts as done."""
    root.mkdir(parents=True)
    try:
        write(records, exporters, classes, layout, part, root)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def update(records, exporters, classes, layout, part, out):
    """Bring an earlier export up to date with only what changed: the export is made in a local folder with links to
    the images, then synced into out."""
    staging = Path(tempfile.mkdtemp(prefix="export-"))
    try:
        write(records, exporters, classes, layout, part, staging, link=True, collection=out.name)
        n = sync(staging, out)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    print(f"replaced: {n['images']} images added, {n['labels']} label files updated, {n['removed']} files removed",
          flush=True)


def sync(staging, out):
    """Make out hold exactly what staging holds, writing only what differs: an image (a link) when missing or of
    another size, a small file (labels, video.json) when its bytes differ; files staging lacks are removed."""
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


def refresh_index(out):
    """Rebuild the index of the data root's fruit folder the export went into (<fruit>/<part>/<collection>), as its
    README asks after adding videos; nothing where there is no make_index.py."""
    fruit = Path(out).parents[1]
    if (fruit / "make_index.py").is_file():
        print(f"updating the index of {fruit.name} (reads every label there; a few minutes on a network share)", flush=True)
        done = subprocess.run([sys.executable, "make_index.py"], cwd=fruit, capture_output=True, text=True)
        if done.returncode:
            why = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no message"]
            raise ValueError(f"the export is written, but rebuilding the index of {fruit.name} failed ({why[0]}). "
                             "Export again (Replace) later to rebuild it.")
        print(done.stdout.strip(), flush=True)


def folder(layout, record, part):
    """The image's folder under the export root, from its metadata and the part."""
    try:
        return layout.format(**{**record.meta, "part": part})
    except KeyError as e:
        raise ValueError(f"image {record.path} has no '{e.args[0]}' in its metadata, needed by the layout") from None


def kept(record, classes):
    """The annotations to export: a known class, approved or adjusted by a person."""
    return [a for a in record.annotations if a.label in classes and a.status in EXPORTED]


def write(records, exporters, classes, layout, part, root, link=False, collection=None):
    """Every image not deleted, with its labels and its folder's video.json, into root (images linked, not copied,
    with link; collection: its name in video.json, else root's)."""
    groups = defaultdict(list)
    for r in records:
        if r.status != "deleted":
            groups[folder(layout, r, part)].append(r)
    for sub, group in groups.items():
        out_dir = root / sub
        out_dir.mkdir(parents=True, exist_ok=True)
        items = [(copy_image(r, out_dir, link), r, kept(r, classes)) for r in group]
        for exporter in exporters:
            exporter.write(items, classes, out_dir)
        about = video_info(out_dir.name, collection or root.name, group, sum(len(k) for _, _, k in items))
        (out_dir / "video.json").write_text(json.dumps(about, indent=1))


def video_info(name, collection, group, boxes):
    """The folder's video.json, with the keys the data root's README and make_index.py read (null when not known):
    the video and where it was shot, who labelled it, its frames and boxes; a folder of images that are no video
    frames gets one too, its video null."""
    meta, src = group[0].meta, group[0].meta.get("source", {})
    models = sorted({a.made_by.split(":")[0] for r in group for a in r.annotations if not a.made_by.startswith("human")})
    people = sorted({h["by"] for r in group for h in r.history if not h.get("event")})
    time = meta.get("time") or ""
    video = Path(src["path"]).stem.removesuffix("_C") if "fps" in src else None
    site = ", ".join(meta[k] for k in ("company", "farm") if meta.get(k)) or None
    return {**{k: v for k, v in meta.items() if k not in ("source", "video")},
            "name": name, "video": video, **{k: meta.get(k) for k in ("drone", "flight", "segment", "date", "field")},
            "time": f"{time[:2]}:{time[2:4]}:{time[4:6]}" if len(time) == 6 and time.isdigit() else (time or None),
            "site": site, src.get("type", "source"): "/".join(filter(None, [src.get("bucket"), src.get("path")])),
            "labels": f"{', '.join(models) or 'no model'} pre-labels, checked by hand in DataAnnotator"
                      + (f" ({', '.join(people)})" if people else ""),
            "notes": (f"every {src['frame_step']}th frame of a {src['fps']:g} fps video; frame = frame number in it"
                      if "fps" in src else "images, not video frames: one folder, never split"),
            "frames": len(group), "boxes": boxes, "collection": collection}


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
