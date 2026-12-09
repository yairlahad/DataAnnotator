"""Images in a local folder, searched recursively, with no labels."""
from pathlib import Path

from core.sources import images_under


class LocalSource:
    def __init__(self, root):
        self.root = Path(root)

    def items(self):
        """Every image under the folder, unlabelled."""
        return ((p, []) for p in images_under(self.root))


def create(root):
    """A source reading the images under folder root."""
    return LocalSource(root)
