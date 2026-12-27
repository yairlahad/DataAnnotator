"""Rename a collection: its config, its folder of review work and its export folder take the new name; boxes and review
stay. Only before its first export: after it, the training data knows the collection by its name."""
from pathlib import Path

import yaml

from core import config, meta as image_meta
from core.fetch import folder_name


def rename(cfg, store, name):
    """Rename the collection of this config and store; ValueError when it was exported or the name cannot be used."""
    old, folder = cfg["name"], Path(cfg["_file"]).parent
    if store.exports():
        raise ValueError(f"{old} was already exported, so its name stays")
    config.check_name(folder, name)
    settings = {k: v for k, v in cfg.items() if k != "_file"}
    work, out = Path(cfg["collection"]["path"]).with_name(name), Path(cfg["export"]["out"])
    settings.update(name=name, collection={**cfg["collection"], "path": str(work)},
                    export={**cfg["export"], "out": str(out.with_name(name) if out.name == old else out)})
    store.move(work)
    config.write(folder / f"{name}.yaml", settings)
    config.remove(folder, old)
    rename_folders(store, {plain_folder(old, i): plain_folder(name, i) for i in range(len(config.sources(cfg["source"])))})


def plain_folder(collection, i):
    """The export folder of the i-th source's plain images, which carries the collection's name (a video's does not)."""
    return image_meta.recording_id({}, folder_name(collection, i))


def rename_folders(store, names):
    """Move the images and descriptions of the folders in names (old -> new) to their new names."""
    for r in store.records():
        if r.meta.get("video") in names:
            r.meta["video"] = names[r.meta["video"]]
            store.save(r)
    kept = store.recordings()
    if names.keys() & kept.keys():
        store.save_recordings({names.get(k, k): info for k, info in kept.items()})
