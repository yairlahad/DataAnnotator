"""Annotators: models that propose annotations for an image. Their boxes come in as "auto", for a human to review.

    grounding_dino.py   open-vocabulary boxes from a text prompt (Apache-2.0)
    drone_detector.py   the orange detector the drones fly with (RF-DETR nano, ONNX)

An annotator only predicts; which images to run on and how its boxes join the existing ones is core/annotate.py's job.

Besides create(threshold, **settings), each module tells the app (the collection form) how to use it, so
a new annotator file shows up there:
    LABEL                its name for a person
    defaults(classes)    its settings for a collection, when picked in place of another annotator;
                         ValueError when it cannot find these classes

Any annotator draws every box scoring from LOWEST up. The collection's threshold (the annotator section of its config) is
only where each image's confidence bar starts in review (core/review.py): the value last picked on one, START at first.
"""
from typing import Protocol

from core import plugins


LOWEST = 0.1  # the lowest box score drawn and kept, and the low end of the confidence bar
START = 0.3  # where the confidence bars of a new collection start


class Annotator(Protocol):
    def predict(self, image):
        """Annotations for a PIL image, of the classes the annotator was set up with."""


def offered(settings, classes):
    """The annotator picked in these settings (name) and the ones that can find these classes (choices), by name and
    label."""
    choices = []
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
    module = plugins.module("annotators", settings["name"])
    model = settings.get("model", "").split("/")[-1]
    return ", ".join(x for x in (module.LABEL, model, f"confidence from {threshold(settings):g}") if x)


def switched(settings, classes, name):
    """The annotator settings with annotator name: as they are when it is the one picked, else its defaults for the
    classes, with bars from START (scores of two models do not compare), keeping the review's confidence."""
    if name == settings["name"]:
        return settings
    keep = {"confidence": settings["confidence"]} if "confidence" in settings else {}
    return {"name": name, **plugins.module("annotators", name).defaults(classes), **keep}
