"""Collection configs: one YAML file per collection in configs/, read by every step and written by the GUI's New collection.

A new collection copies configs/example.yaml (the model, its prompts, the export) and fills in only what the New collection
form asks: its name, where the images are, what they are, the task, the fruit, and pool or test (where it is exported:
core/export.py).
"""
import re
from pathlib import Path

import yaml

from core import plugins, share

FOLDER = Path(__file__).resolve().parent.parent / "configs"  # every collection's config; the GUI writes new ones here
TEMPLATE = "example"  # the config every new collection starts from; not a collection itself
FRUITS = {"oranges": "orange", "apples": "apple"}  # fruit -> the class its boxes get and the prompt the model looks for
FLIGHT_VIDEO = {"include": "*_C.avi"}  # company flights: only the colour video (_D is depth)
TASKS = {"OD": True, "Segmentation": False}  # the share's task folders New collection offers -> can be picked yet
# (Segmentation waits for a mask annotator)
PER_SECOND = (3, 1, 0.5)  # the frame rates New collection offers, frames kept per second of video
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")  # a collection name that is safe as a file name


def load(path):
    """The config file as a dict; the collection is named after the file unless the config gives a name."""
    with open(path) as f:
        cfg = yaml.safe_load(f)
    cfg.setdefault("name", Path(path).stem)
    cfg["_file"] = str(path)  # where it was read from, so the collections next to it can be found
    return cfg


def store(cfg):
    """The collection's store, where its review work is kept (the collections plugin its config names)."""
    return plugins.create("collections", cfg["collection"])


def names(folder):
    """The collections with a config in folder, by name; the template is left out."""
    return sorted(p.stem for p in Path(folder).glob("*.yaml") if p.stem != TEMPLATE)


def new(folder, name, source, media, task, fruit, part, per_second=None, frames=None):
    """Write the config of a new collection from the template and return its path; per_second is the frame rate kept
    from a video, frames its other frame settings (e.g. a filter off: {"blur": 0}). ValueError for a bad name, a name already taken, or an unknown task or fruit."""
    path = Path(folder) / f"{name}.yaml"
    if not NAME.match(name):
        raise ValueError("a collection name has letters, digits, _ . - only")
    if path.exists():
        raise ValueError(f"a collection named {name} already exists")
    if not TASKS.get(task):
        raise ValueError(f"task must be one of {', '.join(t for t, ok in TASKS.items() if ok)}")
    if fruit not in FRUITS:
        raise ValueError(f"fruit must be one of {', '.join(FRUITS)}")
    cfg = load(Path(folder) / f"{TEMPLATE}.yaml")
    cfg.pop("_file")
    label = FRUITS[fruit]
    threshold = next(iter(cfg["annotator"]["prompts"].values())).get("threshold")
    cfg.update(name=name, classes=[label])
    cfg["collection"]["path"] = f"collections/{name}"
    cfg["source"] = {"path": source, "media": media, "cache": cfg["source"].get("cache", "./cache"),
                     **(FLIGHT_VIDEO if media == "video" else {}), "meta": {"fruit": fruit}}
    if media == "video":
        cfg["source"]["frames"] = {"per_second": float(per_second or PER_SECOND[0]), **(frames or {})}
    cfg["annotator"]["prompts"] = {label: {"prompt": label, "threshold": threshold}}
    # The data root's README: frame + YOLO .txt + video.json per video folder (core/meta.py names it)
    cfg["export"].update(out=f"{share.DATA_ROOT}/{task}/{fruit}/{part}/{name}", part=part, formats=["yolo"],
                         layout="{video}")
    path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path


def set_frames(folder, name, per_second, filters=None):
    """Pick a video collection's frames at a new rate per second (replacing an older every-Nth-frame setting), and
    turn its frame filters on or off ({"blur": False}: off is 0, on drops the 0 for the default, a tuned value stays);
    fetch then adds the new frames and removes the ones no longer picked. None when nothing changes; ValueError for a
    collection of images."""
    path = Path(folder) / f"{name}.yaml"
    text = path.read_text()
    cfg = yaml.safe_load(text)
    if cfg["source"].get("media") != "video":
        raise ValueError("only a video collection has a frame rate")
    cfg["source"].pop("frame_step", None)
    frames = cfg["source"]["frames"] = {**(cfg["source"].get("frames") or {}), "per_second": float(per_second)}
    for key, on in (filters or {}).items():
        if not on:
            frames[key] = 0
        elif frames.get(key) == 0:
            del frames[key]
    if yaml.safe_load(text) == cfg:
        return None
    path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path


def remove(folder, name):
    """Delete a collection's config (its work is removed by its store, see core/collections)."""
    (Path(folder) / f"{name}.yaml").unlink()
