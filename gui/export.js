// The header's Export and Complete all buttons. Export is offered only once every image is done or deleted, and
// only once; Complete all finishes every image still in review in one go (a shortcut, maybe removed later).
import { $, S, exportLines, lock } from "./state.js";
import { api, loadQueue, open } from "./api.js";
import { closeModal, openModal } from "./modal.js";
import { dialog } from "./dialog.js";

const POLL_MS = 2000;  // how often a running export is checked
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

async function follow() {
  // Check the export until it ends, then show the result.
  S.cfg = await api("/config");
  refreshExport();
  if (S.cfg.job && S.cfg.job.running) return setTimeout(follow, POLL_MS);
  if (S.cfg.job && S.cfg.job.error) dialog({ title: "Export failed", text: S.cfg.job.error.replace(/^\w+ stopped: /m, ""), cancel: null });
  else if (S.cfg.exported) dialog({ title: "Exported", text: `To ${S.cfg.export_to}`, cancel: null });
}

async function run(again) {
  // Start the export (again: "new" or "replace" for an exported collection), then follow it.
  closeModal("reexportModal");
  try {
    await api("/export", { method: "POST", json: again ? { again } : {} });
    S.cfg.job = { step: "export", running: true, line: "" };
    refreshExport();
    setTimeout(follow, 300);
  } catch (err) { dialog({ title: "Could not export", text: err.message, cancel: null }); }
}

async function startExport() {
  // First export after a confirm; an exported collection asks how to export it again.
  if (S.cfg.exported) {
    $("reexportOld").textContent = S.cfg.export_to;
    $("reexportHistory").innerHTML = exportLines(S.cfg.exports).map(l => `<div>${l}</div>`).join("");
    return openModal("reexportModal");
  }
  const n = S.queue.filter(q => q.status === "done").length;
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
  } catch (err) { dialog({ title: "Could not complete", text: err.message, cancel: null }); }
}

export function bindExport() {
  // Wire the buttons and pick up an export already running (e.g. after a reload).
  $("export").onclick = startExport;
  $("completeAll").onclick = completeAll;
  $("reexportReplace").onclick = () => run("replace");
  $("reexportNew").onclick = () => run("new");
  refreshExport();
  if (S.cfg.job && S.cfg.job.running) setTimeout(follow, POLL_MS);
}
