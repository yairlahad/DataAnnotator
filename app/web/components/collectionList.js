// The collections page's list: every collection with its source, media, use and progress (or the step running or
// failed), and its Frames / Delete buttons on hover.
import { $, exportLines } from "../lib/state.js";
import { esc, shortPath, table } from "../lib/ui.js";

export const USED_FOR = { pool: "Pool", test: "Test" };  // export part -> its name on the page

const STEP_WORDS = { fetch: "Bringing in the images", annotate: "The model is drawing boxes",
  export: "Exporting" };  // what a running step does

function preparing(job) {
  // A collection still being prepared, on one line: what is happening, how far it is (a bar when the step counts images).
  const m = job.line.match(/^(\d+)\/(\d+) images/), n = m ? [+m[1], +m[2]] : null;
  const pct = n ? Math.floor(100 * n[0] / n[1]) : null;
  const read = job.line.match(/^(\d+) images read/);  // fetch: a count, its total not known ahead
  const count = n ? `: ${n[0].toLocaleString()} of ${n[1].toLocaleString()} images`
    : read ? `: ${(+read[1]).toLocaleString()} images…` : "…";
  const step = job.step === "prepare" ? (n ? "annotate" : "fetch") : job.step;  // prepare: fetch, then annotate
  return `<span class="busy">${esc(STEP_WORDS[step] || step)}${count}</span>` +
    (n ? `<span class="bar"><i style="width:${pct}%"></i></span>` : "");
}

function progress(p) {
  // A collection's state in words: being prepared, the step that failed, or how many images are reviewed.
  if (p.job && p.job.running) return preparing(p.job);
  if (p.job && p.job.error) return `<span class="failed">${p.job.step} failed</span>` +
    ` <button class="link" data-action="details" data-name="${esc(p.name)}">Details</button>`;
  const n = p.exports.length, tip = esc(exportLines(p.exports).join("\n") || `Exported to ${p.export_to}`);
  return `${p.done} / ${p.images} done` + (!p.exported ? ""
    : p.changed ? `<span class="state changed" title="${tip}">Changed since export</span>`
    : `<span class="state exported" title="${tip}">Exported${n > 1 ? ` ${n}×` : ""}</span>`);
}

// Being prepared: its images are still being written, so it cannot be opened yet (an export only reads them).
export const locked = p => p.job && p.job.running && p.job.step !== "export";

const shortSource = s => s.startsWith("http") ? "MinIO" : shortPath(s, "");

function buttons(p) {
  // The row's buttons, shown on hover; none while a step runs.
  const name = esc(p.name);
  return p.job && p.job.running ? "" : `<div class="rowActions">
    <button class="secondary compact" data-action="frames" data-name="${name}" title="How its images are picked and filtered">Frames</button>
    <button class="secondary compact" data-action="annotator" data-name="${name}" title="Which model draws its boxes, and its threshold">Annotator</button>
    <button class="secondary compact danger" data-action="drop" data-name="${name}" title="Delete this collection">Delete</button></div>`;
}

export function renderList(collections) {
  // Draw the list, or a hint when there is no collection yet.
  $("collectionList").innerHTML = collections.length ? table(["Name", "Source", "Media", "Used for", "Progress", ""],
    collections.map(p => [esc(p.name), `<span class="src" data-action="menu" data-name="${esc(p.name)}">${esc(shortSource(p.source))}</span>`,
      p.media, USED_FOR[p.part] || `<span class="muted" title="Chosen at its first export">—</span>`, progress(p), buttons(p)]),
    (r, i) => { const p = collections[i];
      return locked(p) ? `class="running" title="Being prepared; opens when ready"` : `class="open" data-action="open" data-name="${esc(p.name)}"`; })
    : `<p class="muted">No collections yet. Press New collection to start one.</p>`;
}
