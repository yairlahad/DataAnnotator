// The panels around the canvas: image number in the top bar, the open image's panel, the image table, tooltips.
import { refreshExport } from "./export.js";
import { bindPaths, openCollectionMenu } from "./menu.js";
import { $, S, STATUS } from "./state.js";
import { open, restoreImage } from "./api.js";
import { closeModal, isOpen } from "./modal.js";
import { fit, render, zoomTo } from "./canvas.js";
import { restore } from "./edit.js";

const TIPS = {
  doubt: "% of unchecked boxes the model is unsure of",
  status: "Where the image stands: new, editing, done or deleted",
  reason: "Why the image was deleted; a copy links to the frame it repeats",
};
const COUNTS = {  // box review state -> name on the image panel, and what it means
  auto: ["Unchecked", "Boxes that nobody has looked at yet."],
  edited: ["Adjusted", "Boxes a person modified, not approved yet."],
  accepted: ["Approved", "Boxes a person confirmed (E per box / Complete for the image)."],
  rejected: ["Removed", "Boxes a person marked wrong."],
};
const stem = name => name.replace(/\.[^.]+$/, "");
const PARTS = /[_\-. ]+/;  // what splits a file name into its parts

function sameParts(names) {
  // The part positions that are the same in every name (e.g. "vid", the date, "C" in vid_260602_115341_C__f00000600),
  // when all names have the same number of parts; they say nothing about one image, so they are not shown.
  const split = names.map(n => stem(n).split(PARTS));
  if (!split.length || split.some(p => p.length !== split[0].length)) return new Set();
  return new Set(split[0].map((v, i) => i).filter(i => split.every(p => p[i] === split[0][i])));
}

function shortName(name) {
  // The image's name without the parts every image shares, and numbers without their zero padding
  // (f00000700 -> f700); the full name if nothing is left.
  const parts = stem(name).split(PARTS).filter((v, i) => !S.sameParts.has(i)).map(p => p.replace(/^([a-z]*)0+(?=\d)/i, "$1"));
  return parts.join("_") || stem(name);
}
const STATUS_ORDER = { new: 0, editing: 1, done: 2, deleted: 3 };
const live = q => q.status !== "deleted";
const SORT_KEYS = {  // table column -> the value it sorts by
  name: q => q.name, boxes: q => q.boxes, doubt: q => q.doubt, status: q => STATUS_ORDER[q.state], reason: q => q.reason || "",
};

export function renderPlayer() {
  // Image number and slider in the top bar, over the images the table shows.
  const shown = shownImages(), n = shown.length, i = shown.findIndex(q => q.id === S.rec.id) + 1;
  $("slider").max = n; $("slider").value = i;
  if (document.activeElement !== $("frame")) $("frame").value = i;
  $("fname").textContent = `${i} / ${n}`;
}

export function shownImages() {
  // The image list after the Active / Todo / Done / Deleted filter and the search text, sorted by the clicked column
  // if any. Deleted images show only under Deleted.
  const text = S.search.toLowerCase();
  const keep = q => S.filter === "deleted" ? !live(q)
    : live(q) && (S.filter === "active" || (S.filter === "done") === (q.status === "done"));
  const rows = S.queue.filter(q => keep(q) && q.name.toLowerCase().includes(text));
  if (!S.sort) return rows;
  const key = SORT_KEYS[S.sort.col], dir = S.sort.dir;
  return rows.sort((p, q) => (key(p) > key(q) ? 1 : key(p) < key(q) ? -1 : 0) * dir);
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
  return `<th data-sort="${col}" ${tip ? `data-tip="${tip}"` : ""}><div class="th">${label}${mark ? `<span class="info">${mark}</span>` : ""}</div></th>`;
}

export function renderImages() {
  // The filter buttons with their counts, and the image table: name, boxes, doubt 0-100 (why, under Deleted), status.
  S.sameParts = sameParts(S.queue.map(q => q.name));
  const kept = S.queue.filter(live), done = kept.filter(q => q.status === "done").length;
  const n = { active: kept.length, todo: kept.length - done, done, deleted: S.queue.length - kept.length };
  $("filters").innerHTML = ["active", "todo", "done", "deleted"].map(f =>
    `<button class="${S.filter === f ? "on" : ""}" data-f="${f}">${f[0].toUpperCase() + f.slice(1)} <span>${n[f]}</span></button>`).join("");
  $("images").innerHTML = `<table><thead><tr>${header("name", "Name")}${header("boxes", "Boxes")}
      ${S.filter === "deleted" ? header("reason", "Reason", TIPS.reason) : header("doubt", "Doubt", TIPS.doubt)}${header("status", "Status", TIPS.status)}</tr></thead><tbody>` +
    shownImages().map(q => `<tr class="img ${S.rec && q.id === S.rec.id ? "cur" : ""}" data-id="${q.id}">
       <td class="name" title="${stem(q.name)}">${shortName(q.name)}</td><td>${q.boxes}</td><td>${S.filter === "deleted" ? reasonCell(q) : doubtCell(q.doubt)}</td>
       <td>${q.state === "deleted" ? `<button class="restoreRow" data-id="${q.id}" title="Back in review">Restore</button>`
         : `<span class="state ${q.state}">${q.state}</span>`}</td></tr>`).join("") +
    `</tbody></table>`;
  if (S.rec) renderPlayer();
  if (S.cfg) refreshExport();
}

function reasonCell(q) {
  // Why a deleted image was deleted; a near-copy links to the image it repeats.
  return q.copy_of ? `<a class="link" data-open="${q.copy_of}" title="Open the frame it repeats">${q.reason}</a>` : q.reason || "";
}

function doubtCell(d) {
  // Doubt as 0-100 in a bar: red high, amber middle, grey low; "-" when nothing is left to check.
  if (d <= 0) return `<span class="muted">-</span>`;
  const v = Math.round(d * 100), c = v >= 70 ? "#ec6a6a" : v >= 30 ? "#faad14" : "#d9d9d9";
  return `<span class="meter"><i style="width:${v}%;background:${c}"></i><b>${v}</b></span>`;
}

export function renderCollection() {
  // The collection's name in the top bar.
  $("collectionName").textContent = S.cfg.collection.name;
}

export const collectionOpen = () => isOpen("collectionMenu");
export const closeCollection = () => closeModal("collectionMenu");

export function renderCurrent() {
  // The open image: name, doubt (why, when deleted), status, Delete and Complete (Restore when deleted), its boxes counted by review
  // state (click one for the list), history.
  const r = S.rec, q = S.queue.find(x => x.id === r.id) || {}, count = st => r.annotations.filter(a => a.status === st).length;
  const name = r.path.split("/").pop();
  $("current").innerHTML = `
    <div class="title"><span class="link name" id="findRow" title="${stem(name)}">${shortName(name)}</span>
      ${r.status === "deleted" ? `<span class="doubt">${reasonCell(q)}</span>`
        : `<span class="doubt" data-tip="Doubt: ${TIPS.doubt}">${doubtCell(q.doubt)}</span>`}
      <span class="state ${q.state}" data-tip="${TIPS.status}">${q.state || ""}</span></div>
    <div class="counts">${Object.entries(COUNTS).map(([st, [label, tip]]) =>
      `<div class="count ${S.list === st ? "on" : ""}" data-st="${st}" data-tip="${tip}">
         <b style="color:${STATUS[st]}">${count(st)}</b><span>${label}</span></div>`).join("")}</div>
    ${S.list ? boxList(S.list) : ""}
    <div class="meta">${r.status === "deleted"
      ? `<button class="secondary" id="restoreImage" title="Back in review, as it was">Restore</button>`
      : `<button class="secondary danger" id="deleteImage" title="Take the image out of review and export (Shift+Delete); it can be restored">Delete</button>
         <button class="primary" id="complete" title="Approve the unchecked and adjusted boxes and mark the image done (A)">Complete</button>`}
      <a class="link" id="historyToggle">History (${r.history.length}) ${S.history ? "&#9652;" : "&#9662;"}</a></div>
    ${S.history ? historyList(r.history) : ""}`;
}

function historyList(history) {
  // Who worked on the image and when, newest first: one line per person per day.
  if (!history.length) return `<div class="boxlist muted">Nobody has changed this image yet.</div>`;
  const day = d => new Date(d).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return `<div class="boxlist">${[...history].reverse().map(h => `<div class="histrow">
      <span>${h.by}</span><span class="muted">${day(h.day)}</span>
      <span>${h.event ? eventText(h) : `${h.boxes} box${h.boxes === 1 ? "" : "es"}${h.completed ? ", completed" : ""}`}</span></div>`).join("")}</div>`;
}

function eventText(h) {
  // A whole-image event in short, its details in the tooltip ("dropped: blurry (sharpness ...)" -> "dropped: blurry");
  // a near-copy's "frame N" (or image name) links to the image it copies.
  const short = h.event.replace(/ \(.*\)$/, "").replace("near-copy", "copy");
  const text = h.copy_of ? short.replace(/(copy of )(.+)$/, (m, of, what) => `${of}<a class="link" data-open="${h.copy_of}" title="Open that image">${what}</a>`) : short;
  return `<span class="event" title="${h.event}">${text}</span>`;
}

function boxList(status) {
  // The open image's boxes in one review state: click a row to zoom to it; removed boxes can be restored.
  const rows = S.rec.annotations.map((a, i) => [a, i]).filter(([a]) => a.status === status);
  if (!rows.length) return `<div class="boxlist muted">No ${COUNTS[status][0].toLowerCase()} boxes.</div>`;
  return `<div class="boxlist">${rows.map(([a, i]) => `<div class="boxrow ${i === S.sel ? "sel" : ""}" data-i="${i}">
      <span>#${i + 1}</span><span>${a.score < 1 ? a.score.toFixed(2) : ""}</span>
      <span class="muted">${a.changed_by ? `${a.changed_by}, ${new Date(a.changed_at).toLocaleTimeString()}` : ""}</span>
      ${status === "rejected" ? `<button class="restore" data-i="${i}">Restore</button>` : ""}</div>`).join("")}</div>`;
}

function wholeImage() {
  // No box selected, the whole image in view.
  S.sel = -1;
  fit();
  render();
}

function findRow() {
  // Scroll the image table to the open image's row (clearing filters that hide it) and flash it.
  let row = document.querySelector("#images .img.cur");
  if (!row) { S.filter = "active"; S.search = ""; $("search").value = ""; renderImages(); row = document.querySelector("#images .img.cur"); }
  row.scrollIntoView({ block: "center", behavior: "smooth" });
  row.classList.add("flash");
  setTimeout(() => row.classList.remove("flash"), 1200);
}

function toggleList(status) {
  // Open a counter's box list, or close it and go back to the whole image.
  S.list = S.list === status ? null : status;
  if (!S.list) wholeImage();
  renderCurrent();
}

function pickRow(i) {
  // Zoom to a listed box; clicking it again goes back to the whole image.
  if (S.sel === i) wholeImage();
  else { S.sel = i; zoomTo(S.rec.annotations[i].shape); render(); }
  renderCurrent();
}

function showTip(e) {
  // The hovered element's data-tip next to the mouse, at once.
  const el = e.target.closest && e.target.closest("[data-tip]"), tip = $("tip");
  if (!el) { tip.style.display = "none"; return; }
  tip.textContent = el.dataset.tip;
  tip.style.display = "block";
  tip.style.left = Math.min(e.clientX + 12, innerWidth - tip.offsetWidth - 8) + "px";
  tip.style.top = Math.min(e.clientY + 16, innerHeight - tip.offsetHeight - 8) + "px";
}

export function bindPanels() {
  // Clicks in the panels, the search box and the tooltips.
  $("current").addEventListener("click", e => {
    const count = e.target.closest(".count"), btn = e.target.closest(".restore"), row = e.target.closest(".boxrow");
    const twin = e.target.closest("[data-open]");
    if (twin) open(twin.dataset.open);
    else if (e.target.closest("#findRow")) findRow();
    else if (e.target.closest("#historyToggle")) { S.history = !S.history; renderCurrent(); }
    else if (count) toggleList(count.dataset.st);
    else if (btn) { restore(+btn.dataset.i); wholeImage(); }
    else if (row) pickRow(+row.dataset.i);
  });
  $("images").addEventListener("click", e => {
    const th = e.target.closest("th[data-sort]"), r = e.target.closest(".img"), back = e.target.closest(".restoreRow");
    const twin = e.target.closest("[data-open]");
    if (back) restoreImage(back.dataset.id);
    else if (twin) open(twin.dataset.open);
    else if (th) { S.sort = nextSort(th.dataset.sort); renderImages(); }
    else if (r) open(r.dataset.id);
  });
  $("filters").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { S.filter = b.dataset.f; renderImages(); } });
  $("search").addEventListener("input", e => { S.search = e.target.value; renderImages(); });
  $("search").addEventListener("keydown", e => {
    if (e.key === "Enter") { const q = shownImages()[0]; if (q) open(q.id); e.target.blur(); }
    if (e.key === "Escape") { e.target.value = S.search = ""; renderImages(); e.target.blur(); }
  });
  document.addEventListener("mousemove", showTip);
  $("collectionName").addEventListener("click", () => openCollectionMenu(S.collection, true));
  bindPaths($("collectionMenu"));
}
