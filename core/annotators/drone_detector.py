"""The fruit detectors the drones fly with (RF-DETR nano), from their ONNX files; they run on the CPU, no GPU needed.

Each knows one fruit. A model goes by the name production uses for it (AI_STATE in a site's definitions and in each
flight's fieldFile.json), which is its folder on the company share. It is copied to the cache once, so it works offline
after that. When production moves to a new one, change FLOWN; a collection keeps the model its config names. The setting
model also takes a path to any ONNX with the drone's interface, e.g. one trained in ObjectDetection:
    input   uint8 [1, height, width, 3], RGB
    boxes   [1, N, 1, 4], x1 y1 x2 y2 as shares of the image;   confs   [1, N, 1]
"""
import shutil
from pathlib import Path

from core import share
from core.schema import Annotation, Box

LABEL = "Drone detector"
MODELS = Path(share.DATA_ROOT).parent / "trt_models_versioning"  # the share's models, a folder each
FLOWN = {"orange": "rfdetr_nano_1", "apple": "rfdetr_nano_apples_1"}  # class -> the model that finds it, as flown in
# December 2026 (apples: trained on red ones)
CACHE = Path(__file__).resolve().parents[2] / "cache/models"
SAME_BOX_IOU = 0.5  # of two boxes overlapping more than this, the better one is kept, as on the drone


def defaults(classes):
    """Its settings for a collection of these classes; ValueError when no model finds them."""
    if len(classes) != 1 or classes[0] not in FLOWN:
        raise ValueError(f"a drone detector finds one of {', '.join(FLOWN)}, not {', '.join(classes)}")
    return {"model": FLOWN[classes[0]], "label": classes[0]}


def local(model):
    """The ONNX file, on this computer, of a model given by name or path; a named one is copied from the share once."""
    if str(model).endswith(".onnx"):
        return Path(model)
    copy = CACHE / f"{model}.onnx"
    if not copy.exists():
        found = sorted((MODELS / model).glob("*.onnx")) if share.exists(MODELS / model) else []
        if not found:
            raise ValueError(f"no model {model} in {share.place(MODELS)}: is the share connected?")
        copy.parent.mkdir(parents=True, exist_ok=True)
        part = copy.with_suffix(".part")  # a copy cut short is never taken for the model
        shutil.copyfile(found[0], part)
        part.replace(copy)
    return copy


class DroneDetector:
    def __init__(self, model, label, threshold):
        import onnxruntime
        path = local(model)
        self.session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        _, self.height, self.width, _ = self.session.get_inputs()[0].shape
        self.threshold, self.label, self.name = threshold, label, path.stem

    def predict(self, image):
        """The fruits it finds in a PIL image, scoring at least the threshold."""
        import cv2
        import numpy as np
        frame = np.asarray(image.resize((self.width, self.height)) if image.size != (self.width, self.height) else image)
        boxes, scores = self.session.run(["boxes", "confs"], {self.session.get_inputs()[0].name: frame[None]})
        w, h = image.size
        corners = boxes[0, :, 0].clip(0, 1) * [w, h, w, h]
        found = np.concatenate([corners[:, :2], corners[:, 2:] - corners[:, :2]], axis=1)
        scores = scores[0, :, 0]
        best = cv2.dnn.NMSBoxes(found.tolist(), scores.tolist(), self.threshold, SAME_BOX_IOU)
        return [Annotation(self.label, Box(*found[i].tolist()), round(float(scores[i]), 4), self.name, "auto")
                for i in best if found[i, 2] > 0 and found[i, 3] > 0]


def create(threshold, model=FLOWN["orange"], label="orange"):
    """A drone's detector, keeping boxes from this score up; label: the class its boxes get; model: a name on the share, or
    an ONNX file with the same interface."""
    return DroneDetector(model, label, threshold)
