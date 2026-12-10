// The panels around the canvas: image number in the top bar, the open image's panel, the image table, tooltips.
import { $, S, STATUS } from "./state.js";
import { api, open, restoreImage } from "./api.js";
import { closeModal, isOpen, openModal } from "./modal.js";
import { fit, render, zoomTo } from "./canvas.js";
import { restore } from "./edit.js";

const TIPS = {
  doubt: "% of unchecked boxes the model is unsure of",
  status: "Where the image stands: new, editing, done or deleted",
};
const COUNTS = {  // box review state -> name on the image panel, and what it means
  auto: ["Unchecked", "Boxes that nobody has looked at yet."],
  edited: ["Adjusted", "Boxes a person modified, not approved yet."],
  accepted: ["Approved", "Boxes a person confirmed (E per box / Complete for the image)."],
  rejected: ["Removed", "Boxes a person marked wrong."],
};
const stem = name => name.replace(/\.[^.]+$/, "");
const STATUS_ORDER = { new: 0, editing: 1, done: 2, deleted: 3 };
const live = q => q.status !== "deleted";
const SORT_KEYS = {  // table column -> the value it sorts by
  name: q => q.name, boxes: q => q.boxes, doubt: q => q.doubt, status: q => STATUS_ORDER[q.state],
};

export function renderPlayer() {
  // Image number and slider in the top bar, over the images the table shows.
  const shown = shownImages(), n = shown.length, i = shown.findIndex(q => q.id === S.rec.id) + 1;
  $("slider").max = n; $("slider").value = i;
  if (document.activeElement !== $("frame")) $("frame").value = i;
  $("fname").textContent = `${i} / ${n}`;
}

export function shownImages() {
  // The image list after the All / Todo / Done / Deleted filter and the search text, sorted by the clicked column
  // if any. Deleted images show only under Deleted.
  const text = S.search.toLowerCase();
  const keep = q => S.filter === "deleted" ? !live(q)
    : live(q) && (S.filter === "all" || (S.filter === "done") === (q.status === "done"));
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
  // A sortable column header, with its tooltip and an arrow when sorted by it.
  const arrow = S.sort && S.sort.col === col ? (S.sort.dir > 0 ? " &#9650;" : " &#9660;") : "";
  return `<th data-sort="${col}" ${tip ? `data-tip="${tip}"` : ""}>${label}${tip ? " &#9432;" : ""}${arrow}</th>`;
}

export function renderImages() {
  // The filter buttons with their counts, and the image table: name, boxes, doubt 0-100, status.
  const kept = S.queue.filter(live), done = kept.filter(q => q.status === "done").length;
  const n = { all: kept.length, todo: kept.length - done, done, deleted: S.queue.length - kept.length };
  $("filters").innerHTML = ["all", "todo", "done", "deleted"].map(f =>
    `<button class="${S.filter === f ? "on" : ""}" data-f="${f}">${f[0].toUpperCase() + f.slice(1)} <span>${n[f]}</span></button>`).join("");
  $("images").innerHTML = `<table><thead><tr>${header("name", "Name")}${header("boxes", "Boxes")}
      ${header("doubt", "Doubt", TIPS.doubt)}${header("status", "Status", TIPS.status)}</tr></thead><tbody>` +
    shownImages().map(q => `<tr class="img ${S.rec && q.id === S.rec.id ? "cur" : ""}" data-id="${q.id}">
       <td>${stem(q.name)}</td><td>${q.boxes}</td><td>${doubtCell(q.doubt)}</td>
       <td>${q.state === "deleted" ? `<button class="restoreRow" data-id="${q.id}" title="Back in review">Restore</button>`
         : `<span class="state ${q.state}">${q.state}</span>`}</td></tr>`).join("") +
    `</tbody></table>`;
  if (S.rec) renderPlayer();
}

function doubtCell(d) {
  // Doubt as 0-100 in a bar: red high, amber middle, grey low; "-" when nothing is left to check.
  if (d <= 0) return `<span class="muted">-</span>`;
  const v = Math.round(d * 100), c = v >= 70 ? "#ec6a6a" : v >= 30 ? "#faad14" : "#d9d9d9";
  return `<span class="meter"><i style="width:${v}%;background:${c}"></i><b>${v}</b></span>`;
}

const SOURCE_TAGS = { minio: "MinIO", local: "Local" };  // source type -> its tag in the collection menu

export function renderCollection() {
  // The collection's name in the top bar, and its menu from what the server says it holds (S.about): images,
  // formats, sizes, where its images and work live, its videos' length and segments, and every other meta field.
  const p = S.cfg.collection, a = S.about, join = xs => xs.join(", ");
  $("collectionName").textContent = p.name;
  if (!a) return;
  const length = a.seconds >= 120 ? `${(a.seconds / 60).toFixed(1)} min` : `${Math.round(a.seconds)} s`;
  const hhmm = t => /^\d{4,6}$/.test(t) ? `${t.slice(0, 2)}:${t.slice(2, 4)}` : t;
  const rows = [
    ["Images", `${a.images} (${a.done} done${a.deleted ? `, ${a.deleted} deleted` : ""})`],
    ["Formats", join(a.formats)],
    ["Resolutions", join(a.sizes)],
    ["Source", a.folders.map(f => `<span class="tag">${SOURCE_TAGS[f.type] || f.type || "?"}</span>` +
       (/^https?:/.test(p.source) ? linkTo(p.source, f.folder) : pathToggle(f.folder))).join("<br>") || p.source],
    ...(p.media === "video" ? [["Duration", length], ["Frame picking", `fixed rate, ${join(a.per_second)} per second`]] : []),
    ["Saved in", p.path],
    ["Edited by", join(a.editors) || "nobody yet"],
  ];
  const segments = a.segments.map(s => `${s.segment !== "" ? `${s.segment}` : "video"}${s.time ? ` starts ${hhmm(s.time)}` : ""}`);
  const data = Object.entries(a.data).map(([k, vs]) => [k[0].toUpperCase() + k.slice(1), join(vs)]);
  if (segments.length) data.push(["Segments", segments.join("<br>")]);
  const table = rs => `<table>${rs.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>`;
  $("collectionCard").innerHTML = `<a class="link back" href="/">&#8592; All collections</a><h2>${p.name}</h2>${table(rows)}${data.length ? `<h4>Data</h4>${table(data)}` : ""}`;
}

function linkTo(url, folder) {
  // A web source (e.g. a MinIO console link): its folder's last two levels, opening the link in a new tab.
  const parts = folder.split("/"), short = parts.length > 2 ? "…/" + parts.slice(-2).join("/") : folder;
  return `<a class="path" href="${url}" target="_blank" title="${url}">${short}</a>`;
}

function pathToggle(path) {
  // A long path shown by its last two folders; a click opens it in full to the right (scroll sideways), again closes it.
  const parts = path.split("/"), short = parts.length > 2 ? "…/" + parts.slice(-2).join("/") : path;
  return `<span class="path" data-short="${short}" data-full="${path}" title="Click to show the whole path">${short}</span>`;
}

async function openMenu() {
  // Ask the server what the collection holds, then show the menu.
  S.about = await api("/about");
  renderCollection();
  openModal("collectionMenu");
}

export const collectionOpen = () => isOpen("collectionMenu");
export const closeCollection = () => closeModal("collectionMenu");

export function renderCurrent() {
  // The open image: name, doubt, status, Delete and Complete (Restore when deleted), its boxes counted by review
  // state (click one for the list), history.
  const r = S.rec, q = S.queue.find(x => x.id === r.id) || {}, count = st => r.annotations.filter(a => a.status === st).length;
  const name = r.path.split("/").pop();
  $("current").innerHTML = `
    <div class="title"><span class="link" id="findRow">${stem(name)}</span><span class="grow"></span>
      <span class="doubt" data-tip="${TIPS.doubt}">Doubt ${doubtCell(q.doubt)}</span>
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
      <span>${h.event || `${h.boxes} box${h.boxes === 1 ? "" : "es"}${h.completed ? ", completed" : ""}`}</span></div>`).join("")}</div>`;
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
  if (!row) { S.filter = "all"; S.search = ""; $("search").value = ""; renderImages(); row = document.querySelector("#images .img.cur"); }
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
    if (e.target.closest("#findRow")) findRow();
    else if (e.target.closest("#historyToggle")) { S.history = !S.history; renderCurrent(); }
    else if (count) toggleList(count.dataset.st);
    else if (btn) { restore(+btn.dataset.i); wholeImage(); }
    else if (row) pickRow(+row.dataset.i);
  });
  $("images").addEventListener("click", e => {
    const th = e.target.closest("th[data-sort]"), r = e.target.closest(".img"), back = e.target.closest(".restoreRow");
    if (back) restoreImage(back.dataset.id);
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
  $("collectionName").addEventListener("click", openMenu);
  $("collectionMenu").addEventListener("click", e => {
    const path = e.target.closest("span.path");
    if (path) {
      const open = path.classList.toggle("open");
      path.textContent = open ? path.dataset.full : path.dataset.short;
      path.title = open ? "Click to shorten" : "Click to show the whole path";
    }
  });
}
