// The Annotator dialog of one collection: which annotator draws its boxes, and the settings that annotator lets a
// person change (each annotator file declares them, so a new one brings its own fields). Apply runs it again on the
// images still in review, when anything changed. The dialog is all here: its markup, its data, its sending.
import { $ } from "../lib/state.js";
import { request } from "../api/client.js";
import { bindModal, closeModal, openModal } from "./modal.js";
import { esc, failed } from "../lib/ui.js";

const ID = "annotatorModal";
const label = name => name.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());  // grounding_dino -> Grounding Dino
const url = name => `/collections/${encodeURIComponent(name)}/annotator`;
let choices = [], applied = () => {};  // the annotators offered, with their tunable settings; what to do after Apply

function form() {
  // The dialog's form, made the first time it is needed.
  if (!$(ID)) {
    document.body.insertAdjacentHTML("beforeend", `<div id="${ID}" class="modal"><form class="card form">
      <h2>Annotator</h2>
      <div class="row"><label class="toggle"><span>Annotator</span><select name="annotator"></select></label></div>
      <div class="row tunable"></div>
      <p class="muted small">Apply runs it again on the images still in review: its unchecked boxes are replaced; boxes
        a person approved, edited, rejected or drew, and imported ones, stay.</p>
      <div class="row end"><button type="button" class="secondary cancel">Cancel</button>
        <button class="primary">Apply</button></div></form></div>`);
    bindModal($(ID));
    bind($(ID).querySelector("form"));
  }
  return $(ID).querySelector("form");
}

function fields(name, values = {}) {
  // One number field per tunable setting of the annotator called name, showing values (else its middle).
  const tunable = (choices.find(a => a.name === name) || {}).tunable || {};
  return Object.entries(tunable).map(([key, t]) => `<label class="toggle"><span>${esc(t.label)}</span>
    <input type="number" name="value.${key}" min="${t.min}" max="${t.max}" step="${t.step}" required
      value="${values[key] ?? (t.min + t.max) / 2}"></label>`).join("");
}

function bind(f) {
  // Picking another annotator shows its fields; Apply sends the choice, then runs applied.
  f.querySelector(".cancel").onclick = () => closeModal(ID);
  f.annotator.onchange = () => { f.querySelector(".tunable").innerHTML = fields(f.annotator.value); };
  f.onsubmit = async e => {
    e.preventDefault();
    const values = Object.fromEntries([...f.querySelectorAll("[name^='value.']")].map(el => [el.name.slice(6), +el.value]));
    try {
      await request(url(f.dataset.name), { method: "POST", json: { annotator: f.annotator.value, values } });
    } catch (err) { failed("Could not apply", err); }
    closeModal(ID);
    applied();
  };
}

export async function openAnnotator(name, then) {
  // Open the dialog for the collection called name, showing its annotator and that one's settings; then runs after
  // Apply (e.g. to show it being annotated again).
  let now;
  try { now = await request(url(name)); } catch (err) { return failed("Could not open the annotator", err); }
  const f = form();
  choices = now.choices;
  applied = then || (() => {});
  f.dataset.name = name;
  f.annotator.innerHTML = choices.map(a =>
    `<option value="${esc(a.name)}"${a.name === now.name ? " selected" : ""}>${esc(label(a.name))}</option>`).join("");
  f.querySelector(".tunable").innerHTML = fields(now.name, now.values);
  openModal(ID);
}
