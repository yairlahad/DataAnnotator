"""The orange detector the drones fly with (RF-DETR nano), from its ONNX file; runs on the CPU, no GPU needed.

It knows oranges only. A model goes by the name production uses for it (AI_STATE in a site's definitions and in each
flight's fieldFile.json), which is its folder on the company share. It is copied to the cache once, so it works offline
after that. When production moves to a new one, change MODEL; a collection keeps the model its config names. The setting
model also takes a path to any ONNX with the drone's interface, e.g. one trained in ObjectDetection:
    input   uint8 [1, height, width, 3], RGB
    boxes   [1, N, 1, 4], x1 y1 x2 y2 as shares of the image;   confs   [1, N, 1]
"""
import shutil
from pathlib import Path

from core import share
from core.schema import Annotation, Box

LABEL = "Drone detector (oranges)"
MODELS = Path(share.DATA_ROOT).parent / "trt_models_versioning"  # the share's models, a folder each
MODEL = "rfdetr_nano_1"  # what production uses for oranges (2026-12-27)
CACHE = Path(__file__).resolve().parents[2] / "cache/models"
CLASSES = ["orange"]  # what it was trained on
DEFAULT_THRESHOLD = 0.5  # as on the drone (the model's config.json)
SAME_BOX_IOU = 0.5  # of two boxes overlapping more than this, the better one is kept, as on the drone
TUNABLE = {"threshold": {"label": "Threshold", "min": 0.05, "max": 0.95, "step": 0.05}}


def defaults(classes):
    """Its settings for a collection of these classes; ValueError when it was not trained on them."""
    if list(classes) != CLASSES:
        raise ValueError(f"the drone detector finds only {', '.join(CLASSES)}, not {', '.join(classes)}")
    return {"model": MODEL, "threshold": DEFAULT_THRESHOLD}


def tuned(settings):
    """The values of TUNABLE in its settings."""
    return {"threshold": settings.get("threshold", DEFAULT_THRESHOLD)}


def tune(settings, values):
    """Its settings with the values of TUNABLE set."""
    return {**settings, "threshold": float(values["threshold"])}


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
    def __init__(self, model, threshold):
        import onnxruntime
        path = local(model)
        self.session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        _, self.height, self.width, _ = self.session.get_inputs()[0].shape
        self.threshold, self.name = threshold, path.stem

    def predict(self, image):
        """The oranges it finds in a PIL image, scoring at least the threshold."""
        import cv2
        import numpy as np
        frame = np.asarray(image.resize((self.width, self.height)) if image.size != (self.width, self.height) else image)
        boxes, scores = self.session.run(["boxes", "confs"], {self.session.get_inputs()[0].name: frame[None]})
        w, h = image.size
        corners = boxes[0, :, 0].clip(0, 1) * [w, h, w, h]
        found = np.concatenate([corners[:, :2], corners[:, 2:] - corners[:, :2]], axis=1)
        scores = scores[0, :, 0]
        best = cv2.dnn.NMSBoxes(found.tolist(), scores.tolist(), self.threshold, SAME_BOX_IOU)
        return [Annotation(CLASSES[0], Box(*found[i].tolist()), round(float(scores[i]), 4), self.name, "auto")
                for i in best if found[i, 2] > 0 and found[i, 3] > 0]


def create(model=MODEL, threshold=DEFAULT_THRESHOLD):
    """The drone's orange detector; model: another ONNX file with the same interface."""
    return DroneDetector(model, threshold)
