// Shared page state, the box colours, the view choices kept in this browser across reloads, and the small helpers
// both pages use (server calls, option buttons).

export const $ = id => document.getElementById(id);

export async function request(path, { method = "GET", json } = {}) {
  // JSON from the server's API (path under /api); json, if given, is sent as the body. An error carries the server's message.
  const opts = json === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(json) };
  const r = await fetch("/api" + path, opts);
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new Error((body && body.detail) || r.statusText);
  return body;
}

const asked = {};  // kind of request -> how many were made, so only the newest one's answer is used

export function newest(kind) {
  // A check for a request of this kind about to be made: true only while no newer one of the kind was made since, so
  // a slow answer (e.g. a collection on an unreachable share) never shows over a newer one the person asked for.
  const n = asked[kind] = (asked[kind] || 0) + 1;
  return () => asked[kind] === n;
}

export function radios(legend, name, options, checked) {
  // A group of option buttons. An option is a value shown as it is, or [value, label], or [value, label, true] for
  // one that is coming later (shown, not choosable).
  return `<fieldset><legend>${legend}</legend>${options.map(o => {
    const [value, label, later] = Array.isArray(o) ? o : [o, o];
    return `<label class="radio${later ? " muted" : ""}"${later ? ` title="Coming later"` : ""}><input type="radio" name="${name}"
      value="${value}"${value === checked ? " checked" : ""}${later ? " disabled" : ""}> ${label}</label>`;
  }).join("")}</fieldset>`;
}

export const STATUS = { auto: "#d9d9d9", edited: "#fa8c16", accepted: "#52c41a", rejected: "#ff4d4f" };  // box colour by review state

export const S = {
  collection: "", cfg: null, queue: [], sameParts: new Set(), filter: "active", search: "", sort: null,  // server config, image list, its filters and sort
  rec: null, img: null, sel: -1, list: null, history: false,     // open image, its picture, selected box, open box list / history
  undo: [], redo: [], edits: 0,                                  // edit history of the open image, edit counter for saves
  tool: "select", view: { k: 1, x: 0, y: 0 }, drag: null,        // canvas tool, zoom and pan, drag in progress
  showScores: true, showRejected: false,                         // view choices (kept, see below)
  locked: "",                                                    // why editing is paused (a step such as export runs), or ""
};

const PREFS = "dataannotator.prefs";

export function loadPrefs() {
  // The view choices saved in this browser.
  Object.assign(S, JSON.parse(localStorage.getItem(PREFS) || "{}"));
}

export function keepPrefs() {
  // Save the view choices in this browser.
  localStorage.setItem(PREFS, JSON.stringify({ showScores: S.showScores, showRejected: S.showRejected }));
}

export function editable() {
  // True when the collection can be changed now; else says why on screen (a step such as export is running).
  if (S.locked) $("locked").animate([{ opacity: .3 }, { opacity: 1 }], 400);
  return !S.locked;
}

export function lock(why) {
  // Pause editing while a step runs (why: shown in the header), or allow it again with "".
  S.locked = why;
  $("locked").textContent = why;
  document.body.classList.toggle("locked", !!why);
}

const HOW = { first: "Exported", new: "Exported to a new folder", replace: "Replaced" };  // export history words

const RECENT_EXPORTS = 3;  // exports listed in the menu and hovers, newest last

export function exportLines(exports) {
  // A collection's last few exports in words, one per line, e.g. "Replaced by yair, 21 Dec 2026, 11:36", after how
  // many earlier ones are not listed.
  const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  const older = exports.length - RECENT_EXPORTS;
  const lines = exports.slice(-RECENT_EXPORTS).map(h => `${HOW[h.how] || h.how} by ${h.by}, ${when(h.at)}`);
  return older > 0 ? [`… ${older} earlier`, ...lines] : lines;
}
