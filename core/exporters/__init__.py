"""Exporters: label files in the formats trainers read. Derived output, never edited by hand.

    coco.py   one annotations.json per folder
    yolo.py   a .txt per image and a data.yaml per folder

An exporter writes only the label files of one folder of images; where each image goes is the layout's job
(core/export.py), so formats and the company folder tree stay independent.
"""
from typing import Protocol


class Exporter(Protocol):
    def write(self, items, classes, out_dir):
        """Label files in out_dir for items: (image file name in out_dir, record, annotations to write)."""
