"""Fetch: add the sources' new images, with any annotations they already have, to the collection, and describe each
of its recordings once (its recording.json, kept in the collection).

Where and what the images are is dataio's job (dataio/__init__.py); this step only turns each into a record. Every
record points to a file in the cache (an image from a folder or a network share is copied there), so a collection's
review works offline.
"""
import getpass
import hashlib
import shutil
from collections import defaultdict
from pathlib import Path

import dataio
from dataio.formats import image_size
from core import config, meta as image_meta
from core.schema import Annotation, Box, ImageRecord

COPIES = "images"  # the cache's folder for images copied from folders: <id>/<its name>, one per image
META_SETTINGS = ("meta", "path_meta", "name_meta", "lookups")  # source keys that describe images (core/meta.py)
NOT_READ = ("description",)  # source keys for people only (menu, collection.json): no part of reading the images


def fetch(cfg):
    """Bring the new images of every source into the collection. One of several that cannot be read does not stop the
    others: returns what went wrong, a line per such source; when none can be read the error is raised."""
    source = {k: v for k, v in cfg["source"].items() if k not in NOT_READ}
    meta_settings = {k: source.pop(k) for k in META_SETTINGS if k in source}
    places, store, in_use = config.sources(source), config.store(cfg), images_of_others(cfg)
    earlier, problems = set(), []
    for i, place in enumerate(places):
        try:
            n = add_images(store, {**meta_settings, "collection": folder_name(cfg["name"], i)}, getpass.getuser(),
                           in_use=in_use, earlier=earlier, **{**source, "path": place})
        except Exception as err:
            problems.append(f"could not read {place}: {err}")
            if len(problems) == len(places):
                raise
            print(problems[-1], flush=True)
            continue
        print(", ".join(f"{k} {v}" for k, v in n.items() if v or k == "added") + " images", flush=True)
    store.save_recordings(describe_recordings(store.records(), cfg["name"], source.get("cache", "cache")))
    return problems


def folder_name(collection, i):
    """What the i-th source's plain images are exported under: a folder per source, as two may hold the same file
    names. The first keeps the collection's own name."""
    return f"{collection}_{i + 1}" if i else collection


def describe_recordings(records, collection, cache):
    """Each recording's recording.json (core/meta.py), from its images' meta and the flight's side files fetch
    downloaded to the cache, by recording name."""
    groups = defaultdict(list)
    for r in records:
        groups[image_meta.recording_id(r.meta, collection)].append(r.meta)
    return {name: image_meta.recording(metas, cache) for name, metas in groups.items()}


def images_of_others(cfg):
    """The image files the other collections (configs beside cfg's) point to, so fetch never deletes them."""
    folder = Path(cfg["_file"]).parent
    others = [config.load(folder / f"{n}.yaml") for n in config.names(folder) if n != cfg["name"]]
    return {r.path for o in others for r in config.store(o).records()}


def image_id(path):
    """Id of an image from its content: the same image fetched twice, even from two places, is one record."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:16]


def kept(path, rid, cache):
    """The image's file the record points to: itself when already in the cache (MinIO downloads, video frames), else
    a copy in <cache>/images made once, so the collection does not need the source (e.g. a share off the VPN)."""
    path, cache = Path(path).resolve(), Path(cache).resolve()
    if path.is_relative_to(cache):
        return path
    copy = cache / COPIES / rid / path.name  # its own name kept: export names files by it
    if not copy.exists():
        copy.parent.mkdir(parents=True, exist_ok=True)
        part = copy.with_suffix(".part")  # a copy cut short is never taken for the image
        shutil.copyfile(path, part)
        part.replace(copy)
    return copy


def to_annotation(a, made_by, status):
    """A dataio annotation as one of ours."""
    return Annotation(a.label, Box(a.x, a.y, a.w, a.h), 1.0, made_by, status)


def add_images(collection, meta_settings, user, imported="auto", in_use=frozenset(), earlier=None, every=100, **source):
    """Save a record for every new source image, with its meta (core/meta.py, from meta_settings); imported is the
    review status of annotations it already has (auto: check them, accepted: trust them). Images already there only
    get their meta refreshed, and their file copied into the cache when it was not yet. When the frame picking changed, frames of these videos no longer picked are removed,
    record and frame file to free the space (unless in_use: files other collections still show). earlier: ids of images the
    sources before this one brought, left as they are; this source's are added to it. Returns counts: added,
    refreshed, removed. Prints how many images it has read every `every` images (the GUI shows it)."""
    made_by = f"import:{source.get('annotations')}"
    n = {"added": 0, "refreshed": 0, "removed": 0}
    earlier = set() if earlier is None else earlier
    seen, videos, cache = set(), set(), source.get("cache", "cache")
    for img in dataio.read(**source):
        rid = image_id(img.path)
        seen.add(rid)
        if len(seen) % every == 0:
            print(f"{len(seen)} images read", flush=True)
        if "frame" in img.source:
            videos.add(img.source.get("path"))
        if rid in earlier:
            continue
        full_meta = image_meta.of(img.source, **meta_settings)
        path = str(kept(img.path, rid, cache))
        if collection.has(rid):
            record = collection.load(rid)
            if (record.meta, record.path) != (full_meta, path):
                record.meta, record.path = full_meta, path
                collection.save(record)
                n["refreshed"] += 1
            continue
        anns = [to_annotation(a, made_by, imported) for a in img.annotations]
        w, h = image_size(img.path)
        record = ImageRecord(rid, path, w, h, full_meta, anns)
        collection.save(record)
        n["added"] += 1
    for record in collection.records():
        src = record.meta.get("source", {})
        if "frame" in src and src.get("path") in videos and record.id not in seen and record.id not in earlier:
            drop_frame(collection, record, in_use)
            n["removed"] += 1
    earlier |= seen
    return n


def drop_frame(collection, record, in_use):
    """Remove a video frame no longer picked: its record, and its frame file unless another collection uses it (it is
    cut again if a higher rate wants it)."""
    collection.remove(record.id)
    if record.path not in in_use:
        Path(record.path).unlink(missing_ok=True)
