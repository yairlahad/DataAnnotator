// The header's Export and Complete all buttons. Export (exportFlow.js) is offered once an image is done;
// Complete all finishes every image still in review in one go (a shortcut, maybe removed later).
import { $, S, exportLines, lock } from "../lib/state.js";
import { api, loadQueue, open } from "../api/collection.js";
import { dialog } from "./dialog.js";
import { exporter } from "./exportFlow.js";
import { failed } from "../lib/ui.js";

let flow;  // the open collection's export
const finished = q => q.status === "done" || q.status === "deleted";
const doneCount = () => S.queue.filter(q => q.status === "done").length;

export function refreshExport() {
  // The buttons' state from the image list and the collection: exported, exporting, none done yet, or ready.
  const b = $("export"), left = S.queue.filter(q => !finished(q)).length, done = doneCount(), job = S.cfg && S.cfg.job;
  const exporting = job && job.running && job.step === "export";
  b.disabled = exporting || !done || (job && job.running);
  b.textContent = exporting ? "Exporting…" : "Export";
  b.classList.toggle("exported", S.cfg.exported && !S.cfg.changed);
  b.classList.toggle("changed", S.cfg.exported && S.cfg.changed);
  b.title = !done ? "No image is done yet" : S.cfg.changed ? "Changed since the last export: export again to update it"
    : S.cfg.exported ? exportLines(S.cfg.exports).join("\n") || `Exported to ${S.cfg.export_to}`
    : job && job.error ? `${job.step} failed: ${job.error}` : `Export to ${S.cfg.export_to}`;
  $("completeAll").disabled = left === 0 || !!S.locked;
  lock(job && job.running ? `${exporting ? "Exporting" : `${job.step} running`}, editing paused` : "");
}

function startExport() {
  // Export the open collection (exportFlow.js).
  flow.start(S.cfg, doneCount(), S.queue.filter(q => !finished(q)).length);
}

async function completeAll() {
  // Complete every image still in review, after a confirm; then show them done.
  const left = S.queue.filter(q => !finished(q)).length;
  if (!await dialog({ title: `Complete all ${left.toLocaleString()} images?`, text: "Their unchecked boxes are approved as they are.", ok: "Complete all" })) return;
  try {
    await api("/complete-all", { method: "POST" });
    await loadQueue();
    if (S.rec) open(S.rec.id);
  } catch (err) { failed("Could not complete", err); }
}

export function bindExport() {
  // Wire the buttons and pick up an export already running (e.g. after a reload).
  flow = exporter(S.collection, cfg => { S.cfg = cfg; refreshExport(); });
  $("export").onclick = startExport;
  $("completeAll").onclick = completeAll;
  refreshExport();
  if (S.cfg.job && S.cfg.job.running) flow.follow();
}
