"""Formats: what the data is. Raw media (images, video) or an annotated dataset (yolo, coco, cvat_xml).

Every format module has SUFFIXES (the file types it needs, so a source fetches only those) and
read(root, **settings) yielding (local image, [Annotation], file it came from, extra source meta).
A format that writes files (video frames) sets USES_CACHE and also gets the cache folder; raw media formats
(images, video) also get include, a file name pattern.
"""
from fnmatch import fnmatch
from importlib import import_module

from pathlib import Path

from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def pick(name):
    """The format module of this name."""
    return import_module(f"dataio.formats.{name}")


def wanted(name, suffixes, include="*"):
    """True for a file name of one of these types that matches the include pattern."""
    return Path(name).suffix.lower() in suffixes and fnmatch(Path(name).name, include)


def files_under(root, suffixes, include="*"):
    """Every wanted file under a folder, in a stable order."""
    return sorted(p for p in root.rglob("*") if wanted(p.name, suffixes, include))


def images_under(root, include="*"):
    """Every image under a folder, in a stable order."""
    return files_under(root, IMAGE_EXTS, include)


def find_image(root, name):
    """An annotated dataset's image by the name its annotations give, beside them or under images/."""
    for candidate in (root / name, root / "images" / name):
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"{name} not under {root} or {root / 'images'}")


def image_size(path):
    """Width and height of an image file, without decoding its pixels."""
    with Image.open(path) as im:
        return im.size
