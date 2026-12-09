// Shared page state, the box colours, and the view choices kept in this browser across reloads.

export const $ = id => document.getElementById(id);

export const STATUS = { auto: "#d9d9d9", edited: "#fa8c16", accepted: "#52c41a", rejected: "#ff4d4f" };  // box colour by review state

export const S = {
  cfg: null, queue: [], filter: "all", search: "", sort: null,  // server config, image list, its filters and sort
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
