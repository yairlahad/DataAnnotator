"""Images with YOLO labels: <root>/images/<name>.<ext> and <root>/labels/<name>.txt (the ObjectDetection store layout).

Their boxes come in as accepted, made by "import:<root folder name>": they are earlier human labels to review.
"""
from pathlib import Path

from core.exporters.yolo import parse
from core.schema import Annotation
from core.sources import image_size, images_under


class YoloSource:
    def __init__(self, root, classes):
        self.root, self.classes = Path(root), classes

    def items(self):
        """Every image under images/ with the boxes of its label file (none when the file is missing)."""
        for img in images_under(self.root / "images"):
            yield img, self.annotations(self.root / "labels" / f"{img.stem}.txt", *image_size(img))

    def annotations(self, label_file, width, height):
        """The label file's boxes as annotations, in pixels."""
        if not label_file.exists():
            return []
        rows = [parse(line, width, height) for line in label_file.read_text().splitlines() if line.strip()]
        return [Annotation(self.classes[cls], box, 1.0, f"import:{self.root.name}", "accepted") for cls, box in rows]


def create(root, classes):
    """A source reading root/images and root/labels; classes names the label files' class ids in order."""
    return YoloSource(root, classes)
