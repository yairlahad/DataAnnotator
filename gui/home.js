// Collections page: every collection with its progress, open one, or make a new one (its images are then fetched and
// annotated in the background, and it opens for review when that is done).
import { bindModals, closeModal, closeOpen, openModal } from "./modal.js";
import { dialog } from "./dialog.js";
import { bindPaths, openCollectionMenu } from "./menu.js";
import { $, exportLines, newest, radios, request as call } from "./state.js";
let polling = null, rates = [], FILTERS = [];  // the list's refresh timer; the frame rates and filters (key, label) offered
const USED_FOR = { pool: "Pool", test: "Test" };  // export part -> its name on the page

const STEP_WORDS = { fetch: "Bringing in the images", annotate: "The model is drawing boxes",
  export: "Exporting", index: "Updating the training data's index" };  // what a running step does

function preparing(job) {
  // A collection still being prepared, on one line: what is happening, how far it is (a bar when the step counts images).
  const m = job.line.match(/^(\d+)\/(\d+) images/), n = m ? [+m[1], +m[2]] : null;
  const pct = n ? Math.floor(100 * n[0] / n[1]) : null;
  const read = job.line.match(/^(\d+) images read/);  // fetch: a count, its total not known ahead
  const count = n ? `: ${n[0].toLocaleString()} of ${n[1].toLocaleString()} images`
    : read ? `: ${(+read[1]).toLocaleString()} images…` : "…";
  const step = job.step === "prepare" ? (n ? "annotate" : "fetch")  // prepare: fetch, then annotate
    : job.step === "export" && /^updating the index/.test(job.line) ? "index" : job.step;
  return `<span class="busy">${STEP_WORDS[step] || step}${count}</span>` +
    (n ? `<span class="bar"><i style="width:${pct}%"></i></span>` : "");
}

function progress(p) {
  // A collection's state in words: being prepared, the step that failed, or how many images are reviewed.
  if (p.job && p.job.running) return preparing(p.job);
  if (p.job && p.job.error) return `<span class="failed">${p.job.step} failed</span>` +
    ` <button class="why" data-name="${p.name}">Details</button>`;
  const n = p.exports.length, tip = (exportLines(p.exports).join("\n") || `Exported to ${p.export_to}`).replace(/"/g, "&quot;");
  return `${p.done} / ${p.images} done` + (!p.exported ? ""
    : p.changed ? `<span class="state changed" title="${tip}">Changed since export</span>`
    : `<span class="state exported" title="${tip}">Exported${n > 1 ? ` ${n}×` : ""}</span>`);
}

// Being prepared: its images are still being written, so it cannot be opened yet (an export only reads them).
const locked = p => p.job && p.job.running && p.job.step !== "export";

const shortSource = s => s.startsWith("http") ? "MinIO" : s.split("/").slice(-2).join("/");

let shown = [];  // the collections as last listed, for a failed step's details

function showError(name) {
  // A failed step's last lines, in full, in a dialog.
  const p = shown.find(c => c.name === name);
  $("errorTitle").textContent = `${name}: ${p.job.step} failed`;
  $("errorText").textContent = p.job.error;
  openModal("errorModal");
}

async function load() {
  // Draw the collection list; keep refreshing it while a collection is being fetched or annotated.
  const current = newest("list"), { collections, tasks, fruits, per_second, filters: frameFilters } = await call("/collections");
  if (!current()) return;  // a newer refresh is on its way
  shown = collections;
  rates = per_second;
  FILTERS = frameFilters;
  if (!$("kinds").innerHTML) {
    $("kinds").innerHTML = radios("Media", "media", ["video", "images"], "video") +
      radios("Task", "task", tasks, tasks[0][0]) + radios("Fruit", "fruit", fruits, fruits[0]) +
      radios("Used for", "part", Object.entries(USED_FOR), "pool");
    $("videoOnly").innerHTML = `<fieldset><legend>Frames</legend><div class="row">${picking(rates[0])}</div></fieldset>`;
    $("newFilters").innerHTML = filters();
  }
  $("collectionList").innerHTML = collections.length ? `<table><thead><tr><th>Name</th><th>Source</th><th>Media</th>
      <th>Used for</th><th>Progress</th><th></th></tr></thead><tbody>${collections.map(p => `
      <tr class="${locked(p) ? "running" : "open"}" data-name="${p.name}" ${locked(p) ? `title="Being prepared; opens when ready"` : ""}>
        <td>${p.name}</td><td class="src" data-name="${p.name}">${shortSource(p.source)}</td><td>${p.media}</td><td>${USED_FOR[p.part] || p.part}</td>
        <td>${progress(p)}</td>
        <td class="actions">${p.job && p.job.running ? "" :
            `<button class="frames" data-name="${p.name}" title="How its images are picked and filtered">Frames</button>` +
          `<button class="drop" data-name="${p.name}" title="Delete this collection">Delete</button>`}</td></tr>`).join("")}</tbody></table>`
    : `<p class="muted">No collections yet. Press New collection to start one.</p>`;
  clearTimeout(polling);
  if (collections.some(p => p.job && p.job.running)) polling = setTimeout(load, 2000);
}

async function browse() {
  // Pick the source folder in the computer's own folder dialog; cancelling keeps what was there.
  try {
    const { path } = await call("/pick-folder", { method: "POST" });
    if (path) $("newForm").source.value = path;
  } catch (err) { $("newError").textContent = err.message; }
}

async function create(e) {
  // Send the form; on success close it and watch the new collection being prepared.
  e.preventDefault();
  const form = Object.fromEntries(new FormData($("newForm")));
  form.filters = filtersOn($("newForm"));
  try {
    await call("/collections", { method: "POST", json: form });
    closeNew();
    load();
  } catch (err) { $("newError").textContent = err.message; }
}

const closeNew = () => closeModal("newModal");

function clearNew() {
  // Empty the New collection form once it is closed.
  $("newForm").reset();
  $("newError").textContent = "";
}

$("newCollection").onclick = () => openModal("newModal", clearNew);
$("cancelNew").onclick = closeNew;
$("newForm").onsubmit = create;
$("browse").onclick = browse;

function filters(on = {}) {
  // The Filters section of New collection and of Frames: one on/off toggle per frame filter, on unless on says off.
  return `<fieldset><legend>Filters</legend>${FILTERS.map(([key, label]) =>
    `<label class="toggle"><span>${label}</span><input type="checkbox" name="frames.${key}" ${on[key] === false ? "" : "checked"}></label>`).join("")}</fieldset>`;
}

const filtersOn = form => Object.fromEntries(FILTERS.map(([k]) => [k, form[`frames.${k}`].checked]));  // the form's toggles

function picking(current) {
  // The frame picking choices for a video: the way frames are picked (only a fixed rate today), and the rate.
  return radios("Picking method", "picking", [["rate", "Fixed rate"], ["scene", "A few per scene (later)", true]], "rate") +
    radios("Frames per second of video", "per_second", rates, current);
}

function openFrames(name) {
  // The Frames dialog of one collection: a video's current rate chosen (not shown for images), its filters as they are.
  const row = shown.find(p => p.name === name) || {}, video = row.media === "video", form = $("framesForm");
  form.dataset.name = name;
  form.querySelectorAll(".video").forEach(el => { el.style.display = ""; });
  form.querySelector(".picking").innerHTML = picking(row.per_second[0] || rates[0]);
  form.querySelector(".filters").innerHTML = filters(row.filters);
  $("framesModal").style.cssText = "";
  openModal("framesModal");
  if (video) return;
  // Images: no frame rate, but the dialog's top stays where a video's centred one is.
  const top = form.getBoundingClientRect().top;
  form.querySelectorAll(".video").forEach(el => { el.style.display = "none"; });
  form.querySelector(".picking").innerHTML = "";
  Object.assign($("framesModal").style, { alignItems: "flex-start", paddingTop: `${top}px` });
}

async function applyFrames(e) {
  // Send the chosen rate (videos) and filters; the list then shows the collection being prepared, if anything changed.
  e.preventDefault();
  const form = $("framesForm"), name = form.dataset.name, rate = form.per_second ? +form.per_second.value : undefined;
  try {
    await call(`/collections/${encodeURIComponent(name)}/prepare`, { method: "POST", json: { per_second: rate, filters: filtersOn(form) } });
  } catch (err) { dialog({ title: "Could not apply", text: err.message, cancel: null }); }
  closeModal("framesModal");
  load();
}

async function dropCollection(name) {
  // Delete a collection after asking: its config and review work go; the images and frames on disk stay.
  if (!await dialog({ title: `Delete ${name}?`, text: "Its boxes and review work will be lost. The source images on disk will stay.", ok: "Delete", danger: true })) return;
  try { await call(`/collections/${encodeURIComponent(name)}`, { method: "DELETE" }); }
  catch (err) { dialog({ title: "Could not delete", text: err.message, cancel: null }); }
  load();
}

const showVideoOnly = () => { $("videoOnly").style.display = $("newForm").media.value === "video" ? "" : "none"; };

$("newForm").addEventListener("change", showVideoOnly);
$("framesForm").onsubmit = applyFrames;
$("cancelFrames").onclick = () => closeModal("framesModal");
document.addEventListener("keydown", e => { if (e.key === "Escape") closeOpen(); });
bindModals();
bindPaths($("collectionMenu"));
$("collectionList").onclick = e => {
  const drop = e.target.closest(".drop"), frames = e.target.closest(".frames");
  if (drop) { dropCollection(drop.dataset.name); return; }
  if (frames) { openFrames(frames.dataset.name); return; }
  const why = e.target.closest(".why");
  if (why) { showError(why.dataset.name); return; }
  const src = e.target.closest("td.src");
  if (src && !e.target.closest("tr.running")) { openCollectionMenu(src.dataset.name); return; }
  const row = e.target.closest("tr.open");
  if (row) location.href = `/?collection=${encodeURIComponent(row.dataset.name)}`;
};
load();
if (location.hash === "#new") openModal("newModal", clearNew);  // a link straight to the form
