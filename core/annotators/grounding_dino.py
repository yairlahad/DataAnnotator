"""Grounding DINO through Hugging Face transformers: boxes for any text prompt, no training needed.

Weights: IDEA-Research/grounding-dino-tiny or -base on the Hugging Face hub, Apache-2.0 (free for commercial use).
One pass per class, so each box's class is the prompt it was found with. torch loads only when a model is built, so the
app can list this annotator and its settings without it.
"""
from core.schema import Annotation, Box

LABEL = "Grounding DINO"


def defaults(classes):
    """Its settings for a collection of these classes, when it is picked in place of another annotator."""
    return {"model": "IDEA-Research/grounding-dino-base", "text_threshold": 0.25,
            "prompts": {c: {"prompt": c} for c in classes}}


class GroundingDino:
    def __init__(self, model, threshold, text_threshold, prompts):
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        self.torch = torch
        self.prompts = prompts
        self.name = model.split("/")[-1]
        self.threshold, self.text_threshold = threshold, text_threshold
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.processor = AutoProcessor.from_pretrained(model)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(model).to(self.device).eval()

    def predict(self, image):
        """Boxes of every class scoring at least the threshold."""
        with self.torch.no_grad():
            return [a for label, p in self.prompts.items()
                    for a in self.predict_class(image, label, p.get("prompt", label))]

    def predict_class(self, image, label, prompt):
        """Boxes of one class from its prompt."""
        inputs = self.processor(images=image, text=prompt_text(prompt), return_tensors="pt").to(self.device)
        outputs = self.model(**inputs)
        found = self.processor.post_process_grounded_object_detection(
            outputs, inputs.input_ids, threshold=self.threshold, text_threshold=self.text_threshold,
            target_sizes=[image.size[::-1]])[0]
        return [Annotation(label, Box(x0, y0, x1 - x0, y1 - y0), round(score, 4), f"{self.name}:{prompt}", "auto")
                for (x0, y0, x1, y1), score in zip(found["boxes"].tolist(), found["scores"].tolist())]


def prompt_text(prompt):
    """The prompt as Grounding DINO expects it: lower case, ending with a period."""
    return prompt.lower().rstrip(".") + "."


def create(prompts, threshold, model="IDEA-Research/grounding-dino-base", text_threshold=0.25):
    """A Grounding DINO annotator; prompts maps each class to its text prompt; boxes from score
    threshold up are kept. The model downloads on first use."""
    return GroundingDino(model, threshold, text_threshold, prompts)
