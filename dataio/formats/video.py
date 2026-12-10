"""Videos in a folder, cut into every frame_step-th frame, saved once as PNG under <cache>/frames/."""
import hashlib
from pathlib import Path

from dataio.formats import files_under

SUFFIXES = {".mp4", ".avi", ".mkv", ".mov"}
USES_CACHE = True  # its frames are written under the cache
DONE = ".done"  # written once every frame of a video is saved, so the next run skips decoding it


def read(root, cache="cache", frame_step=10, include="*"):
    """Every frame_step-th frame of every video whose name matches include, unlabelled, with its frame number and
    what the video is (frames per second, frame count, the step kept)."""
    for video in files_under(root, SUFFIXES, include):
        about = {**video_info(video), "frame_step": frame_step}
        for frame, image in frames(video, frames_dir(video, cache), frame_step):
            yield image, [], video, {"frame": frame, **about}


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


def frames(video, out, step):
    """(frame number, PNG) of every step-th frame, cutting the video only the first time."""
    done = out / f"{DONE}_{step}"
    if not done.exists():
        cut(video, out, step)
        done.touch()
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
