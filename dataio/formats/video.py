"""Videos in a folder, cut into frames saved once as PNG under <cache>/frames/.

Which frames are kept is the frame picking:
    frame_step=10              every 10th frame
    frames={per_second: 1}     a fixed rate: about 1 frame per second of video, whatever the video's fps
(more ways, e.g. a few frames per scene, can join as other keys of frames).
"""
import hashlib
from pathlib import Path

from dataio.formats import files_under

SUFFIXES = {".mp4", ".avi", ".mkv", ".mov"}
USES_CACHE = True  # its frames are written under the cache


def read(root, cache="cache", frame_step=10, include="*", frames=None):
    """The picked frames of every video whose name matches include, unlabelled, with their frame number and what
    the video is (frames per second, frame count, the step kept)."""
    for video in files_under(root, SUFFIXES, include):
        info = video_info(video)
        frames = frames or {}
        step = step_of(info["fps"], frame_step, frames)
        cut = cut_frames(video, frames_dir(video, cache), step, info["frames"])
        for frame, image in cut:
            yield image, [], video, {"frame": frame, **info, "frame_step": step}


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
