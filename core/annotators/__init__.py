"""Annotators: models that propose annotations for an image. Their boxes come in as "auto", for a human to review.

    grounding_dino.py   open-vocabulary boxes from a text prompt (Apache-2.0)
    drone_detector.py   the orange and apple detectors the drones fly with (RF-DETR nano, ONNX)

An annotator only predicts; which images to run on and how its boxes join the existing ones is core/annotate.py's job.

Besides create(threshold, **settings), each module tells the app (the collection form) how to use it, so
a new annotator file shows up there:
    LABEL                its name for a person
    defaults(classes)    its settings for a collection, when picked in place of another annotator;
                         ValueError when it cannot find these classes

Any annotator draws every box scoring from LOWEST up. The collection's threshold (the annotator section of its config) is
only where each image's confidence bar starts in review (core/review.py): the value last picked on one, START at first.

Images that come with boxes may also be reviewed with no model at all: CURRENT in place of an annotator's name.
"""
from typing import Protocol

from core import plugins


LOWEST = 0.1  # the lowest box score drawn and kept, and the low end of the confidence bar
START = 0.3  # where the confidence bars of a new collection start
CURRENT = "current"  # the annotator name for no model: only the boxes the images came with
CURRENT_LABEL = "Use current"  # its name for a person


class Annotator(Protocol):
    def predict(self, image):
        """Annotations for a PIL image, of the classes the annotator was set up with."""


class NoModel:
    """The annotator CURRENT names: it adds no box to those the images came with."""

    def predict(self, image):
        """No boxes."""
        return []


def create(settings):
    """The annotator these settings pick, ready to predict."""
    return NoModel() if settings["name"] == CURRENT else plugins.create("annotators", settings)


def offered(settings, classes, with_boxes=False):
    """The annotator picked in these settings (name) and the ones that can find these classes (choices), by name and
    label; CURRENT first when the images come with_boxes."""
    choices = [{"name": CURRENT, "label": CURRENT_LABEL}] if with_boxes else []
    for name in plugins.choices("annotators"):
        module = plugins.module("annotators", name)
        try:
            if name != settings["name"]:
                module.defaults(classes)
        except ValueError:  # not trained on these classes
            continue
        choices.append({"name": name, "label": module.LABEL})
    return {"name": settings["name"], "choices": choices}


def threshold(settings):
    """The score the collection's confidence bars start at."""
    return max(settings.get("threshold", START), LOWEST)


def described(settings):
    """The annotator these settings pick, in words: its label, its model, and where the confidence bars start."""
    if settings["name"] == CURRENT:
        return f"{CURRENT_LABEL} (no model)"
    module = plugins.module("annotators", settings["name"])
    model = settings.get("model", "").split("/")[-1]
    return ", ".join(x for x in (module.LABEL, model, f"confidence from {threshold(settings):g}") if x)


def switched(settings, classes, name):
    """The annotator settings with annotator name: as they are when it is the one picked, else its defaults for the
    classes, with bars from START (scores of two models do not compare), keeping the review's confidence."""
    if name == settings["name"]:
        return settings
    keep = {"confidence": settings["confidence"]} if "confidence" in settings else {}
    defaults = {} if name == CURRENT else plugins.module("annotators", name).defaults(classes)
    return {"name": name, **defaults, **keep}
