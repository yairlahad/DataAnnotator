"""A collection in a local folder: <path>/<image id>.json per image, <path>/recordings/<recording>.json per recording,
and its exports noted in <path>/exports.jsonl."""
import json
import shutil
from pathlib import Path

from core.schema import from_dict, to_dict


PAST_EXPORTS = "past_exports.jsonl"  # exports since deleted from the training data
EXPORT_LOG = "exports.jsonl"  # one line per export; not *.json, so it is never read as a record
RECORDINGS = "recordings"  # folder of <recording>.json, each recording's description (fetch writes them)


class LocalWorkspace:
    def __init__(self, path):
        self.path = Path(path)
        self.read = {}  # record file -> (its modification time, its record): files unchanged are not read again

    def file(self, image_id):
        """Where an image's record is kept."""
        return self.path / f"{image_id}.json"

    def save(self, record):
        """Write one image's record; a temp file and rename, so a crash never leaves half a file."""
        self.path.mkdir(parents=True, exist_ok=True)
        tmp = self.file(record.id).with_suffix(".tmp")
        tmp.write_text(json.dumps(to_dict(record), indent=1))
        tmp.replace(self.file(record.id))

    def remove(self, image_id):
        """Delete one image's record file."""
        self.file(image_id).unlink(missing_ok=True)

    def move(self, path):
        """Move the folder of records to path; ValueError when something is there already."""
        path = Path(path)
        if path.exists():
            raise ValueError(f"there is already a folder {path}")
        if self.path.exists():
            self.path.rename(path)
        self.path, self.read = path, {}

    def drop(self):
        """Remove the folder of records; the images themselves stay where they are."""
        shutil.rmtree(self.path, ignore_errors=True)

    def load(self, image_id):
        """One image's record."""
        return from_dict(json.loads(self.file(image_id).read_text()))

    def records(self):
        """Every record, ordered by image id; only files changed since the last call are read again. Use load() for a
        record you will change without saving."""
        found = {}
        for p in sorted(self.path.glob("*.json")):
            mtime = p.stat().st_mtime_ns
            known = self.read.get(p)
            found[p] = known if known and known[0] == mtime else (mtime, from_dict(json.loads(p.read_text())))
        self.read = found
        return [r for _, r in found.values()]  # shared with the next call: change one only to save it

    def save_recordings(self, recordings):
        """<path>/recordings/<recording>.json per recording, in the share's recording.json format; others removed."""
        folder = self.path / RECORDINGS
        folder.mkdir(parents=True, exist_ok=True)
        for name, info in recordings.items():
            tmp = folder / f"{name}.tmp"
            tmp.write_text(json.dumps(info, indent=1, ensure_ascii=False))
            tmp.replace(folder / f"{name}.json")
        for p in folder.glob("*.json"):
            if p.stem not in recordings:
                p.unlink()

    def recordings(self):
        """Every recording's description kept, by name."""
        return {p.stem: json.loads(p.read_text()) for p in sorted((self.path / RECORDINGS).glob("*.json"))}

    def log_export(self, entry):
        """Add one export to the log."""
        with open(self.path / EXPORT_LOG, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def exports(self):
        """Every export noted, oldest first."""
        log = self.path / EXPORT_LOG
        return [json.loads(line) for line in log.read_text().splitlines() if line] if log.exists() else []

    def forget_exports(self):
        """Count as not exported: the exports noted move to the past ones."""
        log = self.path / EXPORT_LOG
        with open(self.path / PAST_EXPORTS, "a") as f:
            f.write(log.read_text())
        log.unlink()

    def has(self, image_id):
        """True when the image is already in the collection."""
        return self.file(image_id).exists()


def create(path):
    """A local collection in folder path."""
    return LocalWorkspace(path)
