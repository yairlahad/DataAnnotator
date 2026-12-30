"""Annotate: run the annotator on the images not reviewed yet and add its boxes for review.

Each image remembers the annotator settings that drew on it, so a run only reaches images new to these settings
(new frames, or every todo image once the annotator's settings change, e.g. its prompt). The threshold is not one of
them: every box from annotators.LOWEST up is drawn and kept, and review hides those below it. A run replaces
the model boxes nobody has checked yet; a box a person approved, edited, rejected or drew stays, and a model box that
mostly covers one of those is dropped, so a rejected box does not come back.
"""
import hashlib
import json

from PIL import Image

from core import annotators, config, plugins
from core.review import unchecked_model_box

SAME_BOX_IOU = 0.5  # above this overlap, two boxes are the same object


def annotate(cfg):
    """The model's boxes on every image still to review that these annotator settings have not drawn on yet."""
    settings, store = annotator_settings(cfg), config.store(cfg)
    images, boxes = draw_boxes(plugins.create("annotators", settings), store, signature(settings)) if pending(cfg, store) else (0, 0)
    print(f"annotated {images} images, {boxes} boxes added", flush=True)


def pending(cfg, store):
    """The images still to review that the collection's annotator settings have not drawn on yet."""
    return undrawn(store, signature(annotator_settings(cfg)))


def undrawn(store, signed):
    """The images still "todo" that the annotator settings signed have not drawn on."""
    return [r for r in store.records() if r.status == "todo" and r.annotated_by != signed]


def annotator_settings(cfg):
    """The annotator's settings for its create(); ValueError when it would draw a class the collection does not have
    (its boxes would never be exported). Confidence is left out and the threshold is the lowest: the
    collection's own are for review, not the model."""
    if unknown := set(cfg["annotator"].get("prompts", {})) - set(cfg["classes"]):
        raise ValueError(f"annotator prompts {sorted(unknown)} are not in classes {cfg['classes']}")
    return {**{k: v for k, v in cfg["annotator"].items() if k != "confidence"}, "threshold": annotators.LOWEST}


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
    """Replace one record's unchecked model boxes with the annotator's, keeping every box a person approved, edited,
    rejected or drew (and imported ones); returns how many it added."""
    kept = [a for a in record.annotations if not unchecked_model_box(a)]
    with Image.open(record.path) as im:
        found = new_only(annotator.predict(im.convert("RGB")), kept)
    record.annotations = kept + found
    return len(found)


def draw_boxes(annotator, collection, signed, every=1):
    """Annotate every image still "todo" that the annotator settings signed have not drawn on; prints progress every
    `every` images. Returns (images, boxes added)."""
    todo = undrawn(collection, signed)
    added = 0
    for n, r in enumerate(todo, 1):
        added += annotate_one(annotator, r)
        r.annotated_by, r.threshold = signed, None  # its own threshold was picked for the boxes just replaced
        collection.save(r)
        if n % every == 0 or n == len(todo):
            print(f"{n}/{len(todo)} images, {added} boxes added", flush=True)
    return len(todo), added
