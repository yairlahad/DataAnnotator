// Changing boxes: draw, move, resize, approve, remove, restore, undo / redo. Every change is saved at once.
import { $, S, editable } from "../lib/state.js";
import { hidden, pick, threshold } from "../lib/threshold.js";
import { save } from "../api/collection.js";
import { boxAt, byScore, canvas, cursorFor, edgesAt, norm, render, toImg, zoomTo } from "./canvas.js";

const MIN_DRAG = 4;  // a shorter drag is a click, screen pixels

function version() {
  // The image as undo goes back to it: its boxes and its threshold.
  S.preview = null;
  return JSON.stringify({ annotations: S.rec.annotations, threshold: threshold() });
}

function remember(before) {
  // Keep the version before an edit for undo; a new edit drops what could be redone.
  S.undo.push(before);
  S.redo = [];
}

export function change(fn) {
  // Apply an edit, keeping the previous version for undo, then save; nothing while editing is paused.
  if (!editable()) return;
  remember(version());
  reopen();
  fn();
  return save();
}

function reopen() {
  // A change to a done image puts it back in review, until Complete marks it done again.
  if (S.rec.status === "done") S.rec.status = "todo";
}

function swap(from, to) {
  // Undo or redo: go to the last version on `from`, keeping the current one on `to`.
  if (!from.length || !editable()) return;
  to.push(version());
  const back = JSON.parse(from.pop());
  S.rec.annotations = back.annotations;
  if (back.threshold !== threshold()) pick(back.threshold);
  S.sel = -1;
  save();
}

export const undo = () => swap(S.undo, S.redo);
export const redo = () => swap(S.redo, S.undo);

export function setStatus(i, status) {
  // A box's review state, set by a person.
  return change(() => { S.rec.annotations[i].status = status; });
}

export function restore(i) {
  // A removed box back in review: a model box is unchecked again, a person's box, or one the confidence bar would
  // hide, is back as adjusted.
  const a = S.rec.annotations[i];
  change(() => { a.status = a.made_by.startsWith("human") || a.score < threshold() ? "edited" : "auto"; });
}

export function complete() {
  // Finish the image: approve the shown boxes still unchecked or adjusted and mark it done (who adjusted a box stays on it).
  // Stays on it; moving on is up to you.
  change(() => {
    S.rec.annotations.forEach(a => { if ((a.status === "auto" && !hidden(a)) || a.status === "edited") a.status = "accepted"; });
    S.rec.status = "done";
  });
}

export function nudge(dir, px) {
  // Move the selected box by px image pixels.
  const [dx, dy] = { left: [-px, 0], right: [px, 0], up: [0, -px], down: [0, px] }[dir];
  change(() => { const s = S.rec.annotations[S.sel].shape; s.x += dx; s.y += dy; });
}

export function setLabel(n) {
  // The selected box's class: the n-th of the config (1-based).
  const label = S.cfg.classes[n - 1];
  if (label) change(() => { S.rec.annotations[S.sel].label = label; });
}

export function setTool(tool) {
  // Select / move, or draw new boxes.
  S.tool = tool;
  document.querySelectorAll(".tool[data-tool]").forEach(b => b.classList.toggle("on", b.dataset.tool === tool));
  canvas.style.cursor = tool === "draw" ? "crosshair" : "default";
}

export function selectNext() {
  // The next box by score, zoomed.
  const order = byScore();
  if (!order.length) return;
  S.sel = order[(order.indexOf(S.sel) + 1) % order.length];
  zoomTo(S.rec.annotations[S.sel].shape);
  render();
}

function resized(start, e, dx, dy) {
  // The box with the grabbed edges moved by (dx, dy) image pixels; flipping past the other edge is allowed.
  const x0 = start.x + (e.l ? dx : 0), x1 = start.x + start.w + (e.r ? dx : 0);
  const y0 = start.y + (e.t ? dy : 0), y1 = start.y + start.h + (e.b ? dy : 0);
  return norm(x0, y0, x1, y1);
}

function onDown(e) {
  // Start a drag: draw a box, grab an edge or a box, or pan on empty space / with the right button.
  if (!S.rec) return;
  const [ix, iy] = toImg(e.offsetX, e.offsetY), at = { sx: e.offsetX, sy: e.offsetY, cx: e.clientX, cy: e.clientY };
  const pan = { mode: "pan", ...at, view: { ...S.view } };
  if (e.button !== 0) { S.drag = pan; return; }
  if (S.tool === "draw" && !editable()) { S.drag = pan; return; }
  if (S.tool === "draw") { S.drag = { mode: "new", ...at, ix, iy, box: norm(ix, iy, ix, iy) }; return; }
  const edges = edgesAt(e.offsetX, e.offsetY), i = edges ? S.sel : boxAt(e.offsetX, e.offsetY);
  if (i < 0) { S.sel = -1; S.drag = pan; render(); return; }
  S.sel = i;
  if (!editable()) { S.drag = pan; render(); return; }  // paused: select to look, not move
  S.drag = { mode: edges ? "resize" : "move", edges, ...at, ix, iy,
             start: { ...S.rec.annotations[i].shape }, before: version() };
  render();
}

function onMove(e) {
  // Follow the drag, or show what a drag would do with the cursor.
  if (!S.rec) return;
  const [ix, iy] = toImg(e.offsetX, e.offsetY), d = S.drag, a = S.rec.annotations;
  $("coords").textContent = `${ix.toFixed(0)}, ${iy.toFixed(0)}`;
  if (!d) { canvas.style.cursor = cursorFor(edgesAt(e.offsetX, e.offsetY), boxAt(e.offsetX, e.offsetY) >= 0); return; }
  if (d.mode === "pan") S.view = { ...d.view, x: d.view.x + e.offsetX - d.sx, y: d.view.y + e.offsetY - d.sy };
  else if (d.mode === "new") d.box = norm(d.ix, d.iy, ix, iy);
  else if (d.mode === "move") a[S.sel].shape = { ...d.start, x: d.start.x + ix - d.ix, y: d.start.y + iy - d.iy };
  else a[S.sel].shape = resized(d.start, d.edges, ix - d.ix, iy - d.iy);
  render();
}

function onUp(e) {
  // End the drag: a drawn box is added (adjusted, selected, ready to adjust), a moved or resized one is saved.
  const d = S.drag;
  S.drag = null;
  if (!d || d.mode === "pan") return;
  const moved = Math.hypot(e.clientX - d.cx, e.clientY - d.cy) >= MIN_DRAG;  // client: the mouse may be off the canvas
  if (d.mode === "new" && moved) {
    change(() => {
      S.rec.annotations.push({ label: S.cfg.classes[0], shape: d.box, score: 1, made_by: `human:${S.cfg.user}`,
                               status: "edited", changed_by: "", changed_at: "" });
      S.sel = S.rec.annotations.length - 1;
    });
    setTool("select");
  } else if (d.mode !== "new" && moved) { remember(d.before); reopen(); save(); }
  else render();
}

function onWheel(e) {
  // Zoom around the mouse.
  e.preventDefault();
  const k = Math.min(Math.max(S.view.k * Math.exp(-e.deltaY * 0.0015), 0.05), 40), [ix, iy] = toImg(e.offsetX, e.offsetY);
  S.view = { k, x: e.offsetX - ix * k, y: e.offsetY - iy * k };
  render();
}

function onDoubleClick(e) {
  // Zoom to the box under the mouse.
  const i = boxAt(e.offsetX, e.offsetY);
  if (i >= 0) { S.sel = i; zoomTo(S.rec.annotations[i].shape); render(); }
}

export function bindMouse() {
  // The canvas's mouse handling.
  canvas.addEventListener("mousedown", onDown);
  canvas.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
  canvas.addEventListener("wheel", onWheel, { passive: false });
  canvas.addEventListener("dblclick", onDoubleClick);
  canvas.addEventListener("contextmenu", e => e.preventDefault());
}
