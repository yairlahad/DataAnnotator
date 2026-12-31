// The page's own message dialog, used for every question and notice on both pages instead of the browser's
// confirm() and alert(): a component drawn from its props, answering with a promise.
import { bindModal, closeModal, openModal } from "./modal.js";

const ID = "dialogModal";

function mount() {
  // The dialog's element, made once per page.
  let m = document.getElementById(ID);
  if (m) return m;
  document.body.insertAdjacentHTML("beforeend", `<div id="${ID}" class="modal"><div class="card">
    <h2></h2><p class="text"></p><pre class="detail"></pre><label class="toggle"><span></span><input type="checkbox"></label>
    <div class="choices"></div>
    <div class="buttons"><button type="button" class="secondary no"></button><button type="button" class="primary yes"></button></div>
    </div></div>`);
  m = document.getElementById(ID);
  bindModal(m);
  return m;
}

export function dialog({ title, text = "", detail = "", choices = null, ok = "OK", cancel = "Cancel", danger = false, option = null }) {
  // Show a message. Resolves true on ok, false on cancel, ×, Esc or a click outside. detail: long text (e.g. an
  // error's log) in a scrolling box. choices: [{value, label, note, primary}] buttons instead of ok / cancel, resolving
  // the value picked. cancel: null for a notice with one button; danger paints ok red, for what cannot be undone.
  // option: a switch above the buttons, {label, on}; its on is kept as picked, and the answers wait until it is on.
  const m = mount(), yes = m.querySelector(".yes"), no = m.querySelector(".no"), list = m.querySelector(".choices");
  m.querySelector("h2").textContent = title;
  m.querySelector(".text").textContent = text;
  m.querySelector(".detail").textContent = detail;
  list.replaceChildren(...(choices || []).map(choice));
  m.querySelector(".buttons").hidden = !!choices;
  yes.textContent = ok;
  yes.classList.toggle("danger", danger);
  no.textContent = cancel || "";
  no.hidden = !cancel;
  const toggle = m.querySelector(".toggle"), box = toggle.querySelector("input");
  const answers = [yes, ...list.querySelectorAll("button")];
  const allow = () => answers.forEach(b => { b.disabled = !!option && !option.on; });
  toggle.hidden = !option;
  toggle.querySelector("span").textContent = option ? option.label : "";
  box.checked = !!option && option.on;
  box.onchange = () => { option.on = box.checked; allow(); };
  allow();
  return new Promise(resolve => {
    let answer = false;
    const pick = value => { answer = value; closeModal(ID); };
    yes.onclick = () => pick(true);
    no.onclick = () => closeModal(ID);
    list.onclick = e => { const b = e.target.closest("button"); if (b) pick(b.dataset.value); };
    openModal(ID, () => resolve(answer));
    (option && !option.on ? box : choices ? list.querySelector("button") : yes).focus();
  });
}

function choice({ value, label, note = "", primary = false }) {
  // One choice's row: its button and what it does.
  const row = document.createElement("div");
  row.className = "choice";
  row.innerHTML = `<button type="button" class="${primary ? "primary" : "secondary"}"></button><span class="muted small"></span>`;
  Object.assign(row.querySelector("button"), { textContent: label }).dataset.value = value;
  row.querySelector("span").textContent = note;
  return row;
}
