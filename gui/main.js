// Review page start: view choices, handlers, the image list, then the image in the address (or the first one).
import { S, loadPrefs } from "./state.js";
import { bindModals } from "./modal.js";
import { api, loadQueue, open } from "./api.js";
import { resizeCanvas } from "./canvas.js";
import { bindControls, showPrefs } from "./controls.js";
import { bindMouse } from "./edit.js";
import { bindPanels, renderCollection } from "./panels.js";
import { bindExport } from "./export.js";

bindModals();
loadPrefs();
showPrefs();
bindMouse();
bindPanels();
bindControls();
window.addEventListener("resize", resizeCanvas);

S.collection = new URLSearchParams(location.search).get("collection");
S.cfg = await api("/config");
resizeCanvas();
await loadQueue();
renderCollection();
bindExport();
const linked = location.hash.slice(1);
if (S.queue.length) open(S.queue.some(q => q.id === linked) ? linked : S.queue[0].id);
