// The open image's panel: its name, doubt (or why it was deleted) and status, its boxes counted by review state (click
// one for the list), Delete / Complete (Restore when deleted), and its history.
import { $, S, STATUS, editable } from "../lib/state.js";
import { actions, esc } from "../lib/ui.js";
import { dialog } from "./dialog.js";
import { hidden } from "../lib/threshold.js";
import { shortName, stem } from "../lib/names.js";
import { TIPS } from "./tips.js";
import { api, loadQueue, open, restoreImage } from "../api/collection.js";
import { fit, render, zoomTo } from "../editor/canvas.js";
import { complete, restore } from "../editor/edit.js";
import { recordingLabel, recordings } from "./recordingPick.js";
import { doubtCell, findRow, neighbour, reasonCell } from "./imageTable.js";

const COUNTS = {  // box review state -> name on the panel, and what it means
  auto: ["Unchecked", "Boxes that nobody has looked at yet."],
  edited: ["Adjusted", "Boxes a person modified, not approved yet."],
  accepted: ["Approved", "Boxes a person confirmed (E per box / Complete for the image)."],
  rejected: ["Removed", "Boxes a person marked wrong."],
};

export function renderCurrent() {
  // Draw the panel for the open image.
  const r = S.rec, q = S.queue.find(x => x.id === r.id) || {}, count = st => r.annotations.filter(a => a.status === st && !hidden(a)).length;
  const name = r.path.split("/").pop(), deleted = r.status === "deleted";
  $("current").innerHTML = `
    <div class="title"><span class="link name" data-action="find" title="${esc(stem(name))}">${esc(shortName(name))}</span>
      ${deleted ? `<span class="doubt">${reasonCell(q)}</span>` : `<span class="doubt" data-tip="Doubt: ${TIPS.doubt}">${doubtCell(q.doubt)}</span>`}
      <span class="state ${q.state}" data-tip="${TIPS.status}">${q.state || ""}</span></div>
    ${q.recording && recordings().length > 1 ? `<div class="muted small" title="${esc(q.recording)}">${esc(recordingLabel(q.recording))}</div>` : ""}
    <div class="counts">${Object.entries(COUNTS).map(([st, [label, tip]]) =>
      `<div class="count ${S.list === st ? "on" : ""}" data-action="count" data-st="${st}" data-tip="${tip}">
         <b style="color:${STATUS[st]}">${count(st)}</b><span>${label}</span></div>`).join("")}</div>
    ${S.list ? boxList(S.list) : ""}
    <div class="meta">${deleted
      ? `<button class="secondary compact edit" data-action="restoreImage" title="Back in review, as it was">Restore</button>`
      : `<button class="secondary compact danger edit" data-action="delete" title="Take the image out of review and export (Shift+Delete); it can be restored">Delete</button>
         <button class="primary compact edit" data-action="complete" title="Approve the unchecked and adjusted boxes and mark the image done (A)">Complete</button>`}
      <a class="link" data-action="history">History (${r.history.length}) ${S.history ? "&#9652;" : "&#9662;"}</a></div>
    ${S.history ? historyList(r.history) : ""}`;
}

function historyList(history) {
  // Who worked on the image and when, newest first: one line per person per day, and whole-image events.
  if (!history.length) return `<div class="boxlist muted">Nobody has changed this image yet.</div>`;
  const day = d => new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return `<div class="boxlist">${[...history].reverse().map(h => `<div class="histrow">
      <span>${esc(h.by)}</span><span class="muted">${day(h.day)}</span>
      <span>${h.event ? eventText(h) : `${h.boxes} box${h.boxes === 1 ? "" : "es"}${h.completed ? ", completed" : ""}`}</span></div>`).join("")}</div>`;
}

function eventText(h) {
  // A whole-image event in short, its details in the tooltip ("dropped: blurry (sharpness ...)" -> "dropped: blurry");
  // a near-copy's "frame N" (or image name) links to the image it copies.
  const short = esc(h.event.replace(/ \(.*\)$/, "").replace("near-copy", "copy"));
  const text = h.copy_of ? short.replace(/(copy of )(.+)$/, (m, of, what) =>
    `${of}<a class="link" data-action="open" data-id="${h.copy_of}" title="Open that image">${what}</a>`) : short;
  return `<span class="event" title="${esc(h.event)}">${text}</span>`;
}

function boxList(status) {
  // The open image's boxes in one review state: click a row to zoom to it; removed boxes can be restored.
  const rows = S.rec.annotations.map((a, i) => [a, i]).filter(([a]) => a.status === status && !hidden(a));
  if (!rows.length) return `<div class="boxlist muted">No ${COUNTS[status][0].toLowerCase()} boxes.</div>`;
  return `<div class="boxlist">${rows.map(([a, i]) => `<div class="boxrow ${i === S.sel ? "sel" : ""}" data-action="box" data-i="${i}">
      <span>#${i + 1}</span><span>${a.score < 1 ? a.score.toFixed(2) : ""}</span>
      <span class="muted">${a.changed_by ? `${esc(a.changed_by)}, ${new Date(a.changed_at).toLocaleTimeString()}` : ""}</span>
      ${status === "rejected" ? `<button class="secondary tiny" data-action="restoreBox" data-i="${i}">Restore</button>` : ""}</div>`).join("")}</div>`;
}

function wholeImage() {
  // No box selected, the whole image in view.
  S.sel = -1;
  fit();
  render();
}

function toggleList(status) {
  // Open a counter's box list, or close it and go back to the whole image.
  S.list = S.list === status ? null : status;
  if (!S.list) wholeImage();
  renderCurrent();
}

function pickBox(i) {
  // Zoom to a listed box; clicking it again goes back to the whole image.
  if (S.sel === i) wholeImage();
  else { S.sel = i; zoomTo(S.rec.annotations[i].shape); render(); }
  renderCurrent();
}

export async function deleteImage() {
  // Take the open image out of review and export after asking, then open its neighbour in the table.
  if (S.rec.status === "deleted" || !editable()) return;
  const name = S.rec.path.split("/").pop();
  if (!await dialog({ title: `Delete ${name}?`, text: "It leaves review and export. The Deleted tab lists it, to restore it.", ok: "Delete", danger: true })) return;
  const next = neighbour(1) || neighbour(-1);
  await api(`/images/${S.rec.id}`, { method: "DELETE" });
  await loadQueue();
  if (next) open(next);
}

export function bindCurrent() {
  // Clicks in the panel.
  actions($("current"), {
    find: findRow,
    open: el => open(el.dataset.id),
    history: () => { S.history = !S.history; renderCurrent(); },
    count: el => toggleList(el.dataset.st),
    box: el => pickBox(+el.dataset.i),
    restoreBox: el => { restore(+el.dataset.i); wholeImage(); },
    delete: deleteImage,
    complete,
    restoreImage: () => restoreImage(S.rec.id),
  });
}
