"""The steps as main.py runs them: each takes a collection's config, builds what its core module needs from it, runs
it and says what it did. A step that cannot run raises ValueError with the reason, in words for a person."""
import getpass
from datetime import datetime
from pathlib import Path

from core import annotate as annotating, config, export as exporting, fetch as fetching, plugins

META_SETTINGS = ("meta", "path_meta", "name_meta", "lookups")  # source keys that describe images (core/meta.py)


def collection(cfg):
    """The collection's store, where its review work is kept."""
    return plugins.create("collections", cfg["collection"])


def fetch(cfg):
    """Bring the source's new images into the collection."""
    source = dict(cfg["source"])
    meta_settings = {k: source.pop(k) for k in META_SETTINGS if k in source}
    n = fetching.run(collection(cfg), {**meta_settings, "collection": cfg["name"]}, getpass.getuser(),
                     in_use=images_of_others(cfg), **source)
    print(", ".join(f"{k} {v}" for k, v in n.items() if v or k == "added") + " images", flush=True)


def images_of_others(cfg):
    """The image files the other collections (configs beside cfg's) point to, so fetch never deletes them."""
    folder = Path(cfg["_file"]).parent
    others = [config.load(folder / f"{n}.yaml") for n in config.names(folder) if n != cfg["name"]]
    return {r.path for o in others for r in collection(o).records()}


def annotate(cfg):
    """The model's boxes on every image still to review."""
    images, boxes = annotating.run(plugins.create("annotators", annotator_settings(cfg)), collection(cfg))
    print(f"annotated {images} images, {boxes} boxes added", flush=True)


def annotator_settings(cfg):
    """The annotator's settings for its create(); ValueError when it would draw a class the collection does not have
    (its boxes would never be exported). Confidence is left out: review uses it, not the model."""
    if unknown := set(cfg["annotator"].get("prompts", {})) - set(cfg["classes"]):
        raise ValueError(f"annotator prompts {sorted(unknown)} are not in classes {cfg['classes']}")
    return {k: v for k, v in cfg["annotator"].items() if k != "confidence"}


def export(cfg, again=None):
    """The finished collection into its export folder (beside the last one when exported again apart), noted in the
    collection; then the data root's index."""
    e, store = cfg["export"], collection(cfg)
    records = list(store.records())
    out = exporting.run(records, [plugins.create("exporters", {"name": f}) for f in e["formats"]],
                        list(cfg["classes"]), e.get("layout", ""), e.get("part", "pool"),
                        exporting.latest(e["out"], store.exports()), again)
    store.log_export({"at": datetime.now().isoformat(timespec="minutes"), "by": getpass.getuser(),
                      "how": again or "first", "to": str(out), "state": exporting.fingerprint(records)})
    print(f"exported to {exporting.where(out)}", flush=True)
    exporting.refresh_index(out)
