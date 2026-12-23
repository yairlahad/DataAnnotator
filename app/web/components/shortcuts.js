// Keyboard shortcuts: which key runs which action. Changed in the Shortcuts panel, kept in this browser.
import { closeModal, isOpen as modalOpen, openModal } from "./modal.js";
import { $ } from "../lib/state.js";
import { actions, table } from "../lib/ui.js";

const STORE = "dataannotator.keys";
const FIXED = [  // shown in the panel, not changeable
  ["Boxes", "Set the selected box's class", "1 - 9"],
  ["Boxes", "Stop drawing, close this panel", "esc"],
  ["Boxes", "Resize / move a box", "drag edge or corner / inside"],
  ["Boxes", "Zoom to a box", "double-click"],
  ["View", "Zoom / pan", "wheel / drag empty space"],
];
let bound = {}, keys = {}, capturing = null;  // the actions keys run, their keys, the action whose key is being changed

export function keyName(e) {
  // The key of an event as stored, e.g. "a", "ctrl+z", "shift+arrowleft"; null for a lone modifier.
  const k = e.key.toLowerCase();
  if (["control", "shift", "alt", "meta"].includes(k)) return null;
  const typed = e.key.length === 1;  // a typed character already says whether shift was down ("?" vs "/")
  return [e.ctrlKey && "ctrl", e.altKey && "alt", e.shiftKey && !typed && "shift", k === " " ? "space" : k].filter(Boolean).join("+");
}

export function useActions(list) {
  // The actions keys can run ({id: {group, label, key, run}}), with the keys saved in this browser over their defaults.
  bound = list;
  const saved = JSON.parse(localStorage.getItem(STORE) || "{}");
  keys = Object.fromEntries(Object.entries(list).map(([id, a]) => [id, saved[id] || a.key]));
}

export function actionFor(e) {
  // The action bound to this key press, or undefined.
  const k = keyName(e);
  return Object.keys(keys).find(id => keys[id] === k);
}

export const isOpen = () => modalOpen("shortcuts");

export function openPanel() {
  // Show the Shortcuts panel; closing it drops a key change half made.
  capturing = null;
  openModal("shortcuts", () => { capturing = null; });
  renderPanel();
}

const closePanel = () => closeModal("shortcuts");

export function panelKey(e) {
  // A key press while the panel is open: the new key for the action being changed, or Esc to cancel / close.
  e.preventDefault();
  const k = keyName(e);
  if (!k) return;
  if (k === "escape") { if (capturing) { capturing = null; renderPanel(); } else closePanel(); return; }
  if (!capturing) return;
  const other = Object.keys(keys).find(id => keys[id] === k && id !== capturing);
  if (other) keys[other] = keys[capturing];  // the key was taken: the two actions swap keys
  keys[capturing] = k;
  capturing = null;
  localStorage.setItem(STORE, JSON.stringify(keys));
  renderPanel();
}

const SHOWN = { arrowleft: "←", arrowright: "→", arrowup: "↑", arrowdown: "↓", delete: "Del", escape: "Esc" };  // how a key is written
const shown = p => SHOWN[p] || (p.length === 1 ? p.toUpperCase() : p[0].toUpperCase() + p.slice(1));
const kbd = k => k.split("+").map(p => `<kbd>${shown(p)}</kbd>`).join(" ");

function renderPanel() {
  // The panel: every action with its key (click to change), the fixed ones, and a reset.
  const rows = Object.entries(bound).map(([id, a]) => [a.group, a.label,
    `<button class="key ${capturing === id ? "wait" : ""}" data-action="key" data-id="${id}">${capturing === id ? "press a key…" : kbd(keys[id])}</button>`]);
  const fixed = FIXED.map(([g, label, k]) => [g, label, `<span class="muted">${k}</span>`]);
  const groups = [...new Set(rows.map(r => r[0]))];
  $("shortcutsCard").innerHTML = `<h2>Shortcuts</h2>` +
    groups.map(g => `<h4>${g}</h4>${table(null, [...rows, ...fixed].filter(r => r[0] === g).map(([, label, key]) => [label, key]))}`).join("") +
    `<div class="foot"><span class="muted">Click a key, then press the new one. Esc cancels.</span>
       <button class="secondary" data-action="reset">Reset to defaults</button></div>`;
}

export function bindPanel() {
  // Clicks in the panel: pick a key to change, or reset (closing is the dialog's own, see modal.js).
  actions($("shortcuts"), {
    reset: () => { localStorage.removeItem(STORE); useActions(bound); renderPanel(); },
    key: el => { capturing = el.dataset.id; renderPanel(); },
  });
}
