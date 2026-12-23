// A collection's menu: what it holds (images, formats, sizes, where its images and work are, its videos) and every
// meta field. The review page opens it from the collection's name, the collections page from its source.
import { $, exportLines, newest, request } from "./state.js";
import { openModal } from "./modal.js";

const SOURCE_TAGS = { minio: "MinIO", local: "Local" };  // source type -> its tag

function collectionCard(a, back) {
  // The menu's content from what the server says about a collection (its /about); back: a link to the list.
  const join = xs => xs.join(", ");
  const length = a.seconds >= 120 ? `${(a.seconds / 60).toFixed(1)} min` : `${Math.round(a.seconds)} s`;
  const hhmm = t => /^\d{4,6}$/.test(t) ? `${t.slice(0, 2)}:${t.slice(2, 4)}` : t;
  const rows = [
    ["Images", `${a.images} (${a.done} done${a.deleted ? `, ${a.deleted} deleted` : ""})`],
    ["Formats", join(a.formats)],
    ["Resolutions", join(a.sizes)],
    ["Source", a.folders.map(f => `<span class="tag">${SOURCE_TAGS[f.type] || f.type || "?"}</span>` +
       (/^https?:/.test(a.source) ? linkTo(a.source, f.folder) : pathToggle(f.folder))).join("<br>") || a.source],
    ...(a.media === "video" ? [["Duration", length], ["Frame picking", `fixed rate, ${join(a.per_second)} per second`]] : []),
    ...(Object.keys(a.dropped).length ? [["Filtered out", `${Object.entries(a.dropped).map(([why, n]) => `${n} ${why}`).join(", ")} (under Deleted)`]] : []),
    ["Images read from", a.images_in.map(f => pathToggle(f.folder) +
       (f.share ? ` <b class="changedNote">on ${f.share}: needs the VPN</b>` : "")).join("<br>")],
    ["Labels saved in", a.path],
    ["Exported to", a.exported ? [a.export_to, ...exportLines(a.exports),
      ...(a.changed ? [`<b class="changedNote">Changed since this export</b>`] : [])].join("<br>") : "not yet"],
    ["Edited by", join(a.editors) || "nobody yet"],
  ];
  const segments = a.segments.map(s => `${s.segment !== "" ? `${s.segment}` : "video"}${s.time ? ` starts ${hhmm(s.time)}` : ""}`);
  const data = Object.entries(a.data).map(([k, vs]) => [k[0].toUpperCase() + k.slice(1), join(vs)]);
  if (segments.length) data.push(["Segments", segments.join("<br>")]);
  const table = rs => `<table>${rs.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>`;
  return `${back ? `<a class="link back" href="/">&#8592; All collections</a>` : ""}<h2>${a.name}</h2>${table(rows)}` +
    (data.length ? `<h4>Data</h4>${table(data)}` : "");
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
  menu.addEventListener("click", e => {
    const path = e.target.closest("span.path");
    if (!path) return;
    const open = path.classList.toggle("open");
    path.textContent = open ? path.dataset.full : path.dataset.short;
  });
}

function linkTo(url, folder) {
  // A web source (e.g. a MinIO console link): its folder's last two levels, opening the link in a new tab.
  const parts = folder.split("/"), short = parts.length > 2 ? "…/" + parts.slice(-2).join("/") : folder;
  return `<a class="path" href="${url}" target="_blank" title="${url}">${short}</a>`;
}

function pathToggle(path) {
  // A long path shown by its last two folders; a click opens it in full to the right (scroll sideways), again closes it.
  const parts = path.split("/"), short = parts.length > 2 ? "…/" + parts.slice(-2).join("/") : path;
  return `<span class="path" data-short="${short}" data-full="${path}" title="${path}">${short}</span>`;
}
