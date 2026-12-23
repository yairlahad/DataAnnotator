// Small building blocks both pages draw with: safe text, tables, click actions, short paths, error notices.
import { dialog } from "../components/dialog.js";

const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ENTITIES[c]);  // text made safe inside HTML

export function table(head, rows, attrs = () => "") {
  // A table: head is a list of header cells (HTML) or null for none, rows a list of lists of cells (HTML); attrs(row,
  // i) adds attributes to a row's <tr>, e.g. its class and data.
  const thead = head ? `<thead><tr>${head.map(h => h.startsWith("<th") ? h : `<th>${h}</th>`).join("")}</tr></thead>` : "";
  return `<table>${thead}<tbody>${rows.map((r, i) => `<tr ${attrs(r, i)}>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

export function actions(root, handlers) {
  // Clicks inside root on an element with data-action="name" run handlers[name](element, event); the innermost such
  // element wins, so a link inside a clickable row runs the link's action.
  root.addEventListener("click", e => {
    const el = e.target.closest("[data-action]");
    if (el && root.contains(el) && handlers[el.dataset.action]) handlers[el.dataset.action](el, e);
  });
}

export function shortPath(path, lead = "…/") {
  // A long path by its last two levels, e.g. "…/flight/r433"; the path itself when it is that short.
  const parts = path.split("/");
  return parts.length > 2 ? lead + parts.slice(-2).join("/") : path;
}

export const failed = (title, err) => dialog({ title, text: err.message, cancel: null });  // tell the person what failed

export const show = (el, on) => { el.hidden = !on; };  // show or hide an element
