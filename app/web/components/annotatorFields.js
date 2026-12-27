// The choice of an annotator and the settings it lets a person change (each annotator file declares them, so a new one
// brings its own fields).
import { esc } from "../lib/ui.js";

function tunable({ tunable, values }) {
  // One number field per setting of an annotator, showing its value.
  return Object.entries(tunable).map(([key, t]) => `<label class="toggle"><span>${esc(t.label)}</span>
    <input type="number" name="value.${key}" min="${t.min}" max="${t.max}" step="${t.step}" required
      value="${values[key]}"></label>`).join("");
}

export function showAnnotators(box, { name, choices }) {
  // Fill box with the annotators offered, the one called name picked; picking another shows its settings.
  box.innerHTML = `<label class="toggle"><span>Annotator</span><select name="annotator">${choices.map(a =>
    `<option value="${esc(a.name)}"${a.name === name ? " selected" : ""}>${esc(a.label)}</option>`).join("")}</select></label>
    <span class="row tunable"></span>`;
  const select = box.querySelector("select");
  select.onchange = () => { box.querySelector(".tunable").innerHTML = tunable(choices.find(a => a.name === select.value)); };
  select.onchange();
}

export const annotatorPicked = box => ({  // the annotator picked in box and its settings' values
  annotator: box.querySelector("select").value,
  values: Object.fromEntries([...box.querySelectorAll("[name^='value.']")].map(el => [el.name.slice(6), +el.value])),
});
