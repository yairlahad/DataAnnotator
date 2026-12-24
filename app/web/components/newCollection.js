// The New collection form: a source (MinIO link or a folder, Browse opens the computer's folder dialog), a name, a
// short description, its media, task, fruit and use, a video's frame picking and the image filters. On Create its images are prepared.
import { $ } from "../lib/state.js";
import { request } from "../api/client.js";
import { closeModal, openModal } from "./modal.js";
import { show } from "../lib/ui.js";
import { filters, filtersOn, picking, radios } from "./fields.js";
import { USED_FOR } from "./collectionList.js";

const form = () => $("newForm");

export function fillNew({ tasks, fruits }) {
  // The form's choices, once the server has said what they are.
  if ($("kinds").innerHTML) return;
  $("kinds").innerHTML = radios("Media", "media", ["video", "images", ["annotated", "Annotated"]], "video") +
    radios("Task", "task", tasks, tasks[0][0]) + radios("Fruit", "fruit", fruits, fruits[0]) +
    radios("Used for", "part", Object.entries(USED_FOR), "pool");
  $("videoOnly").innerHTML = `<fieldset><legend>Frames</legend><div class="row">${picking()}</div></fieldset>`;
  $("newFilters").innerHTML = filters();
}

async function browse() {
  // Pick the source folder in the computer's own folder dialog; cancelling keeps what was there.
  try {
    const { path } = await request("/pick-folder", { method: "POST" });
    if (path) form().source.value = path;
  } catch (err) { $("newError").textContent = err.message; }
}

function clear() {
  // Empty the form once it is closed.
  form().reset();
  $("newError").textContent = "";
}

export const openNew = () => openModal("newModal", clear);

export function bindNew(created) {
  // The form's buttons; created runs once a collection is made.
  $("newCollection").onclick = openNew;
  $("cancelNew").onclick = () => closeModal("newModal");
  $("browse").onclick = browse;
  form().addEventListener("change", () => show($("videoOnly"), form().media.value === "video"));
  form().onsubmit = async e => {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(form()));
    try {
      await request("/collections", { method: "POST", json: { ...fields, filters: filtersOn(form()) } });
      closeModal("newModal");
      created();
    } catch (err) { $("newError").textContent = err.message; }
  };
}
