// The open image's threshold (its confidence bar) and which boxes it hides, as the server counts them (core/review.py).
import { S } from "./state.js";

export const threshold = () => S.preview ?? S.rec.threshold ?? S.cfg.threshold;  // while dragged, picked for the image, or the one last picked

export function pick(value) {
  // Give the open image this threshold; images without their own start at it from now on (the server keeps it too).
  S.preview = null;
  S.rec.threshold = S.cfg.threshold = value;
}

export const byModel = a => a.status === "auto" && !/^(human|import:)/.test(a.made_by);  // a model's box nobody checked yet

export const hidden = a => byModel(a) && a.score < threshold();  // a person's boxes and checked ones never hide
