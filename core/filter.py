"""Filter: move a collection's bad images to Deleted, with why, so a person can see and restore them.

Images are judged in groups, in order: a video's frames by frame number, other images by folder and file name (only
for judging; nothing moves on disk). An image is bad when it is blurry against its group's other images, or a near-copy
of one just kept (a hovering drone, a burst of photos). The config's filters: {blur: 0.5, copies: 6} tunes it; 0 turns
one off. Each run judges again every image not deleted by hand: one dropped before and good now (e.g. its filter turned
off) comes back. An image a person restored is never dropped again.
"""
import getpass
import statistics
from collections import defaultdict
from pathlib import Path

from core import config, review

FILTERS = {"blur": "Blurry", "copies": "Near-copy"}  # config key under filters -> label
BLUR = 0.5  # an image is blurry below this share of its group's median sharpness (relative: sky or ground is not blur)
COPIES = 6  # an image whose fingerprint differs from a recently kept one's in at most this many of 64 bits is a near-copy
RECENT = 5  # how many of the last kept images an image is compared with (a hovering drone repeats over several)
SHARPNESS_WIDTH = 640  # images are scored for sharpness at this width: fast, and the same scale for every image


def filter_images(cfg):
    """Move the collection's blurry and near-copy images to Deleted, restorable; bring back ones now kept."""
    settings = cfg.get("filters") or {}
    n, back = drop_bad_images(config.store(cfg), getpass.getuser(), settings.get("blur", BLUR), settings.get("copies", COPIES))
    print(f"dropped {n} images (under Deleted, restorable), brought back {back}", flush=True)


def drop_bad_images(collection, user, blur, copies):
    """Delete each bad image of the collection with why (boxes and review kept), and restore each image a filter
    dropped that is good now; returns how many of each."""
    groups = defaultdict(list)
    for r in collection.records():
        if r.status != "deleted" or dropped(r):
            groups[group(r)].append(r)
    n = back = 0
    for records in groups.values():
        records.sort(key=order)
        for r, (why, twin) in zip(records, judged([(r.path, name(r)) for r in records], blur, copies)):
            if why and r.status != "deleted" and not restored(r):
                copy_of = {"copy_of": records[twin].id} if twin is not None else {}
                collection.save(review.delete(r, user, why, **copy_of))
                n += 1
            elif not why and r.status == "deleted":
                collection.save(review.restore(r, user, "kept: filters changed"))
                back += 1
    return n, back


def group(record):
    """The images an image is judged with: its video's frames, or the images of its folder."""
    src = record.meta.get("source", {})
    return src.get("path") if "frame" in src else str(Path(src.get("path") or record.path).parent)


def order(record):
    """Where an image stands in its group: frame number, or file name."""
    src = record.meta.get("source", {})
    return (src["frame"], "") if "frame" in src else (0, Path(record.path).name)


def name(record):
    """How the history names an image: "frame 320", or its file name without extension."""
    src = record.meta.get("source", {})
    return f"frame {src['frame']}" if "frame" in src else Path(record.path).stem


def dropped(record):
    """Whether a filter, not a person, deleted this image."""
    return record.status == "deleted" and record.history[-1].get("event", "").startswith("dropped:")


def restored(record):
    """Whether a person brought this image back from Deleted: their choice stands."""
    return any(h.get("event") == "restored" for h in record.history)


def judged(images, blur, copies):
    """Why each (image file, name) of one ordered group is bad, with the index of the kept image it copies (None if
    not a copy); ("", None) when kept. Bad is blurry against the group's median sharpness, or a near-copy of one of the
    last images kept. Blur is judged first, so a run of copies keeps a sharp one."""
    scores = [score(path) for path, _ in images]
    median = statistics.median(s for s, _ in scores) if scores else 0
    kept, out = [], []
    for i, (sharp, print_) in enumerate(scores):
        twin = next((k for k, p in reversed(kept[-RECENT:]) if bin(print_ ^ p).count("1") <= copies), None)
        if blur and sharp < blur * median:
            out.append((f"dropped: blurry (sharpness {sharp:.0f}, median {median:.0f})", None))
        elif copies and twin is not None:
            out.append((f"dropped: near-copy of {images[twin][1]}", twin))
        else:
            out.append(("", None))
            kept.append((i, print_))
    return out


def score(image):
    """An image's sharpness (variance of its Laplacian: strong edges score high, blur low) and its fingerprint (a
    64-bit difference hash: each bit says whether a pixel of a 9x8 thumbnail is brighter than its right neighbour)."""
    import cv2
    gray = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
    h, w = gray.shape
    small = cv2.resize(gray, (SHARPNESS_WIDTH, max(1, round(h * SHARPNESS_WIDTH / w))), interpolation=cv2.INTER_AREA)
    thumb = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (thumb[:, 1:] > thumb[:, :-1]).flatten()
    return cv2.Laplacian(small, cv2.CV_64F).var(), int("".join("1" if b else "0" for b in bits), 2)
