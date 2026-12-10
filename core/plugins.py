"""Picks a component by the name the config gives it, so adding a collection, annotator or exporter is adding a file.

Every component module has create(**settings) returning an object with its kind's methods
(see the kind's __init__.py).
"""
from importlib import import_module


def create(kind, settings):
    """The component of this kind named in settings["name"], built with the rest of the settings."""
    settings = dict(settings)
    return import_module(f"core.{kind}.{settings.pop('name')}").create(**settings)
