// The header's Export and Complete all buttons. Export is offered only once every image is done or deleted, and
// only once; Complete all finishes every image still in review in one go (a shortcut, maybe removed later).
import { $, S, exportLines, lock } from "../lib/state.js";
import { api, loadQueue, open } from "../api/collection.js";
import { dialog } from "./dialog.js";
import { failed } from "../lib/ui.js";

const POLL_MS = 2000;  // how often a running export is checked
const CLASH = "already in the training data";  // how an export stopped by images already there starts its reason (core/duplicates.py)
const finished = q => q.status === "done" || q.status === "deleted";

export function refreshExport() {
  // The buttons' state from the image list and the collection: exported, exporting, not finished, or ready.
  const b = $("export"), left = S.queue.filter(q => !finished(q)).length, job = S.cfg && S.cfg.job;
  const exporting = job && job.running && job.step === "export";
  b.disabled = exporting || left > 0 || (job && job.running);
  b.textContent = exporting ? "Exporting…" : "Export";
  b.classList.toggle("exported", S.cfg.exported && !S.cfg.changed);
  b.classList.toggle("changed", S.cfg.exported && S.cfg.changed);
  b.title = left ? `${left.toLocaleString()} images are not done yet` : S.cfg.changed ? "Changed since the last export: export again to update it"
    : S.cfg.exported ? exportLines(S.cfg.exports).join("\n") || `Exported to ${S.cfg.export_to}`
    : job && job.error ? `${job.step} failed: ${job.error}` : `Export to ${S.cfg.export_to}`;
  $("completeAll").disabled = left === 0 || !!S.locked;
  lock(job && job.running ? `${exporting ? "Exporting" : `${job.step} running`}, editing paused` : "");
}

async function follow(again) {
  // Check the export until it ends, then show the result. Stopped by images already in the training data, it offers
  // to export without them (again: how it was started, kept for that second try).
  S.cfg = await api("/config");
  refreshExport();
  if (S.cfg.job && S.cfg.job.running) return setTimeout(() => follow(again), POLL_MS);
  const error = S.cfg.job && S.cfg.job.error && S.cfg.job.error.replace(/^\w+ stopped: /m, "");
  if (error && error.includes(CLASH)) {
    if (await dialog({ title: "Export stopped", detail: error, ok: "Export without them" })) run(again || (S.cfg.exported ? "replace" : undefined), true);
  } else if (error) dialog({ title: "Export failed", detail: error, cancel: null });
  else if (S.cfg.exported) dialog({ title: "Exported", text: `To ${S.cfg.export_to}`, cancel: null });
}

let chosen = "";  // the side picked for a first export, kept for its retries (the config fixes it once it is done)

async function side() {
  // Pool or test: the collection's own once fixed, else the one picked for this export, else asked now ("" if not).
  if (S.cfg.part || chosen) return S.cfg.part || chosen;
  chosen = await dialog({ title: "Pool or test?", text: `Where in the training data it goes, for good: ${S.cfg.export_to}`,
    choices: [{ value: "pool", label: "Pool", note: "Models are trained on it.", primary: true },
              { value: "test", label: "Test", note: "Only for scoring models, never trained on." }] }) || "";
  return chosen;
}

async function run(again, skipExisting = false) {
  // Start the export (again: "replace" for an exported collection; skipExisting: leave out images already in the
  // training data), then follow it.
  const part = await side();
  if (!part) return;
  try {
    await api("/export", { method: "POST", json: { part, ...(again ? { again } : {}), ...(skipExisting ? { skip_existing: true } : {}) } });
    S.cfg.job = { step: "export", running: true, line: "" };
    refreshExport();
    setTimeout(() => follow(again), 300);
  } catch (err) {
    // Its folder is already there though this collection never exported it (e.g. fetched back from the share to rework).
    if (!again && err.message.includes("already exported")) {
      if (await dialog({ title: "Replace it?", text: err.message, ok: "Replace it" })) run("replace", skipExisting);
      return;
    }
    failed("Could not export", err);
  }
}

async function startExport() {
  // First export after a confirm; an exported collection is exported again by replacing its folder.
  if (S.cfg.exported) {
    if (await dialog({ title: "Export again", text: `Already exported to ${S.cfg.export_to}\nLast: ${exportLines(S.cfg.exports).at(-1)}\n`
        + "Its folder is updated with only what changed.", ok: "Replace it" })) run("replace");
    return;
  }
  const n = S.queue.filter(q => q.status === "done").length;
  if (!S.cfg.part) return run();  // a first export asks pool or test, which says where it goes
  if (!await dialog({ title: `Export ${n.toLocaleString()} images?`, text: `With their boxes, to ${S.cfg.export_to}. You can export again later.`, ok: "Export" })) return;
  run();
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
  $("export").onclick = startExport;
  $("completeAll").onclick = completeAll;
  refreshExport();
  if (S.cfg.job && S.cfg.job.running) setTimeout(follow, POLL_MS);
}
