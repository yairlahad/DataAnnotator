// Talking to the server: load the image list and an image, save the open image.
import { $, S, editable } from "../lib/state.js";
import { newest, request } from "./client.js";
import { fit, render } from "../editor/canvas.js";
import { renderCurrent } from "../components/current.js";
import { renderImages } from "../components/imageTable.js";

export const api = (path, opts) => request(`/collections/${S.collection}` + path, opts);  // the open collection's part of the API

let saving = Promise.resolve();  // the last save sent: the next one waits for it, so saves reach the server in order

export async function save() {
  // Send the open image's boxes, status and threshold as they are now; the server stamps who changed what. Saves go one at a
  // time, and the server's copy replaces ours only if nothing changed meanwhile, so a slow save never undoes a newer edit.
  const edit = ++S.edits, id = S.rec.id;
  const json = { annotations: S.rec.annotations, status: S.rec.status, threshold: S.rec.threshold };
  flash("saving…");
  const sent = saving.then(() => api(`/images/${id}`, { method: "PUT", json }));
  saving = sent.catch(() => {});
  let saved;
  try { saved = await sent; } catch (err) { return flash(`not saved: ${err.message}`, 6000); }
  if (edit === S.edits) flash("saved", 1500);  // a newer edit's save shows its own
  if (S.cfg.exported) S.cfg.changed = true;  // the export no longer matches (the server re-checks on reload)
  if (edit !== S.edits || S.rec.id !== id) return;
  if (!S.drag) S.rec = saved;
  await refreshRow(id);
  renderCurrent();
  render();
}

let flashTimer;

function flash(text, ms) {
  // A short note in the top bar; with ms, it clears after that long.
  clearTimeout(flashTimer);
  $("saved").textContent = text;
  if (ms) flashTimer = setTimeout(() => { $("saved").textContent = ""; }, ms);
}

async function refreshRow(id) {
  // The saved image's line of the table, fresh from the server (doubt, state), without reloading the whole list.
  const fresh = await api(`/images/${id}/row`), i = S.queue.findIndex(q => q.id === id);
  if (i >= 0) S.queue[i] = fresh;
  renderImages();
}

export async function restoreImage(id) {
  // A deleted image back in review; reopen it when it is the one on screen.
  if (!editable()) return;
  await api(`/images/${id}/restore`, { method: "POST" });
  await loadQueue();
  if (S.rec && S.rec.id === id) open(id);
}

export async function loadQueue() {
  // The image list, most doubtful first when the page opens; later reloads keep that order, so it does not jump.
  const current = newest("queue"), fresh = await api("/images");
  if (!current()) return;  // a newer reload is on its way
  const pos = new Map(S.queue.map((q, i) => [q.id, i]));
  const at = q => pos.has(q.id) ? pos.get(q.id) : Infinity;
  S.queue = S.queue.length ? fresh.sort((p, q) => at(p) - at(q)) : fresh;
  renderImages();
}

export async function open(id) {
  // Show one image with its boxes, fitted to the window; the address keeps it, so a reload opens it again.
  const current = newest("image"), rec = await api(`/images/${id}`);
  if (!current()) return;  // another image was opened meanwhile
  S.rec = rec;
  if ((S.rec.status === "deleted") !== (S.filter === "deleted")) S.filter = S.rec.status === "deleted" ? "deleted" : "active";  // its row in view
  if (S.recording && !S.queue.some(q => q.id === id && q.recording === S.recording)) S.recording = "";  // its recording too
  history.replaceState(null, "", `#${id}`);
  S.sel = -1; S.preview = null; S.undo = []; S.redo = []; S.list = null;
  const img = S.img = new Image();
  img.onload = () => { if (S.img === img) { fit(); render(); renderCurrent(); } };  // not a picture since replaced
  S.img.src = `/api/collections/${S.collection}/images/${id}/file`;
  renderImages();
}
