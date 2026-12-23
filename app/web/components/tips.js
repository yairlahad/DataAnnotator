// Tooltips: any element with data-tip shows it next to the mouse at once, and the words the review page explains.
import { $ } from "../lib/state.js";
import { show } from "../lib/ui.js";

export const TIPS = {
  doubt: "% of unchecked boxes the model is unsure of",
  status: "Where the image stands: new, editing, done or deleted",
  reason: "Why the image was deleted; a copy links to the frame it repeats",
};

function showTip(e) {
  // The hovered element's data-tip next to the mouse, or no tip.
  const el = e.target.closest && e.target.closest("[data-tip]"), tip = $("tip");
  show(tip, !!el);
  if (!el) return;
  tip.textContent = el.dataset.tip;
  tip.style.left = Math.min(e.clientX + 12, innerWidth - tip.offsetWidth - 8) + "px";
  tip.style.top = Math.min(e.clientY + 16, innerHeight - tip.offsetHeight - 8) + "px";
}

export const bindTips = () => document.addEventListener("mousemove", showTip);
