"""Fetch: add the source's new images, with any labels they already have, to the store."""
import hashlib

from core.schema import ImageRecord
from core.sources import image_size


def image_id(path):
    """Id of an image from its content: the same image fetched twice, even from two places, is one record."""
    return hashlib.sha1(path.read_bytes()).hexdigest()[:16]


def run(source, store, meta):
    """Store a record for every source image not in the store yet; returns how many were added."""
    added = 0
    for path, annotations in source.items():
        rid = image_id(path)
        if store.has(rid):
            continue
        w, h = image_size(path)
        store.save(ImageRecord(rid, str(path.resolve()), w, h, dict(meta), annotations))
        added += 1
    return added
