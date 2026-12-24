"""YOLO dataset: one <name>.txt of boxes per image <name>.<ext>, "<class> <cx> <cy> <w> <h>" normalized to 0..1.
Where the label files are is a tool's habit, so both are read: images/ and labels/ folders (Ultralytics), or each
label file beside its image (Darknet, and the training data share's recording folders).

Class names come from the names setting (a list, by id), else data.yaml, else classes.json ({"0": "orange"}, in the
folder or up to two above it, as the share keeps it per fruit), else the class id itself.
"""
import json

import yaml

from dataio.formats import IMAGE_EXTS, image_size, images_under
from dataio.items import Annotation

SUFFIXES = IMAGE_EXTS | {".txt", ".yaml", ".json"}
CLASSES = "classes.json"  # class names by id, e.g. the share's per fruit folder
UP = 2  # folders above the dataset searched for classes.json (the share: <fruit>/<part>/<collection>)


def read(root, names=None):
    """Every image (under images/ when there is one) with the annotations of its label file."""
    names = dict(enumerate(names)) if names else class_names(root)
    folder = root / "images"
    for image in images_under(folder if folder.is_dir() else root):
        label_file = labels_of(root, image)
        boxes = parse(label_file, names, *image_size(image)) if label_file else []
        yield image, boxes, image, {}


def found(root):
    """True when the folder holds YOLO label files (under labels/, or beside the images)."""
    return (root / "labels").is_dir() or next(root.rglob("*.txt"), None) is not None


def labels_of(root, image):
    """An image's label file: under labels/, else beside it; None when it has none."""
    for candidate in (root / "labels" / f"{image.stem}.txt", image.with_suffix(".txt")):
        if candidate.is_file():
            return candidate
    return None


def class_names(root):
    """Class names by id from data.yaml, else from the nearest classes.json; {} when neither is there."""
    found = next(iter(sorted(root.glob("*.yaml"))), None)
    if found:
        names = yaml.safe_load(found.read_text()).get("names", {})
        return dict(enumerate(names)) if isinstance(names, list) else names
    for folder in [root, *root.parents][:UP + 1]:
        if (folder / CLASSES).is_file():
            return {int(k): v for k, v in json.loads((folder / CLASSES).read_text()).items()}
    return {}


def parse(label_file, names, width, height):
    """The label file's boxes in pixels."""
    boxes = []
    for line in label_file.read_text().splitlines():
        if line.strip():
            cls, cx, cy, w, h = line.split()[:5]
            w, h = float(w) * width, float(h) * height
            boxes.append(Annotation(names.get(int(cls), cls), float(cx) * width - w / 2, float(cy) * height - h / 2, w, h))
    return boxes
