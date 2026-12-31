// A collection's menu: its description, what it holds (fruit, images), its annotator, where its labels are saved and exported, and its recordings, each
// with its link and where its images are read from. The review page opens it from the collection's name, the
// collections page from its source.
import { $, S, exportLines } from "../lib/state.js";
import { newest, request } from "../api/client.js";
import { closeModal, isOpen, openModal } from "./modal.js";
import { actions, esc, failed, shortPath, table } from "../lib/ui.js";

const SOURCE_TAGS = { minio: "MinIO", local: "Local" };  // source type -> its tag
const MAX_TABS = 10;  // recordings shown as tabs (two lines of about five in the menu); more get a selector

function collectionCard(a, back) {
  // The menu's content from what the server says about a collection (its /about); back: a link to the list.
  const join = xs => xs.join(", ");
  const rows = [
    ["Images", `${a.images} (${a.done} done${a.deleted ? `, ${a.deleted} deleted` : ""})`],
    ["Formats", join(a.formats)],
    ["Resolutions", join(a.sizes)],
    ...(a.fruit.length ? [["Fruit", esc(join(a.fruit))]] : []),
    ...(a.media === "video" ? [["Frame picking", `${join(a.per_second)} per second`]] : []),
    ...(Object.keys(a.dropped).length ? [["Filtered out", `${Object.entries(a.dropped).map(([why, n]) => `${n} ${why}`).join(", ")} (under Deleted)`]] : []),
    ["Annotator", esc(a.annotator)],
    ["Labels saved in", a.path],
    ["Exported to", a.exported ? exportedTo(a) : "not yet"],
    ["Edited by", join(a.editors) || "nobody yet"],
  ];
  return `${back ? `<a class="link back" href="/">&#8592; All collections</a>` : ""}<h2>${esc(a.name)}</h2>` +
    (a.description ? `<p class="desc">${esc(a.description)}</p>` : "") + table(null, rows) +
    (a.recordings.length ? `<h4>Recordings</h4>${recordingsTabs(a.recordings, a.exported)}` : "");
}

function recordingsTabs(recordings, exported) {
  // One tab per recording (drone / flight / segment), each opening a table of what that recording is, as its
  // recording.json on the share: its folder in the export (exported or not yet), its link, where its images are read from, where and when, camera,
  // length, flight zone and tags.
  // It opens on the recording picked on the review page, else the first.
  const first = Math.max(0, recordings.findIndex(r => r.recording === S.recording));
  const known = x => x !== null && x !== undefined && x !== "";
  const label = r => [r.drone, r.flight, r.segment].every(known) ? `${r.drone} / ${r.flight} / ${r.segment}` : "Images";
  const tabs = recordings.length > MAX_TABS
    ? `<select class="recordingPick">${recordings.map((r, i) => `<option value="${i}"${i === first ? " selected" : ""}>${esc(label(r))}</option>`).join("")}</select>`
    : recordings.map((r, i) =>
        `<button class="tab${i === first ? " on" : ""}" data-action="tab" data-tab="${i}">${esc(label(r))}</button>`).join("");
  const panels = recordings.map((r, i) => {
    const rows = [
      ["Export folder", esc(r.recording) + (exported ? "" : ` <span class="sub">(not exported yet)</span>`)],
      ["Link", `<span class="tag">${SOURCE_TAGS[r.link.type] || r.link.type}</span>` +
        (r.link.link ? linkTo(r.link.link, r.link.folder) : pathToggle(r.link.folder))],
      ["Images read from", r.images_in.map(f => pathToggle(f.folder) +
        (f.share ? ` <b class="changedNote">on ${f.share}: needs the VPN</b>` : "")).join("<br>")],
      ["Scene", esc(r.scene)], ["Country", esc(r.country)],
      ["Company", esc(r.company)], ["Site", esc(r.site)], ["Field", esc(r.field)],
      ["Started", esc([r.date, r.time].filter(known).join(" ") + (r.local_time ? " UTC" : ""))],
      ["Local time", esc(r.local_time)],
      ["Duration", known(r.duration_s) && length(r.duration_s)],
      ["Camera", r.camera && esc(`${r.camera.type}, ${r.camera.resolution.join(" × ")}, ${r.camera.fps} fps`)],
      ["Flight zone", r.flight_zone && esc(`${r.flight_zone.zone ?? "?"} of ${r.flight_zone.of}` +
        (r.flight_zone.others.length ? ` (others: ${r.flight_zone.others.join(", ")})` : ""))],
      ["Tags", (r.tags || []).map(t => `${esc((t.at || "").slice(11, 19))} ${esc(t.reason)}`.trim()).join("<br>")],
    ].filter(([, v]) => known(v) && v !== false);
    return `<div class="panel${i === first ? " on" : ""}" data-panel="${i}">${table(null, rows)}</div>`;
  }).join("");
  return `<div class="tabs">${tabs}</div><div class="panels">${panels}</div>`;
}

export async function openCollectionMenu(name, back = false) {
  // Ask the server about collection name, then show its menu; back: with a link to the collections list.
  const current = newest("menu");
  let about;
  try { about = await request(`/collections/${encodeURIComponent(name)}/about`); }
  catch (err) { if (current()) failed(`Could not open ${name}'s menu`, err); return; }
  if (!current()) return;  // another collection's menu was asked for meanwhile
  $("collectionCard").innerHTML = collectionCard(about, back);
  openModal("collectionMenu");
}

export function bindPaths(menu) {
  // A click on a shortened path in the menu shows it whole, again shortens it; a recording's tab, or its choice in
  // the selector, shows that recording.
  const show = i => menu.querySelectorAll("[data-tab], [data-panel]").forEach(x =>
    x.classList.toggle("on", (x.dataset.tab ?? x.dataset.panel) === i));
  actions(menu, {
    path: el => { el.textContent = el.classList.toggle("open") ? el.dataset.full : el.dataset.short; },
    tab: el => show(el.dataset.tab),
  });
  menu.addEventListener("change", e => { if (e.target.matches(".recordingPick")) show(e.target.value); });
}

function exportedTo(a) {
  // Where the collection is exported, then its last export in short (how many in all); hovering it lists the recent ones.
  const lines = exportLines(a.exports), n = a.exports.length;
  const last = `<span class="sub" title="${esc(lines.join("\n"))}">${esc(lines.at(-1))}${n > 1 ? ` · ${n} exports` : ""}</span>`;
  return `${esc(a.export_to)}<br>${last}` + (a.changed ? `<br><b class="changedNote">Changed since this export</b>` : "");
}

function length(seconds) {
  // A video's length in words: minutes from 2 minutes up, else seconds.
  return seconds >= 120 ? `${(seconds / 60).toFixed(1)} min` : `${Math.round(seconds)} s`;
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
