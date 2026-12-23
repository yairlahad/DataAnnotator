// A collection's menu: what it holds (images, formats, sizes, where its images and work are, its videos) and every
// meta field. The review page opens it from the collection's name, the collections page from its source.
import { $, S, exportLines } from "../lib/state.js";
import { newest, request } from "../api/client.js";
import { closeModal, isOpen, openModal } from "./modal.js";
import { actions, esc, shortPath, table } from "../lib/ui.js";

const SOURCE_TAGS = { minio: "MinIO", local: "Local" };  // source type -> its tag
const DATA_FIRST = ["fruit", "scene", "country"];  // the most telling meta fields, listed first under Data

function collectionCard(a, back) {
  // The menu's content from what the server says about a collection (its /about); back: a link to the list.
  const join = xs => xs.join(", ");
  const length = a.seconds >= 120 ? `${(a.seconds / 60).toFixed(1)} min` : `${Math.round(a.seconds)} s`;
  const hhmm = t => /^\d{4,6}$/.test(t) ? `${t.slice(0, 2)}:${t.slice(2, 4)}` : t;
  const { video = [], ...meta } = a.data;  // a video's name goes up with the videos, not under Data
  const rows = [
    ["Images", `${a.images} (${a.done} done${a.deleted ? `, ${a.deleted} deleted` : ""})`],
    ["Formats", join(a.formats)],
    ["Resolutions", join(a.sizes)],
    ["Source", a.folders.map(f => `<span class="tag">${SOURCE_TAGS[f.type] || f.type || "?"}</span>` +
       (/^https?:/.test(a.source) ? linkTo(a.source, f.folder) : pathToggle(f.folder))).join("<br>") || a.source],
    ...(a.media === "video" ? [["Videos", video.map(esc).join("<br>")], ["Duration", length], ["Frame picking", `fixed rate, ${join(a.per_second)} per second`]] : []),
    ...(Object.keys(a.dropped).length ? [["Filtered out", `${Object.entries(a.dropped).map(([why, n]) => `${n} ${why}`).join(", ")} (under Deleted)`]] : []),
    ["Images read from", a.images_in.map(f => pathToggle(f.folder) +
       (f.share ? ` <b class="changedNote">on ${f.share}: needs the VPN</b>` : "")).join("<br>")],
    ["Labels saved in", a.path],
    ["Exported to", a.exported ? [a.export_to, ...exportLines(a.exports),
      ...(a.changed ? [`<b class="changedNote">Changed since this export</b>`] : [])].join("<br>") : "not yet"],
    ["Edited by", join(a.editors) || "nobody yet"],
  ];
  const segments = a.segments.map(s => `${s.segment !== "" ? `${s.segment}` : "video"}${s.time ? ` starts ${hhmm(s.time)}` : ""}`);
  const rank = k => DATA_FIRST.includes(k) ? DATA_FIRST.indexOf(k) : DATA_FIRST.length;
  const data = Object.entries(meta).sort(([a], [b]) => rank(a) - rank(b)).map(([k, vs]) => [esc(k[0].toUpperCase() + k.slice(1)), esc(join(vs))]);
  if (segments.length) data.push(["Segments", segments.map(esc).join("<br>")]);
  return `${back ? `<a class="link back" href="/">&#8592; All collections</a>` : ""}<h2>${esc(a.name)}</h2>${table(null, rows)}` +
    (data.length ? `<h4>Data</h4>${table(null, data)}` : "");
}

export async function openCollectionMenu(name, back = false) {
  // Ask the server about collection name, then show its menu; back: with a link to the collections list.
  const current = newest("menu"), about = await request(`/collections/${encodeURIComponent(name)}/about`);
  if (!current()) return;  // another collection's menu was asked for meanwhile
  $("collectionCard").innerHTML = collectionCard(about, back);
  openModal("collectionMenu");
}

export function bindPaths(menu) {
  // A click on a shortened path in the menu shows it whole, again shortens it.
  actions(menu, { path: el => { el.textContent = el.classList.toggle("open") ? el.dataset.full : el.dataset.short; } });
}

function linkTo(url, folder) {
  // A web source (e.g. a MinIO console link): its folder's last two levels, opening the link in a new tab.
  return `<a class="path" href="${esc(url)}" target="_blank" title="${esc(url)}">${esc(shortPath(folder))}</a>`;
}

function pathToggle(path) {
  // A long path shown by its last two folders; a click opens it in full to the right (scroll sideways), again closes it.
  const short = esc(shortPath(path)), full = esc(path);
  return `<span class="path" data-action="path" data-short="${short}" data-full="${full}" title="${full}">${short}</span>`;
}

export function renderCollection() {
  // The review page's collection name in the top bar.
  $("collectionName").textContent = S.cfg.collection.name;
}

export const collectionOpen = () => isOpen("collectionMenu");
export const closeCollection = () => closeModal("collectionMenu");

export function bindCollectionName() {
  // The review page's collection name opens its menu, with a way back to the list.
  $("collectionName").addEventListener("click", () => openCollectionMenu(S.collection, true));
  bindPaths($("collectionMenu"));
}
