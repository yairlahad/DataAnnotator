"""Annotate: run the annotator on the images not reviewed yet and add its boxes for review.

Each image remembers the annotator settings that drew on it, so a run only reaches images new to these settings
(new frames, or every todo image once the annotator's settings change). A model box that mostly covers a box already there (a human's, or this model's from an earlier run) is
dropped, so running again, or on labelled images, only adds what is missing.
"""
import hashlib
import json

from PIL import Image

from core import config, plugins

SAME_BOX_IOU = 0.5  # above this overlap, two boxes are the same object


def annotate(cfg):
    """The model's boxes on every image still to review that these annotator settings have not drawn on yet."""
    settings = annotator_settings(cfg)
    images, boxes = draw_boxes(plugins.create("annotators", settings), config.store(cfg), signature(settings))
    print(f"annotated {images} images, {boxes} boxes added", flush=True)


def annotator_settings(cfg):
    """The annotator's settings for its create(); ValueError when it would draw a class the collection does not have
    (its boxes would never be exported). Confidence is left out: review uses it, not the model."""
    if unknown := set(cfg["annotator"].get("prompts", {})) - set(cfg["classes"]):
        raise ValueError(f"annotator prompts {sorted(unknown)} are not in classes {cfg['classes']}")
    return {k: v for k, v in cfg["annotator"].items() if k != "confidence"}


def signature(settings):
    """A short name for the annotator settings, e.g. "grounding-dino:3fa2c1d0": it changes when any setting does."""
    digest = hashlib.sha1(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:8]
    return f"{settings.get('name', 'annotator')}:{digest}"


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


def annotate_one(annotator, record):
    """Add the annotator's new boxes to one record; returns how many it added."""
    with Image.open(record.path) as im:
        found = new_only(annotator.predict(im.convert("RGB")), record.annotations)
    record.annotations += found
    return len(found)


def draw_boxes(annotator, collection, signed, every=50):
    """Annotate every image still "todo" that the annotator settings signed have not drawn on; prints progress every
    `every` images. Returns (images, boxes added)."""
    todo = [r for r in collection.records() if r.status == "todo" and r.annotated_by != signed]
    added = 0
    for n, r in enumerate(todo, 1):
        added += annotate_one(annotator, r)
        r.annotated_by = signed
        collection.save(r)
        if n % every == 0 or n == len(todo):
            print(f"{n}/{len(todo)} images, {added} boxes added", flush=True)
    return len(todo), added
