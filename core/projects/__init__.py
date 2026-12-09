"""Projects: where the project's records live, the only source of truth. Exports are made from a project.

    local.py   one JSON per image in a folder

A record is one image's working copy: where the image is, its meta and source, its boxes with their review
status, and who changed what. A project saves one record at a time, so every edit is kept the moment it is made;
the files trainers read (YOLO .txt, COCO .json) are written only on export (core/exporters).
"""
from typing import Protocol


class Project(Protocol):
    def save(self, record):
        """Keep one image's record."""

    def load(self, image_id):
        """One image's record."""

    def records(self):
        """Every record of the project."""

    def delete(self, image_id):
        """Drop one image's record (the image file itself is left alone)."""

    def has(self, image_id):
        """True when the image is already in the project."""
