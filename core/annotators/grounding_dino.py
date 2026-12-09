"""Grounding DINO through Hugging Face transformers: boxes for any text prompt, no training needed.

Weights: IDEA-Research/grounding-dino-tiny or -base on the Hugging Face hub, Apache-2.0 (free for commercial use).
One pass per class, so each box's class is the prompt it was found with.
"""
import torch
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

from core.schema import Annotation, Box


class GroundingDino:
    def __init__(self, model, text_threshold):
        self.name = model.split("/")[-1]
        self.text_threshold = text_threshold
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.processor = AutoProcessor.from_pretrained(model)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(model).to(self.device).eval()

    @torch.no_grad()
    def predict(self, image, classes):
        """Boxes of every class whose score passes the class threshold."""
        return [a for label, c in classes.items() for a in self.predict_class(image, label, c["prompt"], c["threshold"])]

    def predict_class(self, image, label, prompt, threshold):
        """Boxes of one class from its prompt."""
        inputs = self.processor(images=image, text=prompt_text(prompt), return_tensors="pt").to(self.device)
        outputs = self.model(**inputs)
        found = self.processor.post_process_grounded_object_detection(
            outputs, inputs.input_ids, threshold=threshold, text_threshold=self.text_threshold,
            target_sizes=[image.size[::-1]])[0]
        return [Annotation(label, Box(x0, y0, x1 - x0, y1 - y0), round(score, 4), f"{self.name}:{prompt}", "auto")
                for (x0, y0, x1, y1), score in zip(found["boxes"].tolist(), found["scores"].tolist())]


def prompt_text(prompt):
    """The prompt as Grounding DINO expects it: lower case, ending with a period."""
    return prompt.lower().rstrip(".") + "."


def create(model="IDEA-Research/grounding-dino-base", text_threshold=0.25):
    """A Grounding DINO annotator; the model downloads on first use."""
    return GroundingDino(model, text_threshold)
