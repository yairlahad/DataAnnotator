"""Plain images in a folder, searched recursively, with no annotations."""
from dataio.formats import IMAGE_EXTS, images_under

SUFFIXES = IMAGE_EXTS


def read(root, include="*"):
    """Every image whose name matches include, unlabelled."""
    return ((p, [], p, {}) for p in images_under(root, include))
