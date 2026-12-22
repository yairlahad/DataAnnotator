"""Fetch: add the source's new images, with any annotations they already have, to the collection.

Where and what the images are is dataio's job (dataio/__init__.py); this step only turns each into a record. Every
record points to a file in the cache (an image from a folder or a network share is copied there), so a collection's
review works offline.
"""
import hashlib
import shutil
from pathlib import Path

COPIES = "images"  # the cache's folder for images copied from folders, one file per image id

import dataio
from dataio.formats import image_size
from core import meta as image_meta
from core.schema import Annotation, Box, ImageRecord


def image_id(path):
    """Id of an image from its content: the same image fetched twice, even from two places, is one record."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:16]


def kept(path, rid, cache):
    """The image's file the record points to: itself when already in the cache (MinIO downloads, video frames), else
    a copy in <cache>/images made once, so the collection does not need the source (e.g. a share off the VPN)."""
    path, cache = Path(path).resolve(), Path(cache).resolve()
    if path.is_relative_to(cache):
        return path
    copy = cache / COPIES / f"{rid}{path.suffix.lower()}"
    if not copy.exists():
        copy.parent.mkdir(parents=True, exist_ok=True)
        part = copy.with_suffix(".part")  # a copy cut short is never taken for the image
        shutil.copyfile(path, part)
        part.replace(copy)
    return copy


def to_annotation(a, made_by, status):
    """A dataio annotation as one of ours."""
    return Annotation(a.label, Box(a.x, a.y, a.w, a.h), 1.0, made_by, status)


def run(collection, meta_settings, user, imported="auto", in_use=frozenset(), every=100, **source):
    """Save a record for every new source image, with its meta (core/meta.py, from meta_settings); imported is the
    review status of annotations it already has (auto: check them, accepted: trust them). Images already there only
    get their meta refreshed, and their file copied into the cache when it was not yet. When the frame picking changed, frames of these videos no longer picked are removed,
    record and frame file to free the space (unless in_use: files other collections still show). Returns counts: added,
    refreshed, removed. Prints how many images it has read every `every` images (the GUI shows it)."""
    made_by = f"import:{source.get('annotations')}"
    n = {"added": 0, "refreshed": 0, "removed": 0}
    seen, videos, cache = set(), set(), source.get("cache", "cache")
    for img in dataio.read(**source):
        rid = image_id(img.path)
        seen.add(rid)
        if len(seen) % every == 0:
            print(f"{len(seen)} images read", flush=True)
        if "frame" in img.source:
            videos.add(img.source.get("path"))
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
        collection.save(ImageRecord(rid, path, w, h, full_meta, anns))
        n["added"] += 1
    for record in collection.records():
        src = record.meta.get("source", {})
        if "frame" in src and src.get("path") in videos and record.id not in seen:
            drop_frame(collection, record, in_use)
            n["removed"] += 1
    return n


def drop_frame(collection, record, in_use):
    """Remove a video frame no longer picked: its record, and its frame file unless another collection uses it (it is
    cut again if a higher rate wants it)."""
    collection.remove(record.id)
    if record.path not in in_use:
        Path(record.path).unlink(missing_ok=True)
