"""Backend: everything a GUI needs from the collections, as plain dicts, so the GUI's server only routes requests here
and holds no knowledge of configs, records or exports. Any frontend (the web GUI, a CLI, a remote one) goes through it.

Errors: NotFound for an unknown collection or image, ValueError for a request that cannot be done (its message is
for a person).
"""
import os
from collections import Counter, defaultdict
from pathlib import Path

from core import annotators, config, export, meta as image_meta, review, share
from dataio.sources import minio
from core.filter import FILTERS
from core.schema import from_dict, to_dict


class NotFound(LookupError):
    """No such collection or image."""


def info(cfg):
    """Where the collection's images come from and what they are."""
    return {"name": cfg["name"], "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images"),
            "description": cfg["source"].get("description", "")}


def link(cfg, recording):
    """Where a recording is stored, as the menu links it: its segment's folder in MinIO (a console link in the style of
    the collection's own link), or its local folder. Its kind, the folder, and the link ("" when none)."""
    if "minio" in recording:
        bucket, _, video = recording["minio"].partition("/")
        folder = str(Path(video).parent)
        paths = cfg["source"].get("path", "")
        web = next((p for p in (paths if isinstance(paths, list) else [paths]) if minio.matches(p)), "")
        return {"type": "minio", "folder": f"{bucket}/{folder}", "link": web and minio.link_to(web, folder)}
    return {"type": "local", "folder": recording.get("local", ""), "link": ""}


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


def overview(cfg, records, full=False, described=None):
    """A collection in short, for the collections list: where its images come from, its images counted, the
    frame rates kept, its frame filters on or off. full adds its menu: its fruit, formats, sizes, editors, frames
    dropped by why, and its recordings (described: their recording.json kept by fetch, with their link, where their
    images are read from and their frames kept)."""
    uniq = lambda xs: sorted({x for x in xs if x not in (None, "")}, key=str)
    src = lambda r: r.meta.get("source", {})
    videos = {src(r)["path"]: src(r) for r in records if "fps" in src(r)}
    short = {**info(cfg), **review.counts(records),
             "per_second": uniq(round(v["fps"] / v["frame_step"], 2) for v in videos.values()),
             "filters": {k: (cfg.get("filters") or {}).get(k) != 0 for k in FILTERS}}
    if not full:
        return short
    by_recording = defaultdict(list)
    for r in records:
        by_recording[image_meta.recording_id(r.meta, cfg["name"])].append(r)
    recordings = []
    for name, rs in sorted(by_recording.items()):
        about = (described or {}).get(name, {})  # none for a collection fetched before fetch kept them
        recordings.append({"recording": name, **about, "link": link(cfg, about), "images_in": images_in(cfg, rs),
                           "frames": sum(r.status != "deleted" for r in rs)})
    return {**short, "formats": uniq(Path(r.path).suffix[1:].upper() for r in records),
            "sizes": uniq(f"{r.width} × {r.height}" for r in records),
            "fruit": uniq(r.meta.get("fruit") for r in records),
            "editors": uniq(h["by"] for r in records for h in r.history),
            "dropped": dict(Counter(r.history[-1]["event"].split()[1] for r in records if r.status == "deleted"
                                    and r.history[-1].get("event", "").startswith("dropped:"))),  # e.g. {"blurry": 3}
            "recordings": recordings}


def export_state(cfg, store):
    """Where the collection is exported, its side (pool or test; "" until its first export picks one), whether it is,
    and its exports in short: from the collection's own export log, never the export folder, so it shows at once and
    offline (only exporting itself needs the share)."""
    log = store.exports()
    out = config.export_folder(export.latest(cfg["export"]["out"], log), "<pool or test>")
    exported = bool(log)
    return {"exported": exported, "export_to": share.where(out), "part": cfg["export"].get("part", ""),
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
        """What a new collection may be: tasks (name, label, disabled), fruits, frame rates and the default one, image
        filters (key, label)."""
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
        return {**overview(cfg, store.records(), full=True, described=store.recordings()), "path": cfg["collection"].get("path", ""),
                **export_state(cfg, store)}

    def create(self, name, source, media, task, fruit, per_second=None, filters=None, description=""):
        """A new collection's config file (its images still to fetch and annotate); ValueError when it cannot be."""
        return config.new(self.configs, name, source, media, task, fruit, per_second, filters, description)

    def delete(self, name):
        """Delete a collection: its config and its review work; the images on disk stay."""
        self.opened(name)[1].drop()
        config.remove(self.configs, name)

    def set_prepare(self, name, per_second=None, filters=None):
        """A collection's config with a video's new frame rate and its image filters on or off ({"blur": False}), and
        what changed ("rate", "filters"); ValueError for a frame rate on a collection of images."""
        self.opened(name)
        return config.set_prepare(self.configs, name, per_second, filters)

    def annotator(self, name):
        """A collection's annotator with its tunable values, and the annotators it may pick (choices)."""
        return {**annotators.current(self.opened(name)[0]["annotator"]), "choices": annotators.listed()}

    def set_annotator(self, name, annotator, values):
        """A collection's config with another annotator or new tunable settings, and whether anything changed."""
        self.opened(name)
        return config.set_section(self.configs, name, "annotator",
                                  lambda cfg: annotators.switched(cfg["annotator"], cfg["classes"], annotator, values))

    def export_plan(self, name, again=None, skip_existing=False, part=None):
        """How to export the collection now: its config file and the step's extra arguments (skip_existing: leave out
        images already in the training data; part: pool or test, for a collection whose side is not fixed yet);
        ValueError with the reason when it cannot be exported."""
        cfg, store = self.opened(name)
        part = export.side(cfg, part)
        out = export.latest(config.export_folder(cfg["export"]["out"], part), store.exports())
        if why := export.problem(store.records(), out, again):
            raise ValueError(why)
        return cfg["_file"], (["--again", again] if export.is_exported(out) else []) + (
            ["--skip-existing"] if skip_existing else []) + ["--part", part]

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
