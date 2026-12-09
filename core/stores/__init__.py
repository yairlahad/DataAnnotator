"""Stores: where the project's records live, the only source of truth. Exports are made from a store.

    local.py   one JSON per image in a folder

A store saves one record at a time, so every edit is kept the moment it is made.
"""
from typing import Protocol


class Store(Protocol):
    def save(self, record):
        """Keep one image's record."""

    def load(self, image_id):
        """One image's record."""

    def records(self):
        """Every record of the project."""

    def has(self, image_id):
        """True when the image is already in the project."""
