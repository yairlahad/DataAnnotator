"""Annotators: models that propose annotations for an image. Their boxes come in as "auto", for a human to review.

    grounding_dino.py   open-vocabulary boxes from a text prompt (Apache-2.0)
    drone_detector.py   the orange detector the drones fly with (RF-DETR nano, ONNX)

An annotator only predicts; which images to run on and how its boxes join the existing ones is core/annotate.py's job.

Besides create(**settings), each module tells the app (the collection form) what a person may change,
so a new annotator file shows up there with its own fields:
    LABEL                its name for a person
    TUNABLE              {key: {label, min, max, step}}, one field each
    defaults(classes)    its settings for a collection, when picked in place of another annotator;
                         ValueError when it cannot find these classes
    tuned(settings)      the TUNABLE values its settings hold
    tune(settings, values)   its settings with those values set
"""
from typing import Protocol

from core import plugins


class Annotator(Protocol):
    def predict(self, image):
        """Annotations for a PIL image, of the classes the annotator was set up with."""


def offered(settings, classes):
    """The annotator picked in these settings (name) and the ones that can find these classes (choices), each with the
    settings a person may change and their values: the picked one's own, another's defaults."""
    choices = []
    for name in plugins.choices("annotators"):
        module = plugins.module("annotators", name)
        try:
            values = module.tuned(settings if name == settings["name"] else module.defaults(classes))
        except ValueError:  # not trained on these classes
            continue
        choices.append({"name": name, "label": module.LABEL, "tunable": module.TUNABLE, "values": values})
    return {"name": settings["name"], "choices": choices}


def described(settings):
    """The annotator these settings pick, in words: its label, its model, and each value a person may change."""
    module = plugins.module("annotators", settings["name"])
    values = [f"{module.TUNABLE[k]['label'].lower()} {v}" for k, v in module.tuned(settings).items()]
    model = settings.get("model", "").split("/")[-1]
    return ", ".join(x for x in (module.LABEL, model, *values) if x)


def switched(settings, classes, name, values):
    """The annotator settings with annotator name and these tunable values; another annotator starts from its defaults
    for the classes, keeping the review's confidence."""
    module = plugins.module("annotators", name)
    if name == settings["name"] and values == module.tuned(settings):
        return settings  # as it was, also when its config leaves a value to the default
    keep = {"confidence": settings["confidence"]} if "confidence" in settings else {}
    base = settings if settings["name"] == name else {"name": name, **module.defaults(classes), **keep}
    return module.tune(base, {k: values[k] for k in module.TUNABLE})
