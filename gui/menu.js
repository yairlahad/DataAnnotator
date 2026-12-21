// A collection's menu: what it holds (images, formats, sizes, where its images and work are, its videos) and every
// meta field. The review page opens it from the collection's name, the collections page from its source.
import { $, exportLines, request } from "./state.js";
import { openModal } from "./modal.js";

const SOURCE_TAGS = { minio: "MinIO", local: "Local" };  // source type -> its tag

export function collectionCard(cfg, a, back) {
  // The menu's content for a collection (cfg: what /config says) holding a (the server's about); back: a link to the
  // list.
  const p = cfg.collection;
  const join = xs => xs.join(", ");
  const length = a.seconds >= 120 ? `${(a.seconds / 60).toFixed(1)} min` : `${Math.round(a.seconds)} s`;
  const hhmm = t => /^\d{4,6}$/.test(t) ? `${t.slice(0, 2)}:${t.slice(2, 4)}` : t;
  const rows = [
    ["Images", `${a.images} (${a.done} done${a.deleted ? `, ${a.deleted} deleted` : ""})`],
    ["Formats", join(a.formats)],
    ["Resolutions", join(a.sizes)],
    ["Source", a.folders.map(f => `<span class="tag">${SOURCE_TAGS[f.type] || f.type || "?"}</span>` +
       (/^https?:/.test(p.source) ? linkTo(p.source, f.folder) : pathToggle(f.folder))).join("<br>") || p.source],
    ...(p.media === "video" ? [["Duration", length], ["Frame picking", `fixed rate, ${join(a.per_second)} per second`]] : []),
    ["Saved in", p.path],
    ["Exported to", cfg.exported ? [cfg.export_to, ...exportLines(cfg.exports),
      ...(cfg.changed ? [`<b class="changedNote">Changed since this export</b>`] : [])].join("<br>") : "not yet"],
    ["Edited by", join(a.editors) || "nobody yet"],
  ];
  const segments = a.segments.map(s => `${s.segment !== "" ? `${s.segment}` : "video"}${s.time ? ` starts ${hhmm(s.time)}` : ""}`);
  const data = Object.entries(a.data).map(([k, vs]) => [k[0].toUpperCase() + k.slice(1), join(vs)]);
  if (segments.length) data.push(["Segments", segments.join("<br>")]);
  const table = rs => `<table>${rs.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table>`;
  return `${back ? `<a class="link back" href="/">&#8592; All collections</a>` : ""}<h2>${p.name}</h2>${table(rows)}` +
    (data.length ? `<h4>Data</h4>${table(data)}` : "");
}

export async function openCollectionMenu(name) {
  // Ask the server about collection name, then show its menu.
  const base = `/collections/${encodeURIComponent(name)}`;
  const [cfg, about] = await Promise.all([request(`${base}/config`), request(`${base}/about`)]);
  $("collectionCard").innerHTML = collectionCard(cfg, about, false);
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
