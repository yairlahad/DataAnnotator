"""dataio: get images from where they are (source) in what they are (format), with any annotations they carry.

    sources/   where: local.py (a folder), minio.py (a MinIO console link); picked from the path
    formats/   what:  images.py, video.py (frames at a fixed rate), yolo.py, coco.py, cvat_xml.py

Imports nothing from the rest of DataAnnotator, so it can move to its own repo unchanged.
"""
from dataio import formats, sources
from dataio.items import Annotation, SourceImage


def read(path, media="images", annotations=None, cache="cache", include="*", **settings):
    """Every image at path as a SourceImage; annotations names an annotated format ("auto": found from the files),
    else media says the raw kind.
    include keeps only raw files whose name matches it, e.g. "*_C.avi" for a flight's colour video."""
    if annotations and include != "*":
        raise ValueError("include filters raw media only; an annotated dataset is read whole")
    auto = annotations == formats.AUTO
    fmt = None if auto else formats.pick(annotations or media)
    suffixes = formats.any_suffixes() if auto else fmt.SUFFIXES
    place = sources.open(path, cache, lambda name: formats.wanted(name, suffixes, include))
    fmt = formats.detect(place.root) if auto else fmt
    if not annotations:
        settings["include"] = include
    if getattr(fmt, "USES_CACHE", False):
        settings["cache"] = cache
    for image, anns, source_file, meta in fmt.read(place.root, **settings):
        yield SourceImage(image, anns, {**place.describe(source_file), **meta})
