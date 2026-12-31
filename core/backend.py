"""Backend: everything a GUI needs from the collections, as plain dicts, so the GUI's server only routes requests here
and holds no knowledge of configs, records or exports. Any frontend (the web GUI, a CLI, a remote one) goes through it.

Errors: NotFound for an unknown collection or image, ValueError for a request that cannot be done (its message is
for a person).
"""
import os
from collections import Counter, defaultdict
from pathlib import Path

from core import annotate, annotators, config, export, meta as image_meta, review, share, unexported
from core.rename import rename
from dataio.sources import minio
from core.filter import FILTERS
from core.schema import from_dict, to_dict


class NotFound(LookupError):
    """No such collection or image."""


def info(cfg):
    """Where the collection's images come from and what they are."""
    return {"name": cfg["name"], "sources": config.sources(cfg["source"]), "media": cfg["source"].get("media", "images"),
            "description": cfg["source"].get("description", "")}


def comes_from(place, source):
    """Whether an image (its meta's source) was brought by place, a link or a folder of the collection's sources."""
    path = source.get("path", "")
    if minio.matches(place):
        _, bucket, linked = minio.parse_link(place)
        folders = (linked, linked.rpartition("/")[0]) if Path(linked).suffix else (linked,)  # a link to a file: its folder
        return source.get("bucket") == bucket and any(not f or path == f or path.startswith(f + "/") for f in folders)
    return source.get("type") == "local" and Path(path).is_relative_to(Path(place).expanduser().resolve())


def link(cfg, recording):
    """Where a recording is stored, as the menu links it: its segment's folder in MinIO (a console link in the style of
    the collection's own link), or its local folder. Its kind, the folder, and the link ("" when none)."""
    if "minio" in recording:
        bucket, _, video = recording["minio"].partition("/")
        folder = str(Path(video).parent)
        links = [p for p in config.sources(cfg["source"]) if minio.matches(p)]
        own = (p for p in links if comes_from(p, {"bucket": bucket, "path": video}))
        web = next(own, links[0] if links else "")
        return {"type": "minio", "folder": f"{bucket}/{folder}", "link": web and minio.link_to(web, folder)}
    return {"type": "local", "folder": recording.get("local", ""), "link": ""}


def images_in(cfg, records):
    """Where the image files are read from now: the folder shared by those in the cache, and by those still elsewhere
    (e.g. a share, fetched before images were copied), with the share's machine ("" when local)."""
    cache = Path(cfg["source"].get("cache", "cache")).resolve()
    inside = [str(Path(r.path).parent) for r in records if Path(r.path).is_relative_to(cache)]
    outside = [str(Path(r.path).parent) for r in records if not Path(r.path).is_relative_to(cache)]
    return [{"folder": f, "share": share.machine(f)} for f in (os.path.commonpath(g) for g in (inside, outside) if g)]


def row(cfg, record):
    """One line of the image table: name, recording (its folder in the export), a video frame's time in its
    video (at, in seconds), shown box count, doubt, review state, and why when deleted."""
    src = record.meta.get("source", {})
    start = annotators.threshold(cfg["annotator"])
    return {"id": record.id, "name": Path(record.path).name, "recording": image_meta.recording_id(record.meta, cfg["name"]),
            **({"at": round(src["frame"] / src["fps"], 1)} if src.get("fps") and "frame" in src else {}),
            "boxes": sum(a.status != "rejected" for a in review.shown(record, start)),
            "doubt": round(review.doubt(record, confidence(cfg), start), 3), "status": record.status, "state": review.state(record),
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
             "filters": {k: config.filter_on(cfg, k) for k in FILTERS}}
    if not full:
        return short
    by_recording = defaultdict(list)
    for r in records:
        by_recording[image_meta.recording_id(r.meta, cfg["name"])].append(r)
    recordings, cache = [], cfg["source"].get("cache", "cache")
    for name, rs in sorted(by_recording.items()):
        about = (described or {}).get(name) or image_meta.recording([r.meta for r in rs], cache)  # fetched before fetch kept them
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
        filters (key, label), and per fruit the annotators that can find it (the template's picked), for
        raw images and for annotated ones (their own boxes picked)."""
        picked = config.load(Path(self.configs) / f"{config.TEMPLATE}.yaml")["annotator"]
        return {"tasks": [[t, t, not ok] for t, ok in config.TASKS.items()], "fruits": list(config.FRUITS),
                "per_second": list(config.PER_SECOND), "default_per_second": config.DEFAULT_PER_SECOND, "filters": list(FILTERS.items()),
                "annotators": {f: annotators.offered(picked, [label]) for f, label in config.FRUITS.items()},
                "annotators_with_boxes": {f: annotators.offered({"name": annotators.CURRENT}, [label], with_boxes=True)
                                          for f, label in config.FRUITS.items()}}

    def overview(self, name):
        """One collection's line in the collections list, with its export state."""
        cfg, store = self.opened(name)
        return {**overview(cfg, store.records()), **export_state(cfg, store)}

    def describe(self, name):
        """A collection for its review page: classes, reviewing user, where its confidence bars start and end, where
        it comes from and its export state."""
        cfg, store = self.opened(name)
        return {"classes": list(cfg["classes"]), "user": cfg.get("user") or self.user,
                "threshold": annotators.threshold(cfg["annotator"]), "lowest": annotators.LOWEST,
                "collection": {**info(cfg), "path": cfg["collection"].get("path", "")},
                **export_state(cfg, store)}

    def about(self, name):
        """Everything its menu shows: what the collection holds, where its work is saved, its export state."""
        cfg, store = self.opened(name)
        return {**overview(cfg, store.records(), full=True, described=store.recordings()), "path": cfg["collection"].get("path", ""),
                "annotator": annotators.described(cfg["annotator"]), **export_state(cfg, store)}

    def create(self, name, places, media, task, fruit, per_second=None, filters=None, description="",
               annotator=None):
        """A new collection's config file (its images still to fetch and annotate); ValueError when it cannot be."""
        return config.new(self.configs, name, places, media, task, fruit, per_second, filters, description,
                          annotator)

    def settings(self, name):
        """What the Edit form shows of a collection: everything it was made with, as New collection asks it."""
        cfg, store = self.opened(name)
        source, short = cfg["source"], overview(cfg, store.records())
        return {"name": name, "description": short["description"], "sources": self.sources(name),
                "media": config.ANNOTATED if source.get("annotations") else short["media"],
                "task": next((t for t in config.TASKS if t in Path(cfg["export"]["out"]).parts), ""),
                "fruit": (source.get("meta") or {}).get("fruit", ""), "per_second": next(iter(short["per_second"]), None),
                "filters": short["filters"], "exported": bool(store.exports()),
                "annotators": annotators.offered(cfg["annotator"], cfg["classes"], with_boxes=bool(source.get("annotations")))}

    def edit(self, name, changes):
        """Change a collection as the Edit form asks (changes: any of name, description, sources, per_second, filters,
        annotator), all or, on a ValueError, nothing. Returns its config's path and which changes need
        its images prepared again ("sources", "rate", "takeoff", "filters", "annotator")."""
        cfg, store = self.opened(name)
        path, new_name = Path(cfg["_file"]), changes.get("name", name)
        before = path.read_text()
        try:
            changed = self.set_images(name, changes)
            if "annotator" in changes:
                config.set_section(self.configs, name, "annotator", lambda c: annotators.switched(
                    c["annotator"], c["classes"], changes["annotator"]))
                if annotate.pending(self.opened(name)[0], store):
                    changed.append("annotator")
            if "description" in changes:
                config.set_section(self.configs, name, "source", lambda c: config.described(c["source"], changes["description"]))
            if new_name != name:
                rename(self.opened(name)[0], store, new_name)
        except (ValueError, KeyError):
            path.write_text(before)
            raise
        return path.with_name(f"{new_name}.yaml"), changed

    def set_images(self, name, changes):
        """The part of an edit about which images the collection holds; returns what changed."""
        rate = changes.get("per_second")
        if rate is not None and [float(rate)] == self.overview(name)["per_second"]:
            rate = None  # as it was, also when its config gives it another way (every Nth frame)
        fetch = "sources" in changes and self.set_sources(name, changes["sources"])
        return (["sources"] if fetch else []) + config.set_prepare(self.configs, name, rate, changes.get("filters"))[1]

    def delete(self, name):
        """Delete a collection: its config and its review work; the images on disk stay."""
        self.opened(name)[1].drop()
        config.remove(self.configs, name)

    def sources(self, name):
        """A collection's sources: each place (link or folder), it in words, and how many images it brought."""
        cfg, store = self.opened(name)
        found = [r.meta.get("source", {}) for r in store.records()]
        return [{"place": p, "label": "/".join(minio.parse_link(p)[1:]) if minio.matches(p) else p,
                 "images": sum(comes_from(p, s) for s in found)} for p in config.sources(cfg["source"])]

    def set_sources(self, name, places):
        """Add places to a collection's sources; one that brought no images may be left out (e.g. a wrong link), others
        stay. Returns whether there is anything to fetch: a change, or a source with no images yet to try again."""
        known = self.sources(name)
        if used := [s["label"] for s in known if s["images"] and s["place"] not in places]:
            raise ValueError(f"{used[0]} already brought images, so it stays")
        kept = [s["place"] for s in known if s["place"] in places]  # in their order: an image folder is named by it
        changed = config.set_section(self.configs, name, "source",
                                     lambda cfg: {**cfg["source"], "path": config.path_of([*kept, *places])})[1]
        return changed or any(not s["images"] for s in known)

    def export_plan(self, name, again=None, skip_existing=False, part=None, only_done=False):
        """How to export the collection now: its config file and the step's extra arguments (skip_existing: leave out
        images already in the training data; part: pool or test, for a collection whose side is not fixed yet;
        only_done: leave out images still in review); ValueError with the reason when it cannot be exported."""
        cfg, store = self.opened(name)
        part = export.side(cfg, part)
        out = export.latest(config.export_folder(cfg["export"]["out"], part), store.exports())
        if why := export.problem(export.going_out(store.records(), only_done), out, again):
            raise ValueError(why)
        return cfg["_file"], (["--again", again] if export.is_exported(out) else []) + (
            ["--skip-existing"] if skip_existing else []) + (["--only-done"] if only_done else []) + ["--part", part]

    def forget_deleted_exports(self, skip=()):
        """The collections whose export folder was deleted from the training data, now not exported again; skip: those
        with a step running."""
        return [name for name in config.names(self.configs) if name not in skip and unexported.forget(*self.opened(name))]

    def complete_all(self, name):
        """Complete every image still in review; how many were."""
        cfg, store = self.opened(name)
        left = review.unfinished(store.records())
        for r in left:
            store.save(review.complete(r, self.user, annotators.threshold(cfg["annotator"])))
        return len(left)

    # Images

    def queue(self, name):
        """The review queue: every image's table line, most doubtful first."""
        cfg, store = self.opened(name)
        return [row(cfg, r) for r in review.queue(store.records(), confidence(cfg), annotators.threshold(cfg["annotator"]))]

    def image_row(self, name, image_id):
        """One image's table line."""
        return row(self.opened(name)[0], self.record(name, image_id)[1])

    def image(self, name, image_id):
        """One image's record."""
        return to_dict(self.record(name, image_id)[1])

    def image_file(self, name, image_id):
        """Where the image itself is."""
        return self.record(name, image_id)[1].path

    def save_image(self, name, image_id, annotations, status, threshold=None):
        """Save a person's version of the image's boxes, state and threshold (None: the collection's), and the
        record as saved. A threshold newly picked is where the collection's bars start from now on."""
        store, r = self.record(name, image_id)
        if threshold is not None and not 0 <= threshold <= 1:
            raise ValueError("a threshold is between 0 and 1")
        if threshold not in (None, r.threshold):
            config.set_section(self.configs, name, "annotator", lambda c: {**c["annotator"], "threshold": threshold})
        if status == "done" and threshold is None:
            threshold = annotators.threshold(self.opened(name)[0]["annotator"])
        anns = from_dict({**to_dict(r), "annotations": annotations}).annotations
        r = review.save(r, anns, status, self.user, threshold)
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
