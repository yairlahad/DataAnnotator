"""Sources: where data sits. Each makes it available as a local folder and describes where a file came from.

    local.py   a folder on this machine
    minio.py   a MinIO console link (browser/ or buckets/), downloaded to the cache

Every source module has matches(path) and create(path, cache, wanted) returning an object with:
    root               the local folder holding the data
    describe(file)     {"type", ..., "path"} of a local file under root, for the record
"""
from importlib import import_module

SOURCES = ("minio", "local")  # tried in order; local takes any path the others refuse


def open(path, cache, wanted):
    """The source that understands this path, with the files it wants (wanted(file name) is True) available locally."""
    for name in SOURCES:
        module = import_module(f"dataio.sources.{name}")
        if module.matches(path):
            return module.create(path, cache, wanted)
    raise ValueError(f"no source understands {path}")
