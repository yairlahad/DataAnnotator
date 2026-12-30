// The image and its boxes on the canvas: zoom and pan, drawing, and what is under the mouse.
import { $, S, STATUS } from "../lib/state.js";
import { hidden } from "../lib/threshold.js";
import { renderBar } from "../components/confidenceBar.js";
import { renderPlayer } from "../components/player.js";

export const canvas = $("view");
const ctx = canvas.getContext("2d");
const HANDLE = 7;  // handle size, screen pixels
const GRAB = 6;    // how near an edge of the selected box the mouse grabs it, screen pixels

export const toImg = (sx, sy) => [(sx - S.view.x) / S.view.k, (sy - S.view.y) / S.view.k];
const toScr = (ix, iy) => [ix * S.view.k + S.view.x, iy * S.view.k + S.view.y];
export const norm = (x0, y0, x1, y1) => ({ x: Math.min(x0, x1), y: Math.min(y0, y1), w: Math.abs(x1 - x0), h: Math.abs(y1 - y0), kind: "box" });
const handles = (x, y, w, h) => [[x, y], [x + w / 2, y], [x + w, y], [x + w, y + h / 2],
                                 [x + w, y + h], [x + w / 2, y + h], [x, y + h], [x, y + h / 2]];

export function fit() {
  // Whole image in the window, with a margin.
  const k = 0.95 * Math.min(canvas.width / S.rec.width, canvas.height / S.rec.height);
  S.view = { k, x: (canvas.width - S.rec.width * k) / 2, y: (canvas.height - S.rec.height * k) / 2 };
}

export function zoomTo(b) {
  // The box in the middle of the window with room around it.
  const k = Math.min(canvas.width / (b.w * 5), canvas.height / (b.h * 5), 10);
  S.view = { k, x: canvas.width / 2 - (b.x + b.w / 2) * k, y: canvas.height / 2 - (b.y + b.h / 2) * k };
}

export function resizeCanvas() {
  // Canvas pixels follow the window.
  canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight;
  if (S.rec) { fit(); render(); }
}

export function visible() {
  // Indexes of the boxes shown: those the confidence bar does not hide, removed ones only when asked.
  const shown = a => !hidden(a) && (S.showRejected || a.status !== "rejected");
  return S.rec.annotations.map((a, i) => i).filter(i => shown(S.rec.annotations[i]));
}

export function byScore() {
  // Shown boxes, lowest score first: the ones most likely wrong.
  return visible().sort((i, j) => S.rec.annotations[i].score - S.rec.annotations[j].score);
}

export function render() {
  // Image, boxes, the box being drawn, the image number in the top bar and the confidence bar.
  if (!S.rec || !S.img || !S.img.complete) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.setTransform(S.view.k, 0, 0, S.view.k, S.view.x, S.view.y);
  ctx.imageSmoothingEnabled = S.view.k < 2;
  ctx.drawImage(S.img, 0, 0);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  for (const i of visible()) if (i !== S.sel) drawBox(S.rec.annotations[i], false);
  if (S.sel >= 0) drawBox(S.rec.annotations[S.sel], true);
  if (S.drag && S.drag.mode === "new") drawBox({ shape: S.drag.box, status: "edited", score: 1 }, true);
  renderPlayer();
  renderBar();
}

function drawBox(a, selected) {
  // One box: outline in its review colour, light fill, its confidence when shown; the selected one with handles.
  const [x, y] = toScr(a.shape.x, a.shape.y), w = a.shape.w * S.view.k, h = a.shape.h * S.view.k, c = STATUS[a.status];
  ctx.globalAlpha = selected ? 0.3 : 0.1;
  ctx.fillStyle = c;
  ctx.fillRect(x, y, w, h);
  ctx.globalAlpha = 1;
  ctx.strokeStyle = c;
  ctx.lineWidth = selected ? 2.5 : 1.5;
  ctx.setLineDash(a.status === "rejected" ? [5, 4] : []);
  ctx.strokeRect(x, y, w, h);
  ctx.setLineDash([]);
  if (S.showScores && a.score < 1) tag(a.score.toFixed(2), x, y, c);
  if (!selected) return;
  ctx.fillStyle = "#fff";
  for (const [cx, cy] of handles(x, y, w, h)) {
    ctx.fillRect(cx - HANDLE / 2, cy - HANDLE / 2, HANDLE, HANDLE);
    ctx.strokeRect(cx - HANDLE / 2, cy - HANDLE / 2, HANDLE, HANDLE);
  }
}

function tag(text, x, y, color) {
  // A small label above a box: white on dark so it reads on bright orchards, with a stripe in the box's colour.
  ctx.font = "600 11px -apple-system, Segoe UI, sans-serif";
  const w = ctx.measureText(text).width + 10;
  ctx.fillStyle = "rgba(20, 20, 20, 0.8)";
  ctx.fillRect(x, y - 16, w, 16);
  ctx.fillStyle = color;
  ctx.fillRect(x, y - 16, 3, 16);
  ctx.fillStyle = "#fff";
  ctx.fillText(text, x + 6, y - 4);
}

export function edgesAt(sx, sy) {
  // Which edges of the selected box the mouse is on ({l, r, t, b}), or null: corners grab two edges.
  if (S.sel < 0) return null;
  const s = S.rec.annotations[S.sel].shape, [x, y] = toScr(s.x, s.y), w = s.w * S.view.k, h = s.h * S.view.k;
  const inX = sx > x - GRAB && sx < x + w + GRAB, inY = sy > y - GRAB && sy < y + h + GRAB;
  const e = { l: inY && Math.abs(sx - x) <= GRAB, r: inY && Math.abs(sx - x - w) <= GRAB,
              t: inX && Math.abs(sy - y) <= GRAB, b: inX && Math.abs(sy - y - h) <= GRAB };
  return e.l || e.r || e.t || e.b ? e : null;
}

export function boxAt(sx, sy) {
  // Index of the smallest shown box under the mouse, or -1.
  const [ix, iy] = toImg(sx, sy), a = S.rec.annotations;
  const inside = visible().filter(i => { const b = a[i].shape; return ix >= b.x && ix <= b.x + b.w && iy >= b.y && iy <= b.y + b.h; });
  inside.sort((i, j) => a[i].shape.w * a[i].shape.h - a[j].shape.w * a[j].shape.h);
  return inside.length ? inside[0] : -1;
}

export function cursorFor(e, overBox) {
  // The mouse cursor that says what a drag will do.
  if (S.tool === "draw") return "crosshair";
  if (!e) return overBox ? "move" : "default";
  if ((e.l && e.t) || (e.r && e.b)) return "nwse-resize";
  if ((e.r && e.t) || (e.l && e.b)) return "nesw-resize";
  return e.l || e.r ? "ew-resize" : "ns-resize";
}
