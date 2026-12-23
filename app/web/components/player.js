// The top bar's image player: first / previous / number / next / last and the slider, over the images the table shows.
import { $, S } from "../lib/state.js";
import { open } from "../api/collection.js";
import { neighbour, shownImages } from "./imageTable.js";

export function renderPlayer() {
  // The open image's number and the slider, among the images shown.
  const shown = shownImages(), n = shown.length, i = shown.findIndex(q => q.id === S.rec.id) + 1;
  $("slider").max = n; $("slider").value = i;
  if (document.activeElement !== $("frame")) $("frame").value = i;
  $("fname").textContent = `${i} / ${n}`;
}

export function step(delta) {
  // Open the next (1) or previous (-1) image.
  const id = neighbour(delta);
  if (id) open(id);
}

function goto(n) {
  // Open image number n of the table as shown, 1-based.
  const shown = shownImages(), q = shown[Math.min(Math.max(n, 1), shown.length) - 1];
  if (q) open(q.id);
}

export function bindPlayer() {
  // The player's buttons, slider and number box.
  $("prev").onclick = () => step(-1);
  $("next").onclick = () => step(1);
  $("first").onclick = () => goto(1);
  $("last").onclick = () => goto(shownImages().length);
  $("slider").oninput = e => goto(+e.target.value);
  $("frame").onchange = e => goto(+e.target.value);
}
