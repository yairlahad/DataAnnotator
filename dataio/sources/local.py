"""A folder on this machine: used where it is, nothing copied."""
from pathlib import Path


class LocalSource:
    def __init__(self, path):
        self.root = Path(path).expanduser().resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"there is no folder {self.root}")

    def describe(self, file):
        """Where a file came from: its full path."""
        return {"type": "local", "path": str(Path(file).resolve())}


def matches(path):
    """Any plain path."""
    return "://" not in path


def create(path, cache, wanted):
    """The folder at path."""
    return LocalSource(path)
