// The choice of an annotator, among those that can find the collection's fruit.
import { esc } from "../lib/ui.js";

export function showAnnotators(box, { name, choices }) {
  // Fill box with the annotators offered, the one called name picked.
  box.innerHTML = `<label class="toggle"><span>Annotator</span><select name="annotator">${choices.map(a =>
    `<option value="${esc(a.name)}"${a.name === name ? " selected" : ""}>${esc(a.label)}</option>`).join("")}</select></label>`;
}

export const annotatorPicked = box => box.querySelector("select").value;
