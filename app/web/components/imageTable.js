// The image table of the review page: its Active / Todo / Done / Deleted filter, recording selector, search box, sortable columns,
// and the cells the image panel shows too (doubt, why deleted).
import { $, S } from "../lib/state.js";
import { actions, esc, table } from "../lib/ui.js";
import { sameParts, shortName, stem } from "../lib/names.js";
import { TIPS } from "./tips.js";
import { open, restoreImage } from "../api/collection.js";
import { renderPlayer } from "./player.js";
import { refreshExport } from "./exportButtons.js";
import { bindRecordings, inRecording, renderRecordings } from "./recordingPick.js";

const FILTERS = ["active", "todo", "done", "deleted"];
const STATUS_ORDER = { new: 0, editing: 1, done: 2, deleted: 3 };
const live = q => q.status !== "deleted";
const SORT_KEYS = {  // table column -> the value it sorts by
  name: q => q.name, at: q => `${q.recording} ${(q.at ?? 0).toFixed(1).padStart(9, "0")}`,  // one recording after the other
  boxes: q => q.boxes, doubt: q => q.doubt, status: q => STATUS_ORDER[q.state], reason: q => q.reason || "",
};

export function shownImages() {
  // The image list after the filter, the recording picked and the search text, sorted by the clicked column if any. Deleted images show
  // only under Deleted.
  const text = S.search.toLowerCase();
  const keep = q => S.filter === "deleted" ? !live(q)
    : live(q) && (S.filter === "active" || (S.filter === "done") === (q.status === "done"));
  const rows = S.queue.filter(q => keep(q) && inRecording(q) && q.name.toLowerCase().includes(text));
  if (!S.sort) return rows;
  const key = SORT_KEYS[S.sort.col], dir = S.sort.dir;
  return rows.sort((p, q) => (key(p) > key(q) ? 1 : key(p) < key(q) ? -1 : 0) * dir);
}

export function neighbour(delta) {
  // Id of the image after (1) or before (-1) the open one in the table as shown, or undefined at its ends.
  const rows = shownImages().map(q => q.id);
  return rows[rows.indexOf(S.rec.id) + delta];
}

function nextSort(col) {
  // Clicking a column: sort by it, then the other way, then back to the doubt order.
  if (!S.sort || S.sort.col !== col) return { col, dir: col === "doubt" ? -1 : 1 };
  return S.sort.dir === (col === "doubt" ? -1 : 1) ? { col, dir: -S.sort.dir } : null;
}

function header(col, label, tip) {
  // A sortable column header with its tooltip; when sorted by it, the arrow takes the (i)'s place so it still fits.
  const arrow = S.sort && S.sort.col === col ? (S.sort.dir > 0 ? "&#9650;" : "&#9660;") : "";
  const mark = arrow || (tip ? "&#9432;" : "");
  return `<th data-action="sort" data-sort="${col}" ${tip ? `data-tip="${tip}"` : ""}><div class="th">${label}${mark ? `<span class="info">${mark}</span>` : ""}</div></th>`;
}

export function reasonCell(q) {
  // Why a deleted image was deleted; a near-copy links to the image it repeats.
  return q.copy_of ? `<a class="link" data-action="open" data-id="${q.copy_of}" title="Open the frame it repeats">${esc(q.reason)}</a>` : esc(q.reason);
}

export function doubtCell(d) {
  // Doubt as 0-100 in a bar: red high, amber middle, grey low; "-" when nothing is left to check.
  if (d <= 0) return `<span class="muted">-</span>`;
  const v = Math.round(d * 100), c = v >= 70 ? "#ec6a6a" : v >= 30 ? "#faad14" : "#d9d9d9";
  return `<span class="meter"><i style="width:${v}%;background:${c}"></i><b>${v}</b></span>`;
}

function timeCell(q) {
  // When in its video the frame is, as minutes:seconds.
  if (q.at === undefined) return "";
  const s = Math.floor(q.at);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function statusCell(q) {
  // Where the image stands, or Restore for a deleted one.
  return q.state === "deleted" ? `<button class="secondary tiny edit" data-action="restore" data-id="${q.id}" title="Back in review">Restore</button>`
    : `<span class="state ${q.state}">${q.state}</span>`;
}

export function renderImages() {
  // The filter buttons with their counts, and the image table: name, time in the video (a video collection), boxes, doubt 0-100 (why, under Deleted), status.
  S.sameParts = sameParts(S.queue.map(q => q.name));
  const all = S.queue.filter(inRecording), kept = all.filter(live), done = kept.filter(q => q.status === "done").length;
  const n = { active: kept.length, todo: kept.length - done, done, deleted: all.length - kept.length };
  renderRecordings();
  $("filters").innerHTML = FILTERS.map(f => `<button class="${S.filter === f ? "on" : ""}" data-action="filter" data-f="${f}">
    ${f[0].toUpperCase() + f.slice(1)} <span>${n[f]}</span></button>`).join("");
  const deleted = S.filter === "deleted", shown = shownImages(), timed = S.queue.some(q => q.at !== undefined);
  const head = [header("name", "Name"), ...(timed ? [header("at", "Time")] : []), header("boxes", "Boxes"),
    deleted ? header("reason", "Reason", TIPS.reason) : header("doubt", "Doubt", TIPS.doubt), header("status", "Status", TIPS.status)];
  const rows = shown.map(q => [`<span title="${esc(stem(q.name))}">${esc(shortName(q.name))}</span>`, ...(timed ? [timeCell(q)] : []), q.boxes,
    deleted ? reasonCell(q) : doubtCell(q.doubt), statusCell(q)]);
  $("images").innerHTML = table(head, rows,
    (r, i) => `class="img ${S.rec && shown[i].id === S.rec.id ? "cur" : ""}" data-action="open" data-id="${shown[i].id}"`);
  if (S.rec) renderPlayer();
  if (S.cfg) refreshExport();
}

export function findRow() {
  // Scroll the table to the open image's row (clearing a filter, recording or search that hides it) and flash it.
  let row = document.querySelector("#images .img.cur");
  if (!row) { S.filter = "active"; S.recording = S.search = ""; $("search").value = ""; renderImages(); row = document.querySelector("#images .img.cur"); }
  row.scrollIntoView({ block: "center", behavior: "smooth" });
  row.classList.add("flash");
  setTimeout(() => row.classList.remove("flash"), 1200);
}

function recordingPicked() {
  // Show the recording's images, opening its first one unless the open one is in it.
  renderImages();
  const shown = shownImages();
  if (shown.length && !shown.some(q => q.id === S.rec.id)) open(shown[0].id);
}

export function bindImageTable() {
  // Clicks in the table and the filter, typing in the search box (Enter opens the first image, Esc clears it).
  actions($("images"), {
    open: el => open(el.dataset.id),
    restore: el => restoreImage(el.dataset.id),
    sort: el => { S.sort = nextSort(el.dataset.sort); renderImages(); },
  });
  actions($("filters"), { filter: el => { S.filter = el.dataset.f; renderImages(); } });
  bindRecordings(recordingPicked);
  $("search").addEventListener("input", e => { S.search = e.target.value; renderImages(); });
  $("search").addEventListener("keydown", e => {
    if (e.key === "Enter") { const q = shownImages()[0]; if (q) open(q.id); e.target.blur(); }
    if (e.key === "Escape") { e.target.value = S.search = ""; renderImages(); e.target.blur(); }
  });
}
