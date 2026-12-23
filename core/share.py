"""The company's training data share: where it is (DATA_ROOT), whether it can be reached, how a person names a place
on it."""
import os
import re
from pathlib import Path

# The company's training data root (layout in its README.md). It differs per computer and may move to another
# machine, so .env can set it (DATA_ROOT); this is where it is today.
DATA_ROOT = os.environ.get("DATA_ROOT") or \
    "/run/user/1000/gvfs/smb-share:server=10.10.20.160,share=rnd/Development/AI/data/training_data_updated"
GVFS_SHARE = re.compile(r"smb-share:server=([^,/]+),share=([^,/]+)")  # how the file manager names a mounted share


def place(path):
    """Where a path lives, as a person would name it: smb://server/share for a network share, else the path."""
    m = GVFS_SHARE.search(str(path))
    return f"smb://{m[1]}/{m[2]}" if m else str(path)


def machine(path):
    """The short name people call a network share's machine, e.g. 160 for 10.10.20.160; "" when not on a share."""
    m = GVFS_SHARE.search(str(path))
    return (m[1].rsplit(".", 1)[-1] if re.fullmatch(r"[\d.]+", m[1]) else m[1]) if m else ""


def where(out):
    """An export folder as a person reads it, e.g. "160: OD/oranges/pool/x" (its levels under the data root); else
    the path."""
    if str(out).startswith(DATA_ROOT):
        rel = "/".join(Path(out).relative_to(DATA_ROOT).parts)
        return f"{machine(DATA_ROOT)}: {rel}" if machine(DATA_ROOT) else rel
    return place(out)


def exists(path, kind="any"):
    """Whether path is there ("dir": as a folder); False when it cannot be checked, e.g. a network share mounted
    but out of reach (off the VPN), which raises an I/O error instead of saying no."""
    try:
        return Path(path).is_dir() if kind == "dir" else Path(path).exists()
    except OSError:
        return False


def unreachable(out):
    """Why the data root cannot take an export to out, or "": not connected, or no such task/fruit folder (making
    one would scatter its layout). Exports elsewhere are not checked."""
    if not str(out).startswith(DATA_ROOT):
        return ""
    if not exists(DATA_ROOT, "dir"):
        hint = (" Connect it in the file manager (Other Locations), then export again." if GVFS_SHARE.search(DATA_ROOT)
                else " Check that its drive is connected, or set DATA_ROOT in .env.")
        return f"The export location {place(DATA_ROOT)} is not reachable from this computer.{hint}"
    fruit = Path(out).parents[1]
    return "" if exists(fruit, "dir") else f"The export location has no folder {fruit.relative_to(DATA_ROOT)} for this task and fruit."

