// The review page's recording selector: optionally show one recording's images, those of one folder of the export. It
// starts on all of them, and is there only when the collection has several recordings.
import { $, S } from "../lib/state.js";
import { esc, show } from "../lib/ui.js";

export const inRecording = q => !S.recording || q.recording === S.recording;  // whether the selector shows this image

export function recordingLabel(name) {
  // A recording in words, e.g. "r479 / 1 / 0, 2026-12-02"; a folder of plain images by its name.
  const m = name.match(/^([^_]+)_([^_]+)_([^_]+)_vid_(\d\d)(\d\d)(\d\d)_/);
  return m ? `${m[1]} / ${m[2]} / ${m[3]}, 20${m[4]}-${m[5]}-${m[6]}` : name;
}

export const recordings = () => [...new Set(S.queue.map(q => q.recording))].sort();

export function renderRecordings() {
  // The selector's options, each with how many images it keeps in review and export.
  const names = recordings(), kept = S.queue.filter(q => q.status !== "deleted");
  const option = (value, label, n) => `<option value="${esc(value)}" title="${esc(value)}"${value === S.recording ? " selected" : ""}>${esc(label)} (${n})</option>`;
  show($("recording"), names.length > 1);
  $("recording").innerHTML = option("", "All recordings", kept.length) +
    names.map(r => option(r, recordingLabel(r), kept.filter(q => q.recording === r).length)).join("");
}

export function bindRecordings(picked) {
  // Picking a recording, or all, then runs picked; focus goes back to the page, for its shortcuts.
  $("recording").onchange = e => { S.recording = e.target.value; e.target.blur(); picked(); };
}
