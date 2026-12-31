// Collections page: every collection with its progress, open one, or make a new one (its images are then fetched,
// filtered and annotated in the background, and it opens for review when that is done).
import { bindModals, closeOpen } from "../components/modal.js";
import { dialog } from "../components/dialog.js";
import { bindPaths, openCollectionMenu } from "../components/collectionMenu.js";
import { $ } from "../lib/state.js";
import { newest, request } from "../api/client.js";
import { actions, failed } from "../lib/ui.js";
import { setChoices } from "../components/fields.js";
import { renderList } from "../components/collectionList.js";
import { bindForm, fillForm, openEdit, openNew } from "../components/collectionForm.js";
import { exporter } from "../components/exportFlow.js";

const POLL_MS = 2000;  // how often the list refreshes while a collection is being prepared
let polling = null, shown = [];  // the refresh timer; the collections as last listed

async function load() {
  // Draw the collection list; keep refreshing it while a collection is being prepared.
  const current = newest("list"), answer = await request("/collections");
  if (!current()) return;  // a newer refresh is on its way
  shown = answer.collections;
  setChoices(answer);
  fillForm(answer);
  renderList(shown);
  clearTimeout(polling);
  if (shown.some(p => p.job && p.job.running)) polling = setTimeout(load, POLL_MS);
}

async function checkExports() {
  // Collections whose export was deleted from the training data are no longer exported: asked once the list is shown,
  // since the share may be slow. Out of reach, nothing changes.
  const { forgotten } = await request("/exports/check", { method: "POST" }).catch(() => ({ forgotten: [] }));
  if (forgotten.length) load();
}

const find = name => shown.find(p => p.name === name);

async function drop(name) {
  // Delete a collection after asking: its config and review work go; the images on disk stay.
  if (!await dialog({ title: `Delete ${name}?`, text: "Its boxes and review work will be lost. The source images on disk will stay.", ok: "Delete", danger: true })) return;
  try { await request(`/collections/${encodeURIComponent(name)}`, { method: "DELETE" }); } catch (err) { failed("Could not delete", err); }
  load();
}

function details(name) {
  // A failed step's last lines, in full.
  const p = find(name);
  dialog({ title: `${name}: ${p.job.step} failed`, detail: p.job.error, ok: "Close", cancel: null });
}

bindModals();
bindPaths($("collectionMenu"));
bindForm({ saved: load, drop });
$("newCollection").onclick = openNew;
document.addEventListener("keydown", e => { if (e.key === "Escape") closeOpen(); });
actions($("collectionList"), {
  open: el => { location.href = `/?collection=${encodeURIComponent(el.dataset.name)}`; },
  menu: el => { if (!el.closest("tr.running")) openCollectionMenu(el.dataset.name); },
  exports: el => { const p = find(el.dataset.name); exporter(p.name, load).start(p, p.done, p.images - p.done); },
  edit: el => openEdit(el.dataset.name),
  details: el => details(el.dataset.name),
});
await load();
checkExports();
if (location.hash === "#new") openNew();  // a link straight to the form
