"""Filter: move a collection's bad video frames to Deleted, with why, so a person can see and restore them.

A frame is bad when it is blurry against its video's other frames, or a near-copy of one just kept (a hovering drone).
Its config's frames: {blur: 0.5, copies: 6} tunes it; 0 turns one off. Each run judges again every frame not deleted by
hand: a frame dropped before and good now (e.g. its filter turned off) comes back. A frame a person restored is never
dropped again.
"""
import getpass
import statistics
from collections import defaultdict

from core import config, review

BLUR = 0.5  # a frame is blurry below this share of its video's median sharpness (relative: sky or ground is not blur)
FILTERS = {"blur": "Blurry", "copies": "Near-copy"}  # config key under frames -> label
COPIES = 6  # a frame whose fingerprint differs from a recently kept one's in at most this many of 64 bits is a near-copy
RECENT = 5  # how many of the last kept frames a frame is compared with (a hovering drone repeats over several)
SHARPNESS_WIDTH = 640  # frames are scored for sharpness at this width: fast, and the same scale for every video


def filter_frames(cfg):
    """Move the collection's blurry and near-copy video frames to Deleted, restorable; bring back ones now kept."""
    frames = cfg["source"].get("frames") or {}
    n, back = drop_bad_frames(config.store(cfg), getpass.getuser(), frames.get("blur", BLUR), frames.get("copies", COPIES))
    print(f"dropped {n} frames (under Deleted, restorable), brought back {back}", flush=True)


def drop_bad_frames(collection, user, blur, copies):
    """Delete each bad frame of the collection's videos with why (boxes and review kept), and restore each frame a
    filter dropped that is good now; returns how many of each."""
    videos = defaultdict(dict)
    for r in collection.records():
        if (r.status != "deleted" or dropped(r)) and "frame" in r.meta.get("source", {}):
            videos[r.meta["source"].get("path")][r.meta["source"]["frame"]] = r
    n = back = 0
    for frames in videos.values():
        for f, (why, twin) in judged(sorted((f, r.path) for f, r in frames.items()), blur, copies).items():
            r = frames[f]
            if why and r.status != "deleted" and not restored(r):
                copy_of = {"copy_of": frames[twin].id} if twin is not None else {}
                collection.save(review.delete(r, user, why, **copy_of))
                n += 1
            elif not why and r.status == "deleted":
                collection.save(review.restore(r, user, "kept: filters changed"))
                back += 1
    return n, back


def dropped(record):
    """Whether a filter, not a person, deleted this image."""
    return record.status == "deleted" and record.history[-1].get("event", "").startswith("dropped:")


def restored(record):
    """Whether a person brought this image back from Deleted: their choice stands."""
    return any(h.get("event") == "restored" for h in record.history)


def judged(frames, blur, copies):
    """Why each (frame number, image) of one video is bad, by frame number, with the kept frame it copies (None if not
    a copy); ("", None) when kept. Bad is blurry against the video's median sharpness, or a near-copy of one of the last frames kept. Blur is judged first, so a run of copies keeps a sharp one."""
    scores = {n: score(image) for n, image in frames}
    median = statistics.median(s for s, _ in scores.values()) if scores else 0
    kept, why = [], {}
    for n, _ in frames:
        sharp, print_ = scores[n]
        twin = next((k for k, p in reversed(kept[-RECENT:]) if bin(print_ ^ p).count("1") <= copies), None)
        if blur and sharp < blur * median:
            why[n] = f"dropped: blurry (sharpness {sharp:.0f}, video median {median:.0f})", None
        elif copies and twin is not None:
            why[n] = f"dropped: near-copy of frame {twin}", twin
        else:
            why[n] = "", None
            kept.append((n, print_))
    return why


def score(image):
    """A frame's sharpness (variance of its Laplacian: strong edges score high, blur low) and its fingerprint (a
    64-bit difference hash: each bit says whether a pixel of a 9x8 thumbnail is brighter than its right neighbour)."""
    import cv2
    gray = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
    h, w = gray.shape
    small = cv2.resize(gray, (SHARPNESS_WIDTH, max(1, round(h * SHARPNESS_WIDTH / w))), interpolation=cv2.INTER_AREA)
    thumb = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (thumb[:, 1:] > thumb[:, :-1]).flatten()
    return cv2.Laplacian(small, cv2.CV_64F).var(), int("".join("1" if b else "0" for b in bits), 2)
