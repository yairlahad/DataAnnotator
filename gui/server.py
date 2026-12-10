"""The review GUI's web server: a small JSON API over every collection in configs/, and the page's files.

    /                         the collections page: every collection, and New collection
    /?collection=<name>          the review page of one collection
    /api/collections/...         the API; one collection's calls are under /api/collections/<name>/

Another GUI can replace this one by speaking the same API, or by using the collections directly.
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from core import config, plugins, review
from core.schema import from_dict, to_dict
from gui.jobs import Jobs

HERE = Path(__file__).parent
PAGE_FILES = {".html", ".js", ".css"}  # what the page may load from this folder
NO_CACHE = {"Cache-Control": "no-cache"}  # the browser re-checks the page files, so a reload always gets the latest
NEW_STEPS = ["fetch", "annotate"]  # what a new collection runs before it can be reviewed


def source_folder(record):
    """The readable folder an image came from (bucket/folder for MinIO), or "" when unknown."""
    src = record.meta.get("source", {})
    folder = str(Path(src.get("path", "")).parent) if src.get("path") else ""
    return f"{src['bucket']}/{folder}" if src.get("bucket") else folder


def row(record, confidence):
    """One line of the image table: name, box count, doubt, review state."""
    return {"id": record.id, "name": Path(record.path).name, "boxes": sum(a.status != "rejected" for a in record.annotations),
            "doubt": round(review.doubt(record, confidence), 3), "status": record.status, "state": review.state(record)}


def source_roots(records):
    """Where the collection's images come from, one folder per source type: the folder all of them share (for a
    flight link, the flight folder rather than each of its segments)."""
    by_type = {}
    for r in records:
        if folder := source_folder(r):
            by_type.setdefault(r.meta.get("source", {}).get("type", ""), set()).add(folder)
    return [{"type": t, "folder": os.path.commonpath(sorted(fs))} for t, fs in sorted(by_type.items())]


def about(records):
    """What a collection holds, for its menu: images, formats, sizes, folders, who edited, how long its videos run,
    the frame rate kept, each segment with its start time, and every other meta field with its values."""
    uniq = lambda xs: sorted({x for x in xs if x not in (None, "")}, key=str)
    videos = {r.meta["source"]["path"]: r for r in records if "fps" in r.meta.get("source", {})}
    meta = lambda r: {k: v for k, v in r.meta.items() if k != "source"}
    segments = sorted({(m.get("segment", ""), m.get("time", "")) for m in map(meta, videos.values())})
    src = lambda r: r.meta["source"]
    return {"images": sum(r.status != "deleted" for r in records), "done": sum(r.status == "done" for r in records),
            "deleted": sum(r.status == "deleted" for r in records),
            "formats": uniq(Path(r.path).suffix[1:].upper() for r in records),
            "sizes": uniq(f"{r.width} × {r.height}" for r in records), "folders": source_roots(records),
            "editors": uniq(h["by"] for r in records for h in r.history),
            "seconds": sum(src(r)["frames"] / src(r)["fps"] for r in videos.values()),
            "per_second": uniq(round(src(r)["fps"] / src(r)["frame_step"], 2) for r in videos.values()),
            "segments": [{"segment": s, "time": t} for s, t in segments if s or t],
            "data": {k: uniq(str(meta(r).get(k)) for r in records if meta(r).get(k) is not None)
                     for k in dict.fromkeys(k for r in records for k in meta(r)) if k not in ("time", "segment")}}


def summary(cfg, records):
    """One line of the collections page: where its images come from, how many, how many done or deleted."""
    return {"name": cfg["name"], "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images"),
            "part": cfg.get("export", {}).get("part", ""), "images": sum(r.status != "deleted" for r in records),
            "done": sum(r.status == "done" for r in records),
            "per_second": next((round(s["fps"] / s["frame_step"], 2) for r in records
                                if "fps" in (s := r.meta.get("source", {}))), None)}


def folders(path):
    """The folders inside path (your home folder when empty), for picking a local image folder."""
    here = Path(path).expanduser() if path else Path.home()
    if not here.is_dir():
        raise HTTPException(404, f"no folder {here}")
    dirs = sorted(p.name for p in here.iterdir() if p.is_dir() and not p.name.startswith("."))
    return {"path": str(here), "parent": str(here.parent), "dirs": dirs}


def create_app(configs, user):
    """The web app over every collection with a config in the configs folder, saving changes as user."""
    app, jobs, stores = FastAPI(), Jobs(), {}

    def opened(name):
        """A collection's config and its records' store (kept between calls, so unchanged records are not read again);
        404 for an unknown collection."""
        if name not in config.names(configs):
            raise HTTPException(404, f"no collection {name}")
        cfg = config.load(Path(configs) / f"{name}.yaml")
        key = (name, str(cfg["collection"]))
        if key not in stores:
            stores[key] = plugins.create("collections", cfg["collection"])
        return cfg, stores[key]

    def record(name, image_id):
        """One image of a collection, or a 404."""
        collection = opened(name)[1]
        if not collection.has(image_id):
            raise HTTPException(404, f"no image {image_id}")
        return collection, collection.load(image_id)

    def writable(name):
        """Stop a change while a step is writing the collection's images (409), so neither overwrites the other."""
        if jobs.busy(name):
            raise HTTPException(409, f"{name} is busy: {jobs.state(name)['step']} is running")

    @app.get("/")
    def page(collection: str = ""):
        """The review page of a collection, else the collections page."""
        return FileResponse(HERE / ("index.html" if collection else "home.html"), headers=NO_CACHE)

    @app.get("/{name}")
    def page_file(name: str):
        """One of the page's own files (scripts, styles)."""
        path = HERE / name
        if path.suffix not in PAGE_FILES or not path.is_file():
            raise HTTPException(404, name)
        return FileResponse(path, headers=NO_CACHE)

    @app.get("/api/collections")
    def collections():
        """Every collection, with its images counted and its running step if any; the choices New collection offers."""
        rows = []
        for name in config.names(configs):
            cfg, collection = opened(name)
            rows.append({**summary(cfg, collection.records()), "job": jobs.state(name)})
        return {"collections": rows, "fruits": list(config.FRUITS), "per_second": list(config.PER_SECOND)}

    @app.post("/api/collections")
    def new_collection(body: dict):
        """A new collection from the New collection form (name, source, media, fruit, part, per_second for a video); its
        images are then fetched and annotated in the background."""
        try:
            path = config.new(configs, body["name"].strip(), body["source"].strip(), body["media"], body["fruit"], body["part"],
                              body.get("per_second"))
        except (KeyError, ValueError) as e:
            raise HTTPException(400, str(e))
        jobs.start(path.stem, NEW_STEPS, path)
        return {"created": path.stem}

    @app.delete("/api/collections/{name}")
    def delete_collection(name: str):
        """Delete a collection: its config and its review work. The images and video frames on disk stay."""
        writable(name)
        store = opened(name)[1]
        store.drop()
        config.remove(configs, name)
        return {"deleted": name}

    @app.get("/api/folders")
    def folder_list(path: str = ""):
        """Folders to pick a local image folder from."""
        return folders(path)

    @app.get("/api/collections/{name}/config")
    def collection_config(name: str):
        """Classes (in key order 1..9), the reviewing user, the collection and its running step if any."""
        cfg = opened(name)[0]
        about = {"name": name, "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images"),
                 "path": cfg["collection"].get("path", "")}
        return {"classes": list(cfg["classes"]), "user": cfg.get("user") or user, "collection": about, "job": jobs.state(name)}

    @app.post("/api/collections/{name}/frames")
    def frame_rate(name: str, body: dict):
        """Re-pick a video collection's frames at body's per_second: new frames are fetched and annotated, frames no
        longer picked are removed."""
        writable(name)
        opened(name)
        try:
            path = config.set_rate(configs, name, body["per_second"])
        except (KeyError, ValueError) as e:
            raise HTTPException(400, str(e))
        jobs.start(name, NEW_STEPS, path)
        return {"collection": name, "per_second": body["per_second"]}

    def confidence(cfg):
        """The score below which a model box counts as unsure (core/review.py)."""
        return cfg["annotator"].get("confidence", review.CONFIDENCE)

    @app.get("/api/collections/{name}/images")
    def images(name: str):
        """The review queue: every image's table line, most doubtful first."""
        cfg, collection = opened(name)
        return [row(r, confidence(cfg)) for r in review.queue(collection.records(), confidence(cfg))]

    @app.get("/api/collections/{name}/about")
    def collection_about(name: str):
        """What the collection holds, for its menu."""
        return about(opened(name)[1].records())

    @app.get("/api/collections/{name}/images/{image_id}/row")
    def image_row(name: str, image_id: str):
        """One image's table line, to refresh it after a change."""
        cfg = opened(name)[0]
        return row(record(name, image_id)[1], confidence(cfg))

    @app.get("/api/collections/{name}/images/{image_id}")
    def image(name: str, image_id: str):
        """One image's record."""
        return to_dict(record(name, image_id)[1])

    @app.get("/api/collections/{name}/images/{image_id}/file")
    def image_file(name: str, image_id: str):
        """The image itself."""
        return FileResponse(record(name, image_id)[1].path)

    @app.put("/api/collections/{name}/images/{image_id}")
    def save(name: str, image_id: str, body: dict):
        """Save a human's version of the image's annotations and state."""
        writable(name)
        collection, r = record(name, image_id)
        anns = from_dict({**to_dict(r), "annotations": body["annotations"]}).annotations
        r = review.save(r, anns, body["status"], user)
        collection.save(r)
        return to_dict(r)

    @app.delete("/api/collections/{name}/images/{image_id}")
    def delete(name: str, image_id: str):
        """Mark the image deleted: out of review and export, its record kept so it can be restored."""
        writable(name)
        collection, r = record(name, image_id)
        collection.save(review.delete(r, user))
        return {"deleted": image_id}

    @app.post("/api/collections/{name}/images/{image_id}/restore")
    def restore(name: str, image_id: str):
        """A deleted image back in review."""
        writable(name)
        collection, r = record(name, image_id)
        collection.save(review.restore(r, user))
        return {"restored": image_id}

    return app
