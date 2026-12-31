"""Duplicates: two rules of the data root's README that export enforces in a fruit folder (<task>/<fruit>, its pool and
test together):
    every frame is there once           found by its md5 (exact bytes; a re-saved or cropped copy is not caught)
    a recording is in one collection    a video's frames, however they were picked, are never in two collections
An export that breaks one stops and says which images and where; asked to, it leaves those images out instead (they
stay in the collection, only the export goes without them).

The fruit folder's frames.csv lists every frame in it (md5, collection as <part>/<name>, recording, frame), so the
check reads one file. Export keeps it up to date; when it is missing it is rebuilt from every recording's own
frames.csv (slow over the network, once). Exports outside the data root are not checked.
"""
import csv
from collections import defaultdict
from pathlib import Path

from core import meta as image_meta, share
from core.config import PARTS

INDEX = "frames.csv"  # the fruit folder's list of its frames; a recording's own frames.csv has the same name
COLUMNS = ["md5", "collection", "recording", "frame"]
SHOWN = 5  # image names given per place in a clash's message


class Clash(ValueError):
    """An export that would put images already in the fruit folder there again."""


def place(out):
    """The fruit folder an export to out (<fruit>/<part>/<collection>) goes into, and the collection's name in its
    index (<part>/<collection>); (None, None) for an export outside the data root's layout."""
    out = Path(out)
    if not str(out).startswith(share.DATA_ROOT) or out.parent.name not in PARTS:
        return None, None
    return out.parent.parent, f"{out.parent.name}/{out.name}"


def read(fruit):
    """Every frame of the fruit folder, as rows of its index; rebuilt first when it is missing."""
    if not (fruit / INDEX).is_file():
        rebuild(fruit)
    with open(fruit / INDEX, newline="") as fh:
        return list(csv.DictReader(fh))


def rebuild(fruit):
    """The fruit folder's index made again from every recording's own frames.csv."""
    rows = []
    for part in PARTS:
        if (fruit / part).is_dir():
            for collection in sorted(p for p in (fruit / part).iterdir() if p.is_dir()):
                rows += collection_rows(collection, f"{part}/{collection.name}")
    write(fruit, rows)


def collection_rows(folder, name):
    """The index rows of one collection's folder, from its recordings' frames.csv."""
    rows = []
    for recording in sorted(p for p in folder.iterdir() if p.is_dir() and (p / INDEX).is_file()):
        with open(recording / INDEX, newline="") as fh:
            rows += [{"md5": f["md5"], "collection": name, "recording": recording.name, "frame": f["frame"]}
                     for f in csv.DictReader(fh)]
    return rows


def write(fruit, rows):
    """The fruit folder's index, written whole through a temp file, so it is never left half written."""
    tmp = fruit / f".{INDEX}.tmp"
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["collection"], r["recording"], r["frame"])))
    tmp.replace(fruit / INDEX)


def clashes(records, out, collection, md5):
    """The records an export to out may not hold, {record id: where it already is}: an image whose md5 another
    collection of the fruit folder has, or of a recording another collection has. collection: its name (it names a
    folder of images); md5: an image's fingerprint (core/export.py)."""
    fruit, own = place(out)
    if fruit is None:
        return {}
    others = [r for r in read(fruit) if r["collection"] != own]
    by_md5 = {r["md5"]: f"{r['collection']}/{r['recording']}" for r in others}
    by_recording = {r["recording"]: f"{r['collection']}/{r['recording']}" for r in others}
    found = {}
    for r in records:
        if r.status != "deleted":
            where = by_recording.get(image_meta.recording_id(r.meta, collection)) or by_md5.get(md5(r.path))
            if where:
                found[r.id] = where
    return found


def message(records, found):
    """Why the export stopped, in words for a person: each place and the images already there."""
    names = {r.id: Path(r.path).name for r in records}
    by_place = defaultdict(list)
    for rid, where in found.items():
        by_place[where].append(names[rid])
    lines = [f"{len(n)} in {where}: {', '.join(sorted(n)[:SHOWN])}{', …' if len(n) > SHOWN else ''}"
             for where, n in sorted(by_place.items())]
    return (f"{len(found)} images are already in the training data (each frame and each recording may be there once):\n"
            + "\n".join(lines) + "\nExport without them, or remove them from the other collection first.")


def update(out):
    """The fruit folder's index after an export to out: the collection's rows replaced by what out holds now."""
    fruit, own = place(out)
    if fruit is not None:
        write(fruit, [r for r in read(fruit) if r["collection"] != own] + collection_rows(Path(out), own))


def forget(out):
    """The fruit folder's index without the collection of an export folder that was deleted."""
    fruit, own = place(out)
    if fruit is not None and (fruit / INDEX).is_file():
        write(fruit, [r for r in read(fruit) if r["collection"] != own])
