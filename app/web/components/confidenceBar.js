// The open image's confidence bar: drag it to show the model's boxes from that score up. The model drew them all once, so
// it only shows and hides; Complete approves those shown. The value picked is kept with the image,
// and the next images start at it.
import { $, S } from "../lib/state.js";
import { byModel, hidden, pick, threshold } from "../lib/threshold.js";
import { loadQueue } from "../api/collection.js";
import { render } from "../editor/canvas.js";
import { change } from "../editor/edit.js";
import { renderCurrent } from "./current.js";

export function renderBar() {
  // The bar at the image's threshold, with how many of the unchecked model boxes it shows; off when there are none.
  const boxes = S.rec.annotations.filter(byModel), bar = $("confidence");
  bar.min = S.cfg.lowest;
  bar.value = threshold();
  bar.disabled = !boxes.length || S.rec.status === "deleted" || !!S.locked;
  if (bar.disabled) bar.blur();  // else it would keep the keys
  $("confidenceValue").textContent = threshold().toFixed(2);
  $("confidenceCount").textContent = boxes.length ? `${boxes.filter(a => !hidden(a)).length} / ${boxes.length}` : "";
}

function preview(value) {
  // Show the boxes from value up while the bar is dragged; nothing is saved yet.
  S.preview = value;
  if (S.sel >= 0 && hidden(S.rec.annotations[S.sel])) S.sel = -1;
  render();
  renderCurrent();
}

const hundredths = score => Math.floor(score * 100 + 1e-9);  // the highest bar value (x100) that still shows this score

function nextChange(up) {
  // The nearest bar value, up or down, that hides or shows at least one box; the value now when there is none.
  const boxes = S.rec.annotations.filter(byModel), at = shown => boxes.filter(a => hidden(a) !== shown).map(a => hundredths(a.score));
  const to = up ? Math.min(...at(true)) + 1 : Math.max(...at(false));
  return Number.isFinite(to) ? Math.min(to / 100, 1) : threshold();
}

async function commit() {
  // Save the value previewed, if it changed; the other images' counts follow it.
  const value = S.preview;
  S.preview = null;
  if (value === null || value === threshold()) return;
  await change(() => pick(value));
  loadQueue();
}

function onKey(e) {
  // While the bar is in use the arrows jump to the next value that changes the boxes; any other key gives them back
  // to the images and runs its own shortcut.
  if (["Control", "Shift", "Alt", "Meta"].includes(e.key)) return;
  if (!e.key.startsWith("Arrow")) { e.target.blur(); return; }
  e.preventDefault();
  e.stopPropagation();
  preview(nextChange(e.key === "ArrowRight" || e.key === "ArrowUp"));
}

export function bindBar() {
  // Dragging or an arrow shows the boxes at once; letting go saves the value.
  const bar = $("confidence");
  bar.oninput = () => preview(+bar.value);
  bar.onkeydown = onKey;
  bar.onchange = bar.onkeyup = bar.onblur = commit;
}
