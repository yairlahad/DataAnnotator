"""The one data model: sources, annotators, stores, exporters and the GUI speak only these types.

A shape is the geometry of one annotation. Only Box exists today; masks and polygons join as new shape
types in SHAPES, and nothing else in the schema changes.
"""
from dataclasses import asdict, dataclass, field

STATUSES = ("auto", "edited", "accepted", "rejected")  # review state, in the order it usually moves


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
    source: str = "human"  # the annotator that made it, e.g. "grounding_dino:orange", or "human:<user>"
    status: str = "auto"
    changed_by: str = ""
    changed_at: str = ""  # ISO time of the last change


@dataclass
class ImageRecord:
    """An image of the project, its metadata (one key per storage layout level), its annotations and its review state."""
    id: str
    path: str
    width: int
    height: int
    meta: dict = field(default_factory=dict)
    annotations: list = field(default_factory=list)
    status: str = "todo"  # "todo" until a human marks the whole image done
    history: list = field(default_factory=list)  # [{"by", "day", "boxes", "completed"}]: one entry per person per day


def to_dict(record):
    """Plain dict of a record, for JSON."""
    return asdict(record)


def from_dict(d):
    """A record back from its dict."""
    anns = [Annotation(**{**a, "shape": SHAPES[a["shape"]["kind"]](**a["shape"])}) for a in d["annotations"]]
    return ImageRecord(**{**d, "annotations": anns})
