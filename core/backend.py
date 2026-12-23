"""Backend: everything a GUI needs from the collections, as plain dicts, so the GUI's server only routes requests here
and holds no knowledge of configs, records or exports. Any frontend (the web GUI, a CLI, a remote one) goes through it.

Errors: NotFound for an unknown collection or image, ValueError for a request that cannot be done (its message is
for a person).
"""
import os
from collections import Counter
from pathlib import Path

from core import config, export, review, share
from core.filter import FILTERS
from core.schema import from_dict, to_dict


class NotFound(LookupError):
    """No such collection or image."""


def info(cfg):
    """Where the collection's images come from and what they are."""
    return {"name": cfg["name"], "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images")}


def images_in(cfg, records):
    """Where the image files are read from now: the folder shared by those in the cache, and by those still elsewhere
    (e.g. a share, fetched before images were copied), with the share's machine ("" when local)."""
    cache = Path(cfg["source"].get("cache", "cache")).resolve()
    inside = [str(Path(r.path).parent) for r in records if Path(r.path).is_relative_to(cache)]
    outside = [str(Path(r.path).parent) for r in records if not Path(r.path).is_relative_to(cache)]
    return [{"folder": f, "share": share.machine(f)} for f in (os.path.commonpath(g) for g in (inside, outside) if g)]


def row(record, confidence):
    """One line of the image table: name, box count, doubt, review state, and why when deleted."""
    return {"id": record.id, "name": Path(record.path).name, "boxes": sum(a.status != "rejected" for a in record.annotations),
            "doubt": round(review.doubt(record, confidence), 3), "status": record.status, "state": review.state(record),
            **(review.deletion(record) or {})}


def overview(cfg, records, full=False):
    """A collection in short, for the collections list: where its images come from, its part, its images counted, the
    frame rates kept, its frame filters on or off. full adds its menu: formats, sizes, source folders (one per source type: the folder all its
    images share), editors, video length, frames picking dropped by why, segments with their start times, and every
    other meta field's values."""
    uniq = lambda xs: sorted({x for x in xs if x not in (None, "")}, key=str)
    src = lambda r: r.meta.get("source", {})
    videos = {src(r)["path"]: src(r) for r in records if "fps" in src(r)}
    short = {**info(cfg), "part": cfg.get("export", {}).get("part", ""), **review.counts(records),
             "per_second": uniq(round(v["fps"] / v["frame_step"], 2) for v in videos.values()),
             "filters": {k: (cfg.get("filters") or {}).get(k) != 0 for k in FILTERS}}
    if not full:
        return short
    meta = lambda r: {k: v for k, v in r.meta.items() if k != "source"}
    folders = {}
    for s in map(src, records):
        if s.get("path"):
            folders.setdefault(s.get("type", ""), set()).add("/".join(filter(None, [s.get("bucket"), str(Path(s["path"]).parent)])))
    segments = sorted({(m.get("segment", ""), m.get("time", "")) for r in records if "fps" in src(r) for m in [meta(r)]})
    return {**short, "formats": uniq(Path(r.path).suffix[1:].upper() for r in records),
            "sizes": uniq(f"{r.width} × {r.height}" for r in records),
            "folders": [{"type": t, "folder": os.path.commonpath(sorted(fs))} for t, fs in sorted(folders.items())],
            "images_in": images_in(cfg, records),
            "editors": uniq(h["by"] for r in records for h in r.history),
            "seconds": sum(v["frames"] / v["fps"] for v in videos.values()),
            "dropped": dict(Counter(r.history[-1]["event"].split()[1] for r in records if r.status == "deleted"
                                    and r.history[-1].get("event", "").startswith("dropped:"))),  # e.g. {"blurry": 3}
            "segments": [{"segment": g, "time": t} for g, t in segments if g or t],
            "data": {k: uniq(str(meta(r).get(k)) for r in records if meta(r).get(k) is not None)
                     for k in dict.fromkeys(k for r in records for k in meta(r)) if k not in ("time", "segment")}}


def export_state(cfg, store):
    """Where the collection is exported, whether it is, and its exports in short: from the collection's own export
    log, never the export folder, so it shows at once and offline (only exporting itself needs the share)."""
    log = store.exports()
    out = export.latest(cfg["export"]["out"], log)
    exported = bool(log)
    return {"exported": exported, "export_to": share.where(out),
            "changed": exported and export.changed_since(store.records(), log[-1] if log else None),
            "exports": [{k: h[k] for k in ("at", "by", "how")} for h in log]}


def confidence(cfg):
    """The score below which a model box counts as unsure (core/review.py)."""
    return cfg["annotator"].get("confidence", review.CONFIDENCE)


class Backend:
    """The collections with a config in the configs folder, changed as user. Stores are kept between calls, so
    records not changed on disk are not read again."""

    def __init__(self, configs, user):
        self.configs, self.user, self.stores = configs, user, {}

    def opened(self, name):
        """A collection's config and its store; NotFound for an unknown collection."""
        if name not in config.names(self.configs):
            raise NotFound(f"no collection {name}")
        cfg = config.load(Path(self.configs) / f"{name}.yaml")
        key = (name, str(cfg["collection"]))
        if key not in self.stores:
            self.stores[key] = config.store(cfg)
        return cfg, self.stores[key]

    def record(self, name, image_id):
        """One image's store and record; NotFound for an unknown image."""
        store = self.opened(name)[1]
        if not store.has(image_id):
            raise NotFound(f"no image {image_id}")
        return store, store.load(image_id)

    # Collections

    def collections(self):
        """Every collection's line in the collections list, with its export state."""
        return [self.overview(name) for name in config.names(self.configs)]

    def choices(self):
        """What a new collection may be: tasks (name, label, disabled), fruits, frame rates and the default one, image filters (key, label)."""
        return {"tasks": [[t, t, not ok] for t, ok in config.TASKS.items()], "fruits": list(config.FRUITS),
                "per_second": list(config.PER_SECOND), "default_per_second": config.DEFAULT_PER_SECOND, "filters": list(FILTERS.items())}

    def overview(self, name):
        """One collection's line in the collections list, with its export state."""
        cfg, store = self.opened(name)
        return {**overview(cfg, store.records()), **export_state(cfg, store)}

    def describe(self, name):
        """A collection for its review page: classes, reviewing user, where it comes from and its export state."""
        cfg, store = self.opened(name)
        return {"classes": list(cfg["classes"]), "user": cfg.get("user") or self.user,
                "collection": {**info(cfg), "path": cfg["collection"].get("path", "")},
                **export_state(cfg, store)}

    def about(self, name):
        """Everything its menu shows: what the collection holds, where its work is saved, its export state."""
        cfg, store = self.opened(name)
        return {**overview(cfg, store.records(), full=True), "path": cfg["collection"].get("path", ""),
                **export_state(cfg, store)}

    def create(self, name, source, media, task, fruit, part, per_second=None, filters=None):
        """A new collection's config file (its images still to fetch and annotate); ValueError when it cannot be."""
        return config.new(self.configs, name, source, media, task, fruit, part, per_second, filters)

    def delete(self, name):
        """Delete a collection: its config and its review work; the images on disk stay."""
        self.opened(name)[1].drop()
        config.remove(self.configs, name)

    def set_prepare(self, name, per_second=None, filters=None):
        """A collection's config with a video's new frame rate and its image filters on or off ({"blur": False}), and
        what changed ("rate", "filters"); ValueError for a frame rate on a collection of images."""
        self.opened(name)
        return config.set_prepare(self.configs, name, per_second, filters)

    def export_plan(self, name, again=None):
        """How to export the collection now: its config file and the step's extra arguments; ValueError with the
        reason when it cannot be exported."""
        cfg, store = self.opened(name)
        out = export.latest(cfg["export"]["out"], store.exports())
        if why := export.problem(store.records(), out, again):
            raise ValueError(why)
        return cfg["_file"], ["--again", again] if export.is_exported(out) else []

    def complete_all(self, name):
        """Complete every image still in review; how many were."""
        store = self.opened(name)[1]
        left = review.unfinished(store.records())
        for r in left:
            store.save(review.complete(r, self.user))
        return len(left)

    # Images

    def queue(self, name):
        """The review queue: every image's table line, most doubtful first."""
        cfg, store = self.opened(name)
        return [row(r, confidence(cfg)) for r in review.queue(store.records(), confidence(cfg))]

    def image_row(self, name, image_id):
        """One image's table line."""
        return row(self.record(name, image_id)[1], confidence(self.opened(name)[0]))

    def image(self, name, image_id):
        """One image's record."""
        return to_dict(self.record(name, image_id)[1])

    def image_file(self, name, image_id):
        """Where the image itself is."""
        return self.record(name, image_id)[1].path

    def save_image(self, name, image_id, annotations, status):
        """Save a person's version of the image's boxes and state; the record as saved."""
        store, r = self.record(name, image_id)
        anns = from_dict({**to_dict(r), "annotations": annotations}).annotations
        r = review.save(r, anns, status, self.user)
        store.save(r)
        return to_dict(r)

    def delete_image(self, name, image_id):
        """Mark the image deleted: out of review and export, its record kept so it can be restored."""
        store, r = self.record(name, image_id)
        store.save(review.delete(r, self.user))

    def restore_image(self, name, image_id):
        """A deleted image back in review."""
        store, r = self.record(name, image_id)
        store.save(review.restore(r, self.user))
