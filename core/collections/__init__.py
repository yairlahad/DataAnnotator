"""Collections: where the collection's records live, the only source of truth. Exports are made from a collection.

    local.py   one JSON per image in a folder

A record is one image's working copy: where the image is, its meta and source, its boxes with their review
status, and who changed what. A collection saves one record at a time, so every edit is kept the moment it is made;
the files trainers read (YOLO .txt, COCO .json) are written only on export (core/exporters).
"""
from typing import Protocol


class Collection(Protocol):
    def save(self, record):
        """Keep one image's record."""

    def load(self, image_id):
        """One image's record."""

    def records(self):
        """Every record of the collection."""

    def has(self, image_id):
        """True when the image is already in the collection."""

    def remove(self, image_id):
        """Forget one image's record (for frames no longer picked; a person's delete keeps it, see core/review.py)."""

    def log_export(self, entry):
        """Note one export of the collection (when, who, how, where)."""

    def exports(self):
        """The collection's exports noted so far, oldest first."""

    def drop(self):
        """Remove the whole collection's work (the images themselves stay where they are)."""
