// Exporting one collection, from its questions (pool or test, replace, leave out images already in the training data)
// to its result: the review page's Export button and the collections page's both run it.
import { exportLines } from "../lib/state.js";
import { request } from "../api/client.js";
import { USED_FOR } from "./collectionList.js";
import { dialog } from "./dialog.js";
import { failed } from "../lib/ui.js";

const POLL_MS = 2000;  // how often a running export is checked
const CLASH = "already in the training data";  // how an export stopped by images already there starts its reason (core/duplicates.py)

export function exporter(name, moved) {
  // The export of the collection called name: start(state, done, left) asks and runs it (state: its export state as
  // the server gives it; done, left: how many images are done, and still in review), follow() picks up one
  // already running. moved(state) runs each time the state is known anew.
  const api = (path, opts) => request(`/collections/${encodeURIComponent(name)}${path}`, opts);
  let option = null;  // the window's "Export only approved frames" switch, there while images are still in review
  let count = 0;  // how many images go out
  let state = {}, chosen = "";  // chosen: the side picked for a first export, kept for its retries (the config fixes it once it is done)

  async function follow(again) {
    // Check the export until it ends, then show the result. Stopped by images already in the training data, it offers
    // to export without them (again: how it was started, kept for that second try).
    state = await api("/config");
    moved(state);
    if (state.job && state.job.running) return setTimeout(() => follow(again), POLL_MS);
    const error = state.job && state.job.error && state.job.error.replace(/^\w+ stopped: /m, "");
    if (error && error.includes(CLASH)) {
      if (await dialog({ title: "Export stopped", detail: error, ok: "Export without them" })) run(again || (state.exported ? "replace" : undefined), true);
    } else if (error) dialog({ title: "Export failed", detail: error, cancel: null });
    else if (state.exported) dialog({ title: "Exported", text: `To ${state.export_to}`, cancel: null });
  }

  function sure(part) {
    // Ask once more before a first export; false goes back to the choice.
    return dialog({ title: `Export to ${USED_FOR[part]}?`, ok: `Export to ${USED_FOR[part]}`, cancel: "Back",
      text: `${count.toLocaleString()} frames will be copied to ${state.export_to.replace("<pool or test>", part)}.` });
  }

  async function side() {
    // Pool or test: the collection's own once fixed, else the one picked for this export, else asked now ("" if not).
    if (state.part || chosen) return state.part || chosen;
    while (!chosen) {
      const picked = await dialog({ title: "Export", text: "Publish collection to the shared annotated data store.", option,
        choices: [{ value: "pool", label: "Pool", note: "Models are trained on it.", primary: true },
                  { value: "test", label: "Test", note: "Only for scoring models, never trained on." }] });
      if (!picked) break;
      if (await sure(picked)) chosen = picked;
    }
    return chosen;
  }

  async function run(again, skipExisting = false) {
    // Start the export (again: "replace" for an exported collection; skipExisting: leave out images already in the
    // training data), then follow it.
    const part = await side();
    if (!part) return;
    try {
      await api("/export", { method: "POST", json: { part, ...(again ? { again } : {}), ...(skipExisting ? { skip_existing: true } : {}),
        ...(option && option.on ? { only_done: true } : {}) } });
      state.job = { step: "export", running: true, line: "" };
      moved(state);
      setTimeout(() => follow(again), 300);
    } catch (err) {
      // Its folder is already there though this collection never exported it (e.g. fetched back from the share to rework).
      if (!again && err.message.includes("already exported")) {
        if (await dialog({ title: "Replace it?", text: err.message, ok: "Replace it" })) run("replace", skipExisting);
        return;
      }
      failed("Could not export", err);
    }
  }

  async function start(now, done, left) {
    // First export after a confirm; an exported collection is exported again by replacing its folder.
    // While images are in review, every window has the switch that exports without them.
    state = now;
    chosen = "";
    count = done;
    option = left ? { label: `Export only approved frames (skip ${left.toLocaleString()}/${(done + left).toLocaleString()} pending)`, on: false } : null;
    if (state.exported) {
      if (await dialog({ title: "Export again", text: `Already exported to ${state.export_to}\nLast: ${exportLines(state.exports).at(-1)}\n`
          + "Its folder is updated with only what changed." + (left ? " Images in review are taken out of it." : ""), ok: "Replace it", option })) run("replace");
      return;
    }
    if (!state.part) return run();  // a first export asks pool or test, which says where it goes
    if (!await dialog({ title: `Export ${done.toLocaleString()} images?`, text: `With their boxes, to ${state.export_to}. You can export again later.`, ok: "Export", option })) return;
    run();
  }

  return { start, follow: () => follow() };
}
