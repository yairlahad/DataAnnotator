"""What dataio gives back: plain types, independent of any tool that uses them."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Annotation:
    """A labelled box in image pixels: top-left corner and size."""
    label: str
    x: float
    y: float
    w: float
    h: float


@dataclass
class SourceImage:
    """One local image, the annotations it came with, and where it came from (source type, place, file, frame)."""
    path: Path
    annotations: list = field(default_factory=list)
    source: dict = field(default_factory=dict)
