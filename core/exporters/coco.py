"""COCO detection: one annotations.json per folder, boxes as x, y, w, h in pixels.

Category ids start at 1, as in COCO: class i is category i + 1 (as ObjectDetection formats/coco.py).
"""
import json
from pathlib import Path


class CocoExporter:
    def write(self, items, classes, out_dir):
        """out_dir/annotations.json of the folder's images."""
        images, anns = [], []
        for n, (file_name, record, kept) in enumerate(items, 1):
            images.append({"id": n, "file_name": file_name, "width": record.width, "height": record.height})
            for a in kept:
                s = a.shape
                anns.append({"id": len(anns) + 1, "image_id": n, "category_id": classes.index(a.label) + 1,
                             "bbox": [s.x, s.y, s.w, s.h], "area": s.w * s.h, "iscrowd": 0})
        cats = [{"id": i + 1, "name": c, "supercategory": "objects"} for i, c in enumerate(classes)]
        doc = {"images": images, "annotations": anns, "categories": cats}
        (Path(out_dir) / "annotations.json").write_text(json.dumps(doc))


def create():
    """A COCO exporter."""
    return CocoExporter()
