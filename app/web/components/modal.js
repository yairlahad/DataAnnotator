// Dialogs: every .modal on both pages works the same way. Its card gets a × in the corner, and a click outside it,
// the ×, or Esc (the page passes Esc on, see closeOpen) closes it.
const onClose = {};  // dialog id -> what to do when it closes, e.g. clear a form

export function bindModals() {
  // Give every dialog of the page its × and close it on a click outside its card.
  document.querySelectorAll(".modal").forEach(bindModal);
}

export function bindModal(m) {
  // One dialog's × and its closing on a click outside its card.
  const card = m.querySelector(".card");
  if (!card.querySelector(":scope > .close")) {
    card.insertAdjacentHTML("afterbegin", `<button type="button" class="close" title="Close (Esc)">&times;</button>`);
  }
  m.addEventListener("click", e => { if (e.target === m || e.target.closest(".close")) closeModal(m.id); });
}

export function openModal(id, closed) {
  // Show a dialog; closed runs when it is closed, however that happens.
  onClose[id] = closed;
  document.getElementById(id).classList.add("on");
}

export function closeModal(id) {
  // Hide a dialog that is open and run its closing step.
  const m = document.getElementById(id);
  if (!m.classList.contains("on")) return;
  m.classList.remove("on");
  if (onClose[id]) onClose[id]();
}

export const isOpen = id => document.getElementById(id).classList.contains("on");

export function closeOpen() {
  // Close the dialog that is open, if any (of two, the one in front); true when there was one (so Esc did something).
  const m = [...document.querySelectorAll(".modal.on")].at(-1);
  if (m) closeModal(m.id);
  return !!m;
}

