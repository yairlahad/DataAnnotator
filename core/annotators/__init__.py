"""Annotators: models that propose annotations for an image. Their boxes come in as "auto", for a human to review.

    grounding_dino.py   open-vocabulary boxes from a text prompt (Apache-2.0)

An annotator only predicts; which images to run on and how its boxes join the existing ones is core/annotate.py's job.

Besides create(**settings), each module tells the app's Annotator dialog what a person may change, so a new annotator
file shows up there with its own fields:
    TUNABLE              {key: {label, min, max, step}}, one field each
    defaults(classes)    its settings for a collection, when picked in place of another annotator
    tuned(settings)      the TUNABLE values its settings hold
    tune(settings, values)   its settings with those values set
"""
from typing import Protocol

from core import plugins


class Annotator(Protocol):
    def predict(self, image):
        """Annotations for a PIL image, of the classes the annotator was set up with."""


def listed():
    """The annotators a collection may pick, each with the settings a person may change."""
    return [{"name": n, "tunable": plugins.module("annotators", n).TUNABLE} for n in plugins.choices("annotators")]


def current(settings):
    """A collection's annotator (its config's annotator settings): its name and its tunable values."""
    return {"name": settings["name"], "values": plugins.module("annotators", settings["name"]).tuned(settings)}


def switched(settings, classes, name, values):
    """The annotator settings with annotator name and these tunable values; another annotator starts from its defaults
    for the classes, keeping the review's confidence."""
    module = plugins.module("annotators", name)
    keep = {"confidence": settings["confidence"]} if "confidence" in settings else {}
    base = settings if settings["name"] == name else {"name": name, **module.defaults(classes), **keep}
    return module.tune(base, {k: values[k] for k in module.TUNABLE})
