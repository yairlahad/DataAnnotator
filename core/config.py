"""Collection configs: one YAML file per collection in configs/, read by every step and written by the GUI's New collection.

A new collection copies configs/default.yaml (the model, its prompts, the export) and fills in only what the New collection
form asks: its name, where the images are, what they are, the task and the fruit. Pool or test is picked at its first
export and kept here from then on (core/export.py).
"""
import re
from pathlib import Path

import yaml

from core import annotators, plugins, share
from dataio.formats import AUTO

FOLDER = Path(__file__).resolve().parent.parent / "configs"  # every collection's config; the GUI writes new ones here
TEMPLATE = "default"  # the config every new collection starts from; not a collection itself
FRUITS = {"oranges": "orange", "apples": "apple"}  # fruit -> the class its boxes get and the prompt the model looks for
FLIGHT_VIDEO = {"include": "*_C.avi"}  # company flights: only the colour video (_D is depth)
ANNOTATED = "annotated"  # New collection's media for images that come with boxes (e.g. a collection of the training
# data share, to rework): their format (COCO, CVAT, YOLO) is found from the files; their boxes come in to be checked
TASKS = {"OD": True, "Segmentation": False}  # the share's task folders New collection offers -> can be picked yet
# (Segmentation waits for a mask annotator)
PER_SECOND = (3, 1, 0.5)  # the frame rates New collection offers, frames kept per second of video
DEFAULT_PER_SECOND = 0.5  # the one chosen unless the person picks another
OPT_IN = {"takeoff": 1}  # filters on only where the config says so (made after some collections): the value for on
SHARPEST_OF = 5  # a new video collection keeps the sharpest of this many frames at each pick (dataio/formats/video.py)
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")  # a collection name that is safe as a file name
PARTS = ("pool", "test")  # the sides of the training data an export goes to: trained on, or only for scoring models
PART = "{part}"  # a new collection's export folder holds this until its first export picks the side (set_part)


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


def sources(source):
    """The places a config's source section names, in order: its path, one or a list of them."""
    paths = source.get("path") or []
    return paths if isinstance(paths, list) else [paths]


def path_of(places):
    """The path setting for these places, one or a list, blank and repeated ones left out; ValueError when none is left."""
    places = list(dict.fromkeys(p.strip() for p in places if p.strip()))
    if not places:
        raise ValueError("give at least one link or folder")
    return places if len(places) > 1 else places[0]


def names(folder):
    """The collections with a config in folder, by name; the template is left out."""
    return sorted(p.stem for p in Path(folder).glob("*.yaml") if p.stem != TEMPLATE)


def check_name(folder, name):
    """ValueError when a collection cannot be named so: bad characters, or a name already taken."""
    if not NAME.match(name):
        raise ValueError("a collection name has letters, digits, _ . - only")
    if (Path(folder) / f"{name}.yaml").exists():
        raise ValueError(f"a collection named {name} already exists")


def write(path, cfg):
    """Write a config file."""
    Path(path).write_text(yaml.safe_dump(cfg, sort_keys=False))


def new(folder, name, places, media, task, fruit, per_second=None, filters=None, description="",
        annotator=None):
    """Write the config of a new collection from the template and return its path; places are the links or folders
    its images come from, per_second is the frame rate kept from a video, filters the image filters on or off ({"blur": False}), description a line on what its images are,
    annotator the one that draws its boxes (the template's unless given).
    Pool or test is left to its first export. ValueError for a bad name, a name already taken, no place, or an unknown task or
    fruit."""
    path = Path(folder) / f"{name}.yaml"
    check_name(folder, name)
    source_path = path_of(places)
    if not TASKS.get(task):
        raise ValueError(f"task must be one of {', '.join(t for t, ok in TASKS.items() if ok)}")
    if fruit not in FRUITS:
        raise ValueError(f"fruit must be one of {', '.join(FRUITS)}")
    cfg = load(Path(folder) / f"{TEMPLATE}.yaml")
    cfg.pop("_file")
    label = FRUITS[fruit]
    cfg.update(name=name, classes=[label])
    cfg["collection"]["path"] = f"collections/{name}"
    cfg["source"] = {"path": source_path,
                     "media": "images" if media == ANNOTATED else media,
                     "cache": cfg["source"].get("cache", "./cache"),
                     **({"annotations": AUTO} if media == ANNOTATED else {}),
                     **(FLIGHT_VIDEO if media == "video" else {}), "meta": {"fruit": fruit},
                     **({"description": description} if description else {})}
    if media == "video":
        cfg["source"]["frames"] = {"per_second": float(per_second or DEFAULT_PER_SECOND), "sharpest_of": SHARPEST_OF}
    switch_filters(cfg, filters)
    cfg["annotator"]["prompts"] = {label: {"prompt": label}}
    if annotator:
        cfg["annotator"] = annotators.switched(cfg["annotator"], cfg["classes"], annotator)
    # The fruit folder's README: frame + YOLO .txt + metadata.json per video folder (core/meta.py names it)
    cfg["export"].update(out=f"{share.DATA_ROOT}/{task}/{fruit}/{PART}/{name}", formats=["yolo"], layout="{video}")
    cfg["export"].pop("part", None)
    path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path


def described(source, description):
    """A config's source section with this description of its images; none when it is blank."""
    rest = {k: v for k, v in source.items() if k != "description"}
    return {**rest, "description": description} if description else rest


def export_folder(out, part):
    """An export folder on the side part (pool or test): out with its side filled in when it is not fixed yet."""
    return str(out).replace(PART, part)


def set_part(path, part):
    """Fix the collection's side at its first export: its export folder and part in its config, kept from then on (a
    recording never moves between pool and test)."""
    cfg = yaml.safe_load(Path(path).read_text())
    cfg["export"].update(out=export_folder(cfg["export"]["out"], part), part=part)
    Path(path).write_text(yaml.safe_dump(cfg, sort_keys=False))


def clear_part(path):
    """Undo set_part: the collection's next export picks its side again."""
    cfg = yaml.safe_load(Path(path).read_text())
    out, part = Path(cfg["export"]["out"]), cfg["export"].pop("part", None)
    if part and out.parent.name == part:
        cfg["export"]["out"] = str(out.parent.with_name(PART) / out.name)
    Path(path).write_text(yaml.safe_dump(cfg, sort_keys=False))


def set_prepare(folder, name, per_second=None, filters=None):
    """Change how a collection's images are prepared: a video's frame rate per second (replacing an older
    every-Nth-frame setting; ValueError for a collection of images), and its image filters on or off. Returns the
    config's path and what changed ("rate", "filters", "takeoff"), empty when nothing did."""
    path = Path(folder) / f"{name}.yaml"
    text = path.read_text()
    cfg, old = yaml.safe_load(text), yaml.safe_load(text)
    if per_second is not None:
        if cfg["source"].get("media") != "video":
            raise ValueError("only a video collection has a frame rate")
        cfg["source"].pop("frame_step", None)
        cfg["source"]["frames"] = {**(cfg["source"].get("frames") or {}), "per_second": float(per_second)}
    switch_filters(cfg, filters)
    changed = [part for part, now, was in (("rate", cfg["source"], old["source"]), ("filters", cfg.get("filters"), old.get("filters")),
                                           ("takeoff", filter_on(cfg, "takeoff"), filter_on(old, "takeoff"))) if now != was]
    if changed:
        path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path, changed


def set_section(folder, name, key, change):
    """Replace section key of a collection's config with change(cfg) (cfg: the file as written). Returns the config's
    path and whether anything changed."""
    path = Path(folder) / f"{name}.yaml"
    cfg = yaml.safe_load(path.read_text())
    new = change(cfg)
    changed = new != cfg.get(key)
    if changed:
        cfg[key] = new
        path.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return path, changed


def filter_on(cfg, key):
    """Whether an image filter is on: unless set to 0, or for one of OPT_IN only when set."""
    return bool((cfg.get("filters") or {}).get(key, key not in OPT_IN))


def switch_filters(cfg, filters):
    """Turn the config's image filters on or off ({"blur": False}): off writes 0, on removes the 0 so the default
    applies (a tuned value stays), or writes OPT_IN's value; no filters section is left when nothing is set."""
    settings = dict(cfg.get("filters") or {})
    for key, on in (filters or {}).items():
        if on == filter_on(cfg, key):
            continue
        if on and key in OPT_IN:
            settings[key] = OPT_IN[key]
        elif not on:
            settings[key] = 0
        elif settings.get(key) == 0:
            del settings[key]
    if settings:
        cfg["filters"] = settings
    else:
        cfg.pop("filters", None)


def remove(folder, name):
    """Delete a collection's config (its work is removed by its store, see core/collections)."""
    (Path(folder) / f"{name}.yaml").unlink()
