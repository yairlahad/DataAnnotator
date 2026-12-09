"""Sources: where raw images come from, with the labels they already have.

    local.py   a folder of images, no labels
    yolo.py    images/ + labels/ in YOLO format (e.g. the ObjectDetection store), labels kept for review

A source yields (local image path, [Annotation]); a remote source (bucket, server) downloads to a local cache first.
"""
from typing import Protocol

from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


class Source(Protocol):
    def items(self):
        """(local image path, its existing annotations) for every image of the source."""


def image_size(path):
    """Width and height of an image file, without decoding its pixels."""
    with Image.open(path) as im:
        return im.size


def images_under(root):
    """Every image under a folder, in a stable order."""
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in IMAGE_EXTS)
