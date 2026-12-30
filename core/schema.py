"""The one data model: fetch, annotators, collections, exporters and the GUI speak only these types.

A shape is the geometry of one annotation. Only Box exists today; masks and polygons join as new shape
types in SHAPES, and nothing else in the schema changes.
"""
from dataclasses import asdict, dataclass, field


@dataclass
class Box:
    """An axis-aligned box in image pixels: top-left corner and size."""
    x: float
    y: float
    w: float
    h: float
    kind: str = "box"


SHAPES = {"box": Box}  # shape kind -> type, to read shapes back from disk


@dataclass
class Annotation:
    """One labelled shape, who made it, who last changed it and where it stands in review."""
    label: str
    shape: Box
    score: float = 1.0
    made_by: str = "human"  # e.g. "grounding-dino-base:orange", "human:<user>" or "import:coco"
    status: str = "auto"  # auto -> accepted / edited / rejected, as a person reviews it
    changed_by: str = ""
    changed_at: str = ""  # ISO time of the last change


@dataclass
class ImageRecord:
    """An image of the collection, its meta (one key per layout level, and its source), its annotations and its review state."""
    id: str
    path: str
    width: int
    height: int
    meta: dict = field(default_factory=dict)
    annotations: list = field(default_factory=list)
    status: str = "todo"  # "todo" until a human marks the whole image "done"; "deleted" keeps it out of review and export
    history: list = field(default_factory=list)  # [{"by", "day", "boxes", "completed"}]: one entry per person per day, plus "event" ones (deleted, restored)
    annotated_by: str = ""  # the annotator settings that last drew boxes on it (core/annotate.py signature); "" for none
    threshold: float | None = None  # the score a person picked for this image: model boxes below it are hidden; None: the collection's


def to_dict(record):
    """Plain dict of a record, for JSON."""
    return asdict(record)


def from_dict(d):
    """A record back from its dict."""
    anns = [Annotation(**{**a, "shape": SHAPES[a["shape"]["kind"]](**a["shape"])}) for a in d["annotations"]]
    return ImageRecord(**{**d, "annotations": anns})
