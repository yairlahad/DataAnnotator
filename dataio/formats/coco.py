"""COCO detection dataset: one JSON (default annotations.json) with images, annotations and categories."""
import json
from collections import defaultdict

from dataio.formats import IMAGE_EXTS, find_image
from dataio.items import Annotation

SUFFIXES = IMAGE_EXTS | {".json"}
FILE = "annotations.json"


def found(root):
    """True when the folder holds a COCO dataset."""
    return (root / FILE).is_file()


def read(root, file=FILE):
    """Every image the JSON lists, with its boxes."""
    doc = json.loads((root / file).read_text())
    names = {c["id"]: c["name"] for c in doc["categories"]}
    boxes = defaultdict(list)
    for a in doc["annotations"]:
        boxes[a["image_id"]].append(Annotation(names[a["category_id"]], *a["bbox"]))
    for img in doc["images"]:
        image = find_image(root, img["file_name"])
        yield image, boxes[img["id"]], image, {}
