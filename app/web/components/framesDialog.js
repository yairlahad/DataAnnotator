// The Frames dialog of one collection: a video's frame picking (not for images) and the image filters. Apply runs
// only what the change needs (see gui/server.py).
import { $ } from "../lib/state.js";
import { request } from "../api/client.js";
import { closeModal, openModal } from "./modal.js";
import { failed, show } from "../lib/ui.js";
import { filters, filtersOn, picking } from "./fields.js";

const form = () => $("framesForm");

export function openFrames(p) {
  // Open the dialog for collection p (its list entry). Images have no frame rate, so their dialog is shorter; its top
  // stays where a video's centred one is, so the dialog does not jump between the two.
  const video = p.media === "video", modal = $("framesModal");
  form().dataset.name = p.name;
  form().querySelector(".filters").innerHTML = filters(p.filters);
  form().querySelector(".picking").innerHTML = picking(p.per_second[0]);
  form().querySelectorAll(".video").forEach(el => show(el, true));
  modal.classList.remove("pinned");
  openModal("framesModal");
  if (video) return;
  modal.style.setProperty("--top", `${form().getBoundingClientRect().top}px`);
  modal.classList.add("pinned");
  form().querySelector(".picking").innerHTML = "";
  form().querySelectorAll(".video").forEach(el => show(el, false));
}

export function bindFrames(applied) {
  // Apply sends the chosen rate (videos) and filters; applied runs after, to show the collection being prepared.
  $("cancelFrames").onclick = () => closeModal("framesModal");
  form().onsubmit = async e => {
    e.preventDefault();
    const name = form().dataset.name, rate = form().per_second ? +form().per_second.value : undefined;
    try {
      await request(`/collections/${encodeURIComponent(name)}/prepare`, { method: "POST", json: { per_second: rate, filters: filtersOn(form()) } });
    } catch (err) { failed("Could not apply", err); }
    closeModal("framesModal");
    applied();
  };
}
