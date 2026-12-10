// Talking to the server: load the image list and an image, save the open image.
import { $, S } from "./state.js";
import { fit, render } from "./canvas.js";
import { renderCurrent, renderImages } from "./panels.js";

export async function api(path, opts) {
  // JSON from the server's API.
  const r = await fetch("/api" + path, opts);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function save() {
  // Send the open image's boxes and status; the server stamps who changed what. The server's copy replaces
  // ours only if nothing changed meanwhile, so a slow save never undoes a newer edit.
  const edit = ++S.edits, id = S.rec.id;
  flash("saving…");
  const saved = await api(`/images/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ annotations: S.rec.annotations, status: S.rec.status }) });
  if (edit !== S.edits || S.rec.id !== id) return;
  if (!S.drag) S.rec = saved;
  flash("saved", 1500);
  await loadQueue();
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

export async function loadQueue() {
  // The image list, most doubtful first when the page opens; later reloads keep that order, so it does not jump.
  const fresh = await api("/images"), pos = new Map(S.queue.map((q, i) => [q.id, i]));
  const at = q => pos.has(q.id) ? pos.get(q.id) : Infinity;
  S.queue = S.queue.length ? fresh.sort((p, q) => at(p) - at(q)) : fresh;
  renderImages();
}

export async function open(id) {
  // Show one image with its boxes, fitted to the window; the address keeps it, so a reload opens it again.
  S.rec = await api(`/images/${id}`);
  if ((S.rec.status === "deleted") !== (S.filter === "deleted")) S.filter = S.rec.status === "deleted" ? "deleted" : "all";  // its row in view
  history.replaceState(null, "", `#${id}`);
  S.sel = -1; S.undo = []; S.redo = []; S.list = null;
  S.img = new Image();
  S.img.onload = () => { fit(); render(); renderCurrent(); };
  S.img.src = `/api/images/${id}/file`;
  renderImages();
}
