"""YOLO: a .txt per image next to it, one box per line "<class> <cx> <cy> <w> <h>" normalized to 0..1,
and a data.yaml naming the classes."""
from pathlib import Path

import yaml



class YoloExporter:
    def write(self, items, classes, out_dir):
        """A .txt per image and data.yaml in out_dir."""
        out_dir = Path(out_dir)
        for file_name, record, kept in items:
            lines = [line(classes.index(a.label), a.shape, record.width, record.height) for a in kept]
            (out_dir / file_name).with_suffix(".txt").write_text("".join(lines))
        (out_dir / "data.yaml").write_text(yaml.safe_dump({"names": dict(enumerate(classes))}))


def line(cls, box, width, height):
    """One YOLO line of a pixel box."""
    cx, cy = (box.x + box.w / 2) / width, (box.y + box.h / 2) / height
    return f"{cls} {cx:.6f} {cy:.6f} {box.w / width:.6f} {box.h / height:.6f}\n"


def create():
    """A YOLO exporter."""
    return YoloExporter()
