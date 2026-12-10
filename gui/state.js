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
  collection: "", cfg: null, about: null, queue: [], filter: "all", search: "", sort: null,  // server config, image list, its filters and sort
  rec: null, img: null, sel: -1, list: null, history: false,     // open image, its picture, selected box, open box list / history
  undo: [], redo: [], edits: 0,                                  // edit history of the open image, edit counter for saves
  tool: "select", view: { k: 1, x: 0, y: 0 }, drag: null,        // canvas tool, zoom and pan, drag in progress
  showScores: true, showRejected: false,                         // view choices (kept, see below)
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
