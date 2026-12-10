// Collections page: every collection with its progress, open one, or make a new one (its images are then fetched and
// annotated in the background, and it opens for review when that is done).
import { bindModals, closeModal, closeOpen, openModal } from "./modal.js";
import { $, radios, request as call } from "./state.js";
let polling = null, rates = [];  // the list's refresh timer; the frame rates offered
const USED_FOR = { pool: "Pool", test: "Test" };  // export part -> its name on the page

const STEP_WORDS = { fetch: "Bringing in the images", annotate: "The model is drawing boxes" };  // what a running step does

function preparing(job) {
  // A collection still being prepared, on one line: what is happening, how far it is (a bar when the step counts images).
  const m = job.line.match(/^(\d+)\/(\d+) images/), n = m ? [+m[1], +m[2]] : null;
  const pct = n ? Math.floor(100 * n[0] / n[1]) : null;
  const count = n ? `: ${n[0].toLocaleString()} of ${n[1].toLocaleString()} images` : "…";
  return `<span class="busy">${STEP_WORDS[job.step] || job.step}${count}</span>` +
    (n ? `<span class="bar"><i style="width:${pct}%"></i></span>` : "");
}

function progress(p) {
  // A collection's state in words: being prepared, the step that failed, or how many images are reviewed.
  if (p.job && p.job.running) return preparing(p.job);
  if (p.job && p.job.error) return `<span class="failed" title="${p.job.error}">${p.job.step} failed</span>`;
  return `${p.done} / ${p.images} done`;
}

const shortSource = s => s.startsWith("http") ? "MinIO" : s.split("/").slice(-2).join("/");

async function load() {
  // Draw the collection list; keep refreshing it while a collection is being fetched or annotated.
  const { collections, fruits, per_second } = await call("/collections");
  rates = per_second;
  if (!$("kinds").innerHTML) {
    $("kinds").innerHTML = radios("Media", "media", ["video", "images"], "video") + radios("Fruit", "fruit", fruits, fruits[0]) +
      radios("Used for", "part", Object.entries(USED_FOR), "pool");
    $("videoOnly").innerHTML = picking(rates[0]);
  }
  $("collectionList").innerHTML = collections.length ? `<table><thead><tr><th>Name</th><th>Source</th><th>Media</th>
      <th>Used for</th><th>Progress</th><th></th></tr></thead><tbody>${collections.map(p => `
      <tr class="${p.job && p.job.running ? "running" : "open"}" data-name="${p.name}" ${p.job && p.job.running ? `title="Being prepared; opens when ready"` : ""}>
        <td>${p.name}</td><td title="${p.source}">${shortSource(p.source)}</td><td>${p.media}</td><td>${USED_FOR[p.part] || p.part}</td>
        <td>${progress(p)}</td>
        <td class="actions">${p.job && p.job.running ? "" : (p.media === "video"
            ? `<button class="frames" data-name="${p.name}" data-rate="${p.per_second}" title="How frames are picked from its videos">Frames</button>` : "") +
          `<button class="drop" data-name="${p.name}" title="Delete this collection">Delete</button>`}</td></tr>`).join("")}</tbody></table>`
    : `<p class="muted">No collections yet. Press New collection to start one.</p>`;
  clearTimeout(polling);
  if (collections.some(p => p.job && p.job.running)) polling = setTimeout(load, 2000);
}

async function browse(path) {
  // Show the folders of path to pick a local image folder; clicking one goes into it and fills the source.
  const f = await call(`/folders?path=${encodeURIComponent(path)}`);
  $("newForm").source.value = f.path;
  $("folders").innerHTML = `<div class="dir up" data-path="${f.parent}">..</div>` +
    f.dirs.map(d => `<div class="dir" data-path="${f.path}/${d}">${d}</div>`).join("");
}

async function create(e) {
  // Send the form; on success close it and watch the new collection being prepared.
  e.preventDefault();
  const form = Object.fromEntries(new FormData($("newForm")));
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
  $("folders").innerHTML = $("newError").textContent = "";
}

$("newCollection").onclick = () => openModal("newModal", clearNew);
$("cancelNew").onclick = closeNew;
$("newForm").onsubmit = create;
$("browse").onclick = () => browse($("newForm").source.value.startsWith("/") ? $("newForm").source.value : "");
$("folders").onclick = e => { const d = e.target.closest(".dir"); if (d) browse(d.dataset.path); };
function picking(current) {
  // The frame picking choices for a video: the way frames are picked (only a fixed rate today), and the rate.
  return radios("Frame picking", "picking", [["rate", "Fixed rate"], ["scene", "A few per scene (later)", true]], "rate") +
    radios("Frames per second of video", "per_second", rates, current);
}

function openFrames(name, current) {
  // The Frame picking dialog of one collection, its current rate chosen.
  $("framesForm").dataset.name = name;
  $("framesFor").textContent = `${name}: now ${current} frames per second.`;
  $("framesForm").querySelector(".picking").innerHTML = picking(current);
  openModal("framesModal");
}

async function applyFrames(e) {
  // Re-pick the collection's frames at the chosen rate; the list then shows it being prepared.
  e.preventDefault();
  const name = $("framesForm").dataset.name, rate = +$("framesForm").per_second.value;
  try {
    await call(`/collections/${encodeURIComponent(name)}/frames`, { method: "POST", json: { per_second: rate } });
  } catch (err) { alert(err.message); }
  closeModal("framesModal");
  load();
}

async function dropCollection(name) {
  // Delete a collection after asking: its config and review work go; the images and frames on disk stay.
  if (!confirm(`Delete the collection ${name}? Its boxes and review work are lost; the images on disk stay.`)) return;
  try { await call(`/collections/${encodeURIComponent(name)}`, { method: "DELETE" }); } catch (err) { alert(err.message); }
  load();
}

const showVideoOnly = () => { $("videoOnly").style.display = $("newForm").media.value === "video" ? "" : "none"; };

$("newForm").addEventListener("change", showVideoOnly);
$("framesForm").onsubmit = applyFrames;
$("cancelFrames").onclick = () => closeModal("framesModal");
document.addEventListener("keydown", e => { if (e.key === "Escape") closeOpen(); });
bindModals();
$("collectionList").onclick = e => {
  const drop = e.target.closest(".drop"), frames = e.target.closest(".frames");
  if (drop) { dropCollection(drop.dataset.name); return; }
  if (frames) { openFrames(frames.dataset.name, +frames.dataset.rate); return; }
  const row = e.target.closest("tr.open");
  if (row) location.href = `/?collection=${encodeURIComponent(row.dataset.name)}`;
};
load();
if (location.hash === "#new") openModal("newModal", clearNew);  // a link straight to the form
