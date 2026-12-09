"""Annotate: run the annotator on the images not reviewed yet and add its boxes for review.

A model box that mostly covers a box already there (a human's, or this model's from an earlier run) is
dropped, so running again, or on labelled images, only adds what is missing.
"""
from PIL import Image

SAME_BOX_IOU = 0.5  # above this overlap, two boxes are the same object


def iou(a, b):
    """Intersection over union of two boxes."""
    w = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
    h = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
    inter = max(w, 0) * max(h, 0)
    union = a.w * a.h + b.w * b.h - inter
    return inter / union if union else 0.0


def new_only(found, existing):
    """The found annotations that are not already there."""
    return [f for f in found if all(iou(f.shape, e.shape) <= SAME_BOX_IOU for e in existing)]


def annotate_one(annotator, record, classes):
    """Add the annotator's new boxes to one record; returns how many it added."""
    with Image.open(record.path) as im:
        found = new_only(annotator.predict(im.convert("RGB"), classes), record.annotations)
    record.annotations += found
    return len(found)


def run(annotator, store, classes, every=50):
    """Annotate every image still "todo"; prints progress every `every` images. Returns (images, boxes added)."""
    todo = [r for r in store.records() if r.status == "todo"]
    added = 0
    for n, r in enumerate(todo, 1):
        added += annotate_one(annotator, r, classes)
        store.save(r)
        if n % every == 0 or n == len(todo):
            print(f"{n}/{len(todo)} images, {added} boxes added", flush=True)
    return len(todo), added
