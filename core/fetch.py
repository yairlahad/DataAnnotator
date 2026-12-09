"""Fetch: add the source's new images, with any annotations they already have, to the project.

Where and what the images are is dataio's job (dataio/__init__.py); this step only turns each into a record.
"""
import hashlib

import dataio
from dataio.formats import image_size
from core import meta as image_meta
from core.schema import Annotation, Box, ImageRecord


def image_id(path):
    """Id of an image from its content: the same image fetched twice, even from two places, is one record."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:16]


def to_annotation(a, made_by, status):
    """A dataio annotation as one of ours."""
    return Annotation(a.label, Box(a.x, a.y, a.w, a.h), 1.0, made_by, status)


def run(project, meta_settings, imported="auto", **source):
    """Save a record for every new source image, with its meta (core/meta.py, from meta_settings); imported is the
    review status of annotations it already has (auto: check them, accepted: trust them). Images already there only
    get their meta refreshed. Returns (added, refreshed)."""
    made_by = f"import:{source.get('annotations')}"
    added = refreshed = 0
    for img in dataio.read(**source):
        rid = image_id(img.path)
        full_meta = image_meta.of(img.source, **meta_settings)
        if project.has(rid):
            record = project.load(rid)
            if record.meta != full_meta:
                record.meta = full_meta
                project.save(record)
                refreshed += 1
            continue
        anns = [to_annotation(a, made_by, imported) for a in img.annotations]
        w, h = image_size(img.path)
        project.save(ImageRecord(rid, str(img.path.resolve()), w, h, full_meta, anns))
        added += 1
    return added, refreshed
