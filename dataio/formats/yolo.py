"""YOLO dataset: images/<name>.<ext> and labels/<name>.txt, "<class> <cx> <cy> <w> <h>" normalized to 0..1.

Class names come from the names setting (a list, by id), else data.yaml, else the class id itself.
"""
import yaml

from dataio.formats import IMAGE_EXTS, image_size, images_under
from dataio.items import Annotation

SUFFIXES = IMAGE_EXTS | {".txt", ".yaml"}


def read(root, names=None):
    """Every image under images/ with the annotations of its label file."""
    names = dict(enumerate(names)) if names else class_names(root)
    for image in images_under(root / "images"):
        label_file = root / "labels" / f"{image.stem}.txt"
        boxes = parse(label_file, names, *image_size(image)) if label_file.exists() else []
        yield image, boxes, image, {}


def class_names(root):
    """Class names by id from data.yaml, if there is one."""
    found = next(iter(sorted(root.glob("*.yaml"))), None)
    names = yaml.safe_load(found.read_text()).get("names", {}) if found else {}
    return dict(enumerate(names)) if isinstance(names, list) else names


def parse(label_file, names, width, height):
    """The label file's boxes in pixels."""
    boxes = []
    for line in label_file.read_text().splitlines():
        if line.strip():
            cls, cx, cy, w, h = line.split()[:5]
            w, h = float(w) * width, float(h) * height
            boxes.append(Annotation(names.get(int(cls), cls), float(cx) * width - w / 2, float(cy) * height - h / 2, w, h))
    return boxes
