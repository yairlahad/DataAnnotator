// What keys and buttons do: the actions, and the buttons of the top bar, tool bar and image panel.
import { $, S, keepPrefs } from "./state.js";
import { api, loadQueue, open, save } from "./api.js";
import { fit, render } from "./canvas.js";
import { complete, nudge, redo, selectNext, setLabel, setStatus, setTool, undo } from "./edit.js";
import { actionFor, bindPanel, isOpen, openPanel, panelKey, useActions } from "./shortcuts.js";
import { closeProject, projectOpen, shownImages } from "./panels.js";

function neighbour(delta) {
  // Id of the next / previous image in the image table, or undefined at its ends.
  const rows = [...document.querySelectorAll("#images .img")].map(r => r.dataset.id);
  return rows[rows.indexOf(S.rec.id) + delta];
}

function step(delta) {
  // Open the next / previous image.
  const id = neighbour(delta);
  if (id) open(id);
}

function goto(n) {
  // Image number n of the table as filtered, 1-based.
  const shown = shownImages(), q = shown[Math.min(Math.max(n, 1), shown.length) - 1];
  if (q) open(q.id);
}

async function deleteImage() {
  // Take the open image out of review and export after asking, then open its neighbour in the table.
  if (S.rec.status === "deleted") return;
  const name = S.rec.path.split("/").pop();
  if (!confirm(`Delete ${name}? It leaves review and export; the Deleted filter lists it, to restore it.`)) return;
  const next = neighbour(1) || neighbour(-1);
  await api(`/images/${S.rec.id}`, { method: "DELETE" });
  await loadQueue();
  if (next) open(next);
}

async function restoreImage() {
  // Put the open deleted image back in review and stay on it.
  await api(`/images/${S.rec.id}/restore`, { method: "POST" });
  await loadQueue();
  open(S.rec.id);
}

const unlessDeleted = fn => () => { if (S.rec.status !== "deleted") fn(); };  // no completing a deleted image

export function showPrefs() {
  // Tool buttons lit as the view choices are.
  $("scores").classList.toggle("on", S.showScores);
  $("hidden").classList.toggle("on", S.showRejected);
}

function toggle(pref) {
  // Flip a view choice, keep it in this browser, redraw.
  S[pref] = !S[pref];
  keepPrefs();
  showPrefs();
  render();
}

const onSelected = fn => () => { if (S.sel >= 0) fn(); };  // an action on the selected box: nothing when none is
const act = (group, label, key, run) => ({ group, label, key, run });
const move = (dir, px, key) => act("Boxes", `Move box ${dir}${px > 1 ? ` ${px} px` : ""}`, key, onSelected(() => nudge(dir, px)));

const ACTIONS = {  // id -> group in the Shortcuts panel, label, default key, what it does
  prev: act("Images", "Previous image", "d", () => step(-1)),
  next: act("Images", "Next image", "f", () => step(1)),
  save: act("Images", "Save", "ctrl+s", () => save()),
  complete: act("Images", "Complete: approve unchecked and adjusted boxes, mark image done", "a", unlessDeleted(complete)),
  deleteImage: act("Images", "Delete the image from the project", "shift+delete", deleteImage),
  undo: act("Images", "Undo", "ctrl+z", undo),
  redo: act("Images", "Redo", "ctrl+y", redo),
  draw: act("Boxes", "Draw a new box", "n", () => setTool("draw")),
  select: act("Boxes", "Select tool", "v", () => setTool("select")),
  nextBox: act("Boxes", "Zoom to the next box (lowest confidence first)", "tab", selectNext),
  approve: act("Boxes", "Approve the selected box", "e", onSelected(() => setStatus(S.sel, "accepted"))),
  remove: act("Boxes", "Remove the selected box", "delete", onSelected(() => { setStatus(S.sel, "rejected"); S.sel = -1; })),
  left: move("left", 1, "arrowleft"), right: move("right", 1, "arrowright"),
  up: move("up", 1, "arrowup"), down: move("down", 1, "arrowdown"),
  left10: move("left", 10, "shift+arrowleft"), right10: move("right", 10, "shift+arrowright"),
  up10: move("up", 10, "shift+arrowup"), down10: move("down", 10, "shift+arrowdown"),
  fit: act("View", "Fit the whole image", "r", () => { fit(); render(); }),
  scores: act("View", "Show / hide confidence", "c", () => toggle("showScores")),
  removed: act("View", "Show / hide removed boxes", "h", () => toggle("showRejected")),
  shortcuts: act("View", "This panel", "?", openPanel),
};

function onKey(e) {
  // A key press: to an open menu (Shortcuts, project), else the action bound to it (or 1-9 / Esc).
  if (isOpen()) { panelKey(e); return; }
  if (projectOpen()) { if (e.key === "Escape") closeProject(); return; }
  if (!S.rec || e.target.tagName === "INPUT") return;
  const id = actionFor(e);
  if (id) { e.preventDefault(); ACTIONS[id].run(); }
  else if (/^[1-9]$/.test(e.key) && S.sel >= 0) setLabel(+e.key);
  else if (e.key === "Escape") { setTool("select"); S.drag = null; render(); }
}

export function bindControls() {
  // Keys and buttons; a clicked button drops focus so Enter / Space go to the shortcuts, not to it.
  useActions(ACTIONS);
  bindPanel();
  window.addEventListener("keydown", onKey);
  document.addEventListener("mouseup", e => { const b = e.target.closest("button"); if (b) b.blur(); });
  document.querySelectorAll(".tool[data-tool]").forEach(b => b.addEventListener("click", () => setTool(b.dataset.tool)));
  $("fit").onclick = ACTIONS.fit.run;
  $("hidden").onclick = ACTIONS.removed.run;
  $("scores").onclick = ACTIONS.scores.run;
  $("undo").onclick = undo;
  $("redo").onclick = redo;
  $("current").addEventListener("click", e => {
    if (e.target.id === "deleteImage") deleteImage();
    else if (e.target.id === "complete") ACTIONS.complete.run();
    else if (e.target.id === "restoreImage") restoreImage();
  });
  $("help").onclick = openPanel;
  $("prev").onclick = () => step(-1);
  $("next").onclick = () => step(1);
  $("first").onclick = () => goto(1);
  $("last").onclick = () => goto(shownImages().length);
  $("slider").oninput = e => goto(+e.target.value);
  $("frame").onchange = e => goto(+e.target.value);
}
