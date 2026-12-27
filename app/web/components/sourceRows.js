// The lines of links and folders in a form (collectionForm.js): each with Browse, which opens the computer's
// folder dialog, and a × that removes it.
import { request } from "../api/client.js";
import { actions, esc } from "../lib/ui.js";

export function addRow(rows, value = "") {
  // One more line, ready to type or paste in.
  rows.insertAdjacentHTML("beforeend", `<div class="row"><input name="source" aria-label="Link or folder" value="${esc(value)}"
    placeholder="MinIO link, or a folder on this computer" required>
    <button type="button" class="secondary" data-action="browse">Browse</button>
    <button type="button" class="secondary remove" data-action="remove" title="Remove this source">&#10005;</button></div>`);
  rows.lastElementChild.querySelector("input").focus();
}

export function bindRows(rows, add, error) {
  // The lines' buttons, and add, the button for one more line; error is the element that says what went wrong.
  add.onclick = () => addRow(rows);
  actions(rows, { browse: el => browse(el.parentElement, error), remove: el => el.parentElement.remove() });
}

async function browse(row, error) {
  // Pick a line's folder in the computer's own folder dialog; cancelling keeps what was there.
  try {
    const { path } = await request("/pick-folder", { method: "POST" });
    if (path) row.querySelector("input").value = path;
  } catch (err) { error.textContent = err.message; }
}

export const places = rows => [...rows.querySelectorAll("input")].map(i => i.value);  // what the lines hold
