"""A project in a local folder: <path>/<image id>.json per image."""
import json
from pathlib import Path

from core.schema import from_dict, to_dict


class LocalWorkspace:
    def __init__(self, path):
        self.path = Path(path)

    def file(self, image_id):
        """Where an image's record is kept."""
        return self.path / f"{image_id}.json"

    def save(self, record):
        """Write one image's record; a temp file and rename, so a crash never leaves half a file."""
        self.path.mkdir(parents=True, exist_ok=True)
        tmp = self.file(record.id).with_suffix(".tmp")
        tmp.write_text(json.dumps(to_dict(record), indent=1))
        tmp.replace(self.file(record.id))

    def load(self, image_id):
        """One image's record."""
        return from_dict(json.loads(self.file(image_id).read_text()))

    def records(self):
        """Every record, ordered by image id."""
        return [from_dict(json.loads(p.read_text())) for p in sorted(self.path.glob("*.json"))]

    def delete(self, image_id):
        """Drop one image's record file; the image file itself is left alone."""
        self.file(image_id).unlink()

    def has(self, image_id):
        """True when the image is already in the project."""
        return self.file(image_id).exists()


def create(path):
    """A local project in folder path."""
    return LocalWorkspace(path)
