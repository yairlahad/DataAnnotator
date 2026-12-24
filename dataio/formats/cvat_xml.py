"""CVAT for images 1.1 export: annotations.xml with <image name> holding <box label xtl ytl xbr ybr>."""
import xml.etree.ElementTree as ET

from dataio.formats import IMAGE_EXTS, find_image
from dataio.items import Annotation

SUFFIXES = IMAGE_EXTS | {".xml"}
FILE = "annotations.xml"


def found(root):
    """True when the folder holds a CVAT export."""
    return (root / FILE).is_file()


def read(root, file=FILE):
    """Every image the XML lists, with its boxes."""
    for img in ET.parse(root / file).getroot().iter("image"):
        image = find_image(root, img.get("name"))
        yield image, [box(b) for b in img.iter("box")], image, {}


def box(el):
    """A CVAT box element as an Annotation."""
    x1, y1, x2, y2 = (float(el.get(k)) for k in ("xtl", "ytl", "xbr", "ybr"))
    return Annotation(el.get("label"), x1, y1, x2 - x1, y2 - y1)
