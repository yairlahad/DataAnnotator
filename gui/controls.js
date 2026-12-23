// What keys and buttons do: the actions, and the buttons of the top bar, tool bar and image panel.
import { dialog } from "./dialog.js";
import { $, S, editable, keepPrefs } from "./state.js";
import { api, loadQueue, open, restoreImage, save } from "./api.js";
import { fit, render } from "./canvas.js";
import { complete, nudge, redo, selectNext, setLabel, setStatus, setTool, undo } from "./edit.js";
import { actionFor, bindPanel, isOpen, openPanel, panelKey, useActions } from "./shortcuts.js";
import { closeCollection, collectionOpen, shownImages } from "./panels.js";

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
  if (S.rec.status === "deleted" || !editable()) return;
  const name = S.rec.path.split("/").pop();
  if (!await dialog({ title: `Delete ${name}?`, text: "It leaves review and export. The Deleted tab lists it, to restore it.", ok: "Delete", danger: true })) return;
  const next = neighbour(1) || neighbour(-1);
  await api(`/images/${S.rec.id}`, { method: "DELETE" });
  await loadQueue();
  if (next) open(next);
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
  save: act("Images", "Save", "ctrl+s", () => save()),
  complete: act("Images", "Complete image", "a", unlessDeleted(complete)),
  deleteImage: act("Images", "Delete image", "shift+delete", deleteImage),
  undo: act("View", "Undo", "ctrl+z", undo),
  redo: act("View", "Redo", "ctrl+y", redo),
  draw: act("Boxes", "Draw box", "n", () => setTool("draw")),
  select: act("Boxes", "Select tool", "v", () => setTool("select")),
  nextBox: act("Boxes", "Next box (lowest confidence first)", "tab", selectNext),
  approve: act("Boxes", "Approve box", "e", onSelected(() => setStatus(S.sel, "accepted"))),
  remove: act("Boxes", "Remove box", "delete", onSelected(() => { setStatus(S.sel, "rejected"); S.sel = -1; })),
  left: act("Images", "Previous image / move box left", "arrowleft",
            () => S.sel >= 0 ? nudge("left", 1) : step(-1)),
  right: act("Images", "Next image / move box right", "arrowright",
             () => S.sel >= 0 ? nudge("right", 1) : step(1)),
  up: move("up", 1, "arrowup"), down: move("down", 1, "arrowdown"),
  left10: move("left", 10, "shift+arrowleft"), right10: move("right", 10, "shift+arrowright"),
  up10: move("up", 10, "shift+arrowup"), down10: move("down", 10, "shift+arrowdown"),
  fit: act("View", "Fit image", "r", () => { fit(); render(); }),
  scores: act("View", "Show / hide confidence", "c", () => toggle("showScores")),
  removed: act("View", "Show / hide removed boxes", "h", () => toggle("showRejected")),
  shortcuts: act("View", "This panel", "?", openPanel),
};

function onKey(e) {
  // A key press: to an open menu (Shortcuts, collection), else the action bound to it (or 1-9 / Esc).
  if (isOpen()) { panelKey(e); return; }
  if (collectionOpen()) { if (e.key === "Escape") closeCollection(); return; }
  if (!S.rec || e.target.tagName === "INPUT") return;
  const id = actionFor(e);
  if (id) { e.preventDefault(); ACTIONS[id].run(); }
  else if (/^[1-9]$/.test(e.key) && S.sel >= 0) setLabel(+e.key);
  else if (e.key === "Escape") { setTool("select"); S.drag = null; S.sel = -1; render(); }  // no box selected: arrows move between images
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
    else if (e.target.id === "restoreImage") restoreImage(S.rec.id);
  });
  $("help").onclick = openPanel;
  $("prev").onclick = () => step(-1);
  $("next").onclick = () => step(1);
  $("first").onclick = () => goto(1);
  $("last").onclick = () => goto(shownImages().length);
  $("slider").oninput = e => goto(+e.target.value);
  $("frame").onchange = e => goto(+e.target.value);
}
