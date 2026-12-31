// The form of a collection, to make a new one or edit one: its sources (MinIO links or folders), name, description, media,
// task and fruit, a video's frame picking, the image filters and the annotator. An edit cannot change what its images
// are (media, task, fruit), nor drop a source that brought images. Saving then prepares its images as needed.
import { $ } from "../lib/state.js";
import { request } from "../api/client.js";
import { annotatorPicked, showAnnotators } from "./annotatorFields.js";
import { dialog } from "./dialog.js";
import { closeModal, openModal } from "./modal.js";
import { addRow, bindRows, places } from "./sourceRows.js";
import { esc, failed, shortPath, show } from "../lib/ui.js";
import { filters, filtersOn, picking, radios, setFilters, setRadio } from "./fields.js";

const MODAL = "formModal";
const form = () => $("collectionForm");
const url = name => `/collections/${encodeURIComponent(name)}`;
let annotators = {}, withBoxes = {};  // fruit -> the annotators that can find it, for raw images and for annotated ones
let edited = null;  // the settings of the collection being edited, null for a new one

const offer = () => showAnnotators($("formAnnotator"),  // those of the fruit and media picked
  (form().media.value === "annotated" ? withBoxes : annotators)[form().fruit.value]);
const videoFields = () => show($("videoOnly"), form().media.value === "video");

export function fillForm({ tasks, fruits, annotators: byFruit, annotators_with_boxes: byFruitWithBoxes }) {
  // The form's choices, once the server has said what they are.
  if ($("kinds").innerHTML) return;
  $("kinds").innerHTML = radios("Media", "media", ["video", "images", ["annotated", "Annotated"]], "video") +
    radios("Task", "task", tasks, tasks[0][0]) + radios("Fruit", "fruit", fruits, fruits[0]);
  $("videoOnly").innerHTML = `<fieldset><legend>Frames</legend><div class="row">${picking()}</div></fieldset>`;
  $("formFilters").innerHTML = filters();
  annotators = byFruit;
  withBoxes = byFruitWithBoxes;
}

function prepare(settings) {
  // The empty form as a new collection's (settings null) or as an edit's: its title, buttons and what is locked.
  edited = settings;
  form().reset();
  form().classList.toggle("editing", !!settings);
  $("formTitle").textContent = settings ? "Edit collection" : "New collection";
  $("submitForm").textContent = settings ? "Save" : "Create";
  $("sources").innerHTML = $("knownSources").innerHTML = $("formError").textContent = "";
  $("kinds").querySelectorAll("fieldset").forEach(f => { f.disabled = !!settings; });
  form().elements.name.disabled = !!settings && settings.exported;
  show($("nameNote"), !!settings && settings.exported);
  show($("editNote"), !!settings);
  show($("deleteCollection"), !!settings);
}

export function openNew() {
  // Open the form empty, with one source line.
  prepare(null);
  offer();
  videoFields();
  openModal(MODAL);
  addRow($("sources"));
}

export async function openEdit(name) {
  // Open the form with a collection's settings. A source that brought images is a fixed line; one that brought none
  // (e.g. a wrong link) can be fixed or removed.
  let now;
  try { now = await request(`${url(name)}/settings`); } catch (err) { return failed("Could not open its settings", err); }
  prepare(now);
  const { elements } = form();
  elements.name.value = now.name;
  elements.description.value = now.description;
  for (const key of ["media", "task", "fruit", "per_second"]) setRadio(form(), key, now[key]);
  setFilters(form(), now.filters);
  showAnnotators($("formAnnotator"), now.annotators);
  videoFields();
  $("knownSources").innerHTML = now.sources.filter(s => s.images).map(known).join("");
  now.sources.filter(s => !s.images).forEach(s => addRow($("sources"), s.place));
  openModal(MODAL);
}

function known(s) {
  // A source that brought images, as a line that cannot be changed.
  return `<div class="known" title="${esc(s.label)}"><span>${esc(shortPath(s.label))}</span>` +
    `<span class="muted">${s.images.toLocaleString()} images</span></div>`;
}

function filled() {
  // What the form holds, as the server takes it.
  const { name, description } = form().elements;
  const rate = form().media.value === "video" && form().per_second.value;
  return { name: name.value, description: description.value, sources: places($("sources")), ...(rate ? { per_second: +rate } : {}),
    filters: filtersOn(form()), annotator: annotatorPicked($("formAnnotator")) };
}

async function send() {
  // Make the collection, or save the edit; false when the person took it back.
  const fields = filled();
  if (!edited) {
    const { media, task, fruit } = form();
    await request("/collections", { method: "POST", json: { ...fields, media: media.value, task: task.value, fruit: fruit.value } });
    return true;
  }
  if (fields.per_second && fields.per_second !== edited.per_second && !await dialog({ title: "Change the frame rate?",
    text: "Frames no longer picked are removed, with any work done on them.", ok: "Change it", danger: true })) return false;
  const old = edited.sources.filter(s => s.images).map(s => s.place);
  await request(url(edited.name), { method: "PATCH", json: { ...fields, sources: [...old, ...fields.sources] } });
  return true;
}

export function bindForm({ saved, drop }) {
  // The form's buttons; saved runs once a collection is made or edited, drop(name) deletes the one being edited.
  $("cancelForm").onclick = () => closeModal(MODAL);
  $("deleteCollection").onclick = () => { closeModal(MODAL); drop(edited.name); };
  bindRows($("sources"), $("addSource"), $("formError"));
  form().addEventListener("change", e => {
    videoFields();
    if (["fruit", "media"].includes(e.target.name)) offer();
  });
  form().onsubmit = async e => {
    e.preventDefault();
    try {
      if (!await send()) return;
      closeModal(MODAL);
      saved();
    } catch (err) { $("formError").textContent = err.message; }
  };
}
