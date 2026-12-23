// The page's own message dialog, used for every question and notice on both pages instead of the browser's
// confirm() and alert(): a component drawn from its props, answering with a promise.
import { bindModal, closeModal, openModal } from "./modal.js";

const ID = "dialogModal";

function mount() {
  // The dialog's element, made once per page.
  let m = document.getElementById(ID);
  if (m) return m;
  document.body.insertAdjacentHTML("beforeend", `<div id="${ID}" class="modal"><div class="card">
    <h2></h2><p class="text"></p><div class="buttons"><button type="button" class="secondary no"></button>
    <button type="button" class="primary yes"></button></div></div></div>`);
  m = document.getElementById(ID);
  bindModal(m);
  return m;
}

export function dialog({ title, text = "", ok = "OK", cancel = "Cancel", danger = false }) {
  // Show a message; resolves true on ok, false on cancel, ×, Esc or a click outside. cancel: null for a notice with
  // one button; danger paints ok red, for what cannot be undone.
  const m = mount(), yes = m.querySelector(".yes"), no = m.querySelector(".no");
  m.querySelector("h2").textContent = title;
  m.querySelector(".text").textContent = text;
  yes.textContent = ok;
  yes.classList.toggle("danger", danger);
  no.textContent = cancel || "";
  no.hidden = !cancel;
  return new Promise(resolve => {
    let answer = false;
    yes.onclick = () => { answer = true; closeModal(ID); };
    no.onclick = () => closeModal(ID);
    openModal(ID, () => resolve(answer));
    yes.focus();
  });
}
