// What keys and tool bar buttons do: the actions the keys run (changeable in the Shortcuts panel).
import { $, S, keepPrefs } from "../lib/state.js";
import { save } from "../api/collection.js";
import { fit, render } from "./canvas.js";
import { complete, nudge, redo, selectNext, setLabel, setStatus, setTool, undo } from "./edit.js";
import { actionFor, bindPanel, isOpen, openPanel, panelKey, useActions } from "../components/shortcuts.js";
import { closeCollection, collectionOpen } from "../components/collectionMenu.js";
import { step } from "../components/player.js";
import { deleteImage } from "../components/current.js";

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
  if (!S.rec || (e.target.tagName === "INPUT" && e.target.id !== "confidence")) return;  // typing; the confidence bar takes only the arrows
  const id = actionFor(e);
  if (id) { e.preventDefault(); ACTIONS[id].run(); }
  else if (/^[1-9]$/.test(e.key) && S.sel >= 0) setLabel(+e.key);
  else if (e.key === "Escape") { setTool("select"); S.drag = null; S.sel = -1; render(); }  // no box selected: arrows move between images
}

export function bindControls() {
  // Keys and tool bar buttons; a clicked button drops focus so Enter / Space go to the shortcuts, not to it.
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
  $("help").onclick = openPanel;
}
