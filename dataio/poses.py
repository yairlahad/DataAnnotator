"""Poses: where the drone was and which way it faced at each frame of a flight video, from the _H.bin file recorded
next to it: one record per frame, each a Python pickle after its 2-byte length.

A pickle can name code to run, so the records are read with every class replaced by an empty stand-in: only their plain
numbers are used.
"""
import io
import math
import pickle

SUFFIX = "_H.bin"  # beside vid_<date>_<time>_C.avi: vid_<date>_<time>_H.bin


class StandIn:
    """Takes the place of any class a record names; keeps what the record says it holds."""

    def __init__(self, *args, **kwargs):
        self.state = None

    def __setstate__(self, state):
        self.state = state


class Records(pickle.Unpickler):
    """Reads a record without importing or calling anything it names."""

    def find_class(self, module, name):
        return type(name, (StandIn,), {})


def beside(video):
    """The path of a video's pose file."""
    return str(video).rsplit("_", 1)[0] + SUFFIX


def read(path):
    """(x, y, z, heading) of the drone at every frame, in metres and degrees; None for a frame without a pose. z is
    the height over where the flight's odometry started, about 0.1 on the platform."""
    data, at, poses = path.read_bytes(), 0, []
    while at + 2 <= len(data):
        size = int.from_bytes(data[at:at + 2], "big")
        record = load(data[at + 2:at + 2 + size])
        if type(record).__name__ == "ImageHeader":
            poses.append(pose(record))
        at += 2 + size
    return poses


def load(data):
    """One record, or None when it cannot be read."""
    try:
        return Records(io.BytesIO(data)).load()
    except Exception:  # a damaged record: its frame has no pose
        return None


def pose(record):
    """A frame's (x, y, z, heading), or None when it has none (missing, or all 0: the odometry had not started)."""
    try:
        position, turn = (part.state for part in record.state["odometry"].state[1].state)
        x, y, z = map(float, position)
        a, b, c, w = map(float, turn)
    except (AttributeError, KeyError, IndexError, TypeError, ValueError):
        return None
    if x == y == z == 0 or not all(map(math.isfinite, (x, y, z, a, b, c, w))):
        return None
    return x, y, z, math.degrees(math.atan2(2 * (w * c + a * b), 1 - 2 * (b * b + c * c)))
