"""Videos in a folder, cut into frames saved once as PNG under <cache>/frames/.

Which frames are kept is the frame picking:
    frame_step=10              every 10th frame
    frames={per_second: 1}     a fixed rate: about 1 frame per second of video, whatever the video's fps
    frames={..., sharpest_of: 5}   with either: each pick is the sharpest of 5 frames, SPREAD_S apart from the pick on
(more ways, e.g. a few frames per scene, can join as other keys of frames).
"""
import hashlib
from pathlib import Path

from dataio.formats import files_under
from dataio.sharpness import sharpness

SUFFIXES = {".mp4", ".avi", ".mkv", ".mov"}
USES_CACHE = True  # its frames are written under the cache
SPREAD_S = 0.2  # seconds between the frames a sharpest pick is chosen from: closer ones share the same motion blur


def read(root, cache="cache", frame_step=10, include="*", frames=None):
    """The picked frames of every video whose name matches include, unlabelled, with their frame number and what
    the video is (frames per second, frame count, the step kept)."""
    for video in files_under(root, SUFFIXES, include):
        info = video_info(video)
        frames = frames or {}
        step = step_of(info["fps"], frame_step, frames)
        tries = frames.get("sharpest_of", 1)
        if tries > 1:
            cut = cut_sharpest(video, frames_dir(video, cache), step, info, tries)
        else:
            cut = cut_frames(video, frames_dir(video, cache), step, info["frames"])
        for frame, image in cut:
            yield image, [], video, {"frame": frame, **info, "frame_step": step, **({"sharpest_of": tries} if tries > 1 else {})}


def step_of(fps, frame_step, frames):
    """How many frames apart the kept ones are: from a rate per second when frames gives one, else frame_step."""
    if frames.get("per_second"):
        return max(1, round(fps / frames["per_second"]))
    return frame_step


def video_info(video):
    """The video's frames per second and frame count, read from its header without decoding it."""
    import cv2
    cap = cv2.VideoCapture(str(video))
    info = {"fps": round(cap.get(cv2.CAP_PROP_FPS), 3), "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT))}
    cap.release()
    return info


def frames_dir(video, cache):
    """A cache folder of its own for a video's frames."""
    key = hashlib.sha1(str(video.resolve()).encode()).hexdigest()[:12]
    return Path(cache) / "frames" / f"{video.stem}_{key}"


def cut_frames(video, out, step, total):
    """(frame number, PNG) of every step-th frame of a video of total frames, cutting it only when some are not on
    disk yet (frames removed when a collection's frame rate dropped are cut again if needed)."""
    wanted = range(0, total, step)
    if not out.exists() or any(not (out / f"{n:06d}.png").exists() for n in wanted[:-1]):
        cut(video, out, step)
    numbered = ((int(p.stem), p) for p in sorted(out.glob("*.png")) if p.stem.isdigit())
    return [(n, p) for n, p in numbered if n % step == 0]


def cut(video, out, step):
    """Save every step-th frame of the video as out/<frame number>.png."""
    import cv2
    out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    n = 0
    while cap.grab():
        if n % step == 0:
            ok, img = cap.retrieve()
            if ok:
                cv2.imwrite(str(out / f"{n:06d}.png"), img)
        n += 1
    cap.release()


def cut_sharpest(video, frames, step, info, tries):
    """(frame number, PNG) of the sharpest of tries frames at every step-th frame, in a folder of their own beside
    frames (the exact step-th ones); cut only when some are not on disk yet."""
    out = frames.with_name(f"{frames.name}_sharpest{tries}_every{step}")
    gap = max(1, min(round(info["fps"] * SPREAD_S), step // tries))  # never reaching the next pick
    picks = range(0, info["frames"], step)
    have = {int(p.stem) // step for p in out.glob("*.png") if p.stem.isdigit()}
    if any(n // step not in have for n in picks[:-1]) or not have:
        save_sharpest(video, out, step, gap, tries)
    return [(int(p.stem), p) for p in sorted(out.glob("*.png")) if p.stem.isdigit()]


def save_sharpest(video, out, step, gap, tries):
    """Save the sharpest frame of each pick as out/<its frame number>.png: of the tries frames, gap apart, from every
    step-th frame on. Picks already there are not saved twice (the same frame wins again)."""
    import cv2
    out.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    best, n = None, 0  # best: (sharpness, frame number, image) of the current pick
    while cap.grab():
        after = n % step
        if after == 0 and best:
            cv2.imwrite(str(out / f"{best[1]:06d}.png"), best[2])
            best = None
        if after % gap == 0 and after < tries * gap:
            ok, img = cap.retrieve()
            score = sharpness(img) if ok else -1
            if ok and (best is None or score > best[0]):
                best = (score, n, img)
        n += 1
    if best:
        cv2.imwrite(str(out / f"{best[1]:06d}.png"), best[2])
    cap.release()
