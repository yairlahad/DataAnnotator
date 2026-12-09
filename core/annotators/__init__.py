"""Annotators: models that propose annotations for an image. Their boxes come in as "auto", for a human to review.

    grounding_dino.py   open-vocabulary boxes from a text prompt (Apache-2.0)

An annotator only predicts; which images to run on and how its boxes join the existing ones is core/annotate.py's job.
"""
from typing import Protocol


class Annotator(Protocol):
    def predict(self, image, classes):
        """Annotations for a PIL image; classes maps each label to its settings (prompt, threshold)."""
