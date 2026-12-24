"""Picks a component by the name the config gives it, so adding a collection, annotator or exporter is adding a file.

Every component module has create(**settings) returning an object with its kind's methods
(see the kind's __init__.py).
"""
from importlib import import_module
from pathlib import Path

HERE = Path(__file__).parent


def choices(kind):
    """The names a config can give a component of this kind: its files."""
    return sorted(p.stem for p in (HERE / kind).glob("*.py") if p.stem != "__init__")


def module(kind, name):
    """The module of the component of this kind with this name; ValueError naming the choices when there is none."""
    if name not in choices(kind):
        raise ValueError(f"unknown {kind[:-1]} '{name}'; choose one of: {', '.join(choices(kind))}")
    return import_module(f"core.{kind}.{name}")


def create(kind, settings):
    """The component of this kind named in settings["name"], built with the rest of the settings; ValueError naming
    the choices when there is no such one."""
    settings = dict(settings)
    return module(kind, settings.pop("name")).create(**settings)
