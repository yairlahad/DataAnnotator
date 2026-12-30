// Review page start: view choices, handlers, the image list, then the image in the address (or the first one).
import { S, loadPrefs } from "../lib/state.js";
import { bindModals } from "../components/modal.js";
import { api, loadQueue, open } from "../api/collection.js";
import { resizeCanvas } from "../editor/canvas.js";
import { bindControls, showPrefs } from "../editor/controls.js";
import { bindMouse } from "../editor/edit.js";
import { bindImageTable } from "../components/imageTable.js";
import { bindCurrent } from "../components/current.js";
import { bindBar } from "../components/confidenceBar.js";
import { bindPlayer } from "../components/player.js";
import { bindTips } from "../components/tips.js";
import { bindCollectionName, renderCollection } from "../components/collectionMenu.js";
import { bindExport } from "../components/exportButtons.js";

bindModals();
loadPrefs();
showPrefs();
bindMouse();
bindImageTable();
bindCurrent();
bindPlayer();
bindBar();
bindTips();
bindCollectionName();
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
