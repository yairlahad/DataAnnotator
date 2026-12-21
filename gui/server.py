"""The review GUI's web server: a small JSON API over every collection in configs/, and the page's files.

    /                         the collections page: every collection, and New collection
    /?collection=<name>          the review page of one collection
    /api/collections/...         the API; one collection's calls are under /api/collections/<name>/

Another GUI can replace this one by speaking the same API, or by using the collections directly.
"""
import getpass
import os
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from core import config, export, plugins, review
from core.schema import from_dict, to_dict
from gui.jobs import Jobs

HERE = Path(__file__).parent
PAGE_FILES = {".html", ".js", ".css"}  # what the page may load from this folder
NO_CACHE = {"Cache-Control": "no-cache"}  # the browser re-checks the page files, so a reload always gets the latest
NEW_STEPS = ["prepare"]  # what a new collection runs before it can be reviewed: fetch, then annotate (main.py)
CONFIGS_ENV = "DATAANNOTATOR_CONFIGS"  # tells the reloading server where the configs are
PORT = 8000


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


def export_state(cfg, store):
    """Where the collection is exported, whether it is, and its exports in short, for the page."""
    log = store.exports()
    out = export.latest(cfg["export"]["out"], log)
    return {"exported": export.is_exported(out), "export_to": export.where(out),
            "changed": export.is_exported(out) and export.changed_since(store.records(), log[-1] if log else None),
            "exports": [{k: h[k] for k in ("at", "by", "how")} for h in log]}


def summary(cfg, records):
    """One line of the collections page: where its images come from, how many, how many done or deleted."""
    return {"name": cfg["name"], "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images"),
            "part": cfg.get("export", {}).get("part", ""), "images": sum(r.status != "deleted" for r in records),
            "done": sum(r.status == "done" for r in records),
            "per_second": next((round(s["fps"] / s["frame_step"], 2) for r in records
                                if "fps" in (s := r.meta.get("source", {}))), None)}


def pick_folder():
    """The folder you pick in Ubuntu's own folder dialog (with your network shares, e.g. smb://10.10.20.160/rnd), opened on this
    computer since the server runs here; "" when cancelled."""
    try:
        done = subprocess.run(["zenity", "--file-selection", "--directory", "--title=Images or video folder"],
                              capture_output=True, text=True)
    except FileNotFoundError:
        raise HTTPException(500, "no folder dialog on this computer (zenity): type the path instead")
    return {"path": done.stdout.strip()}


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
            rows.append({**summary(cfg, collection.records()), **export_state(cfg, collection), "job": jobs.state(name)})
        return {"collections": rows, "tasks": [[t, t, not ok] for t, ok in config.TASKS.items()], "fruits": list(config.FRUITS), "per_second": list(config.PER_SECOND)}

    @app.post("/api/collections")
    def new_collection(body: dict):
        """A new collection from the New collection form (name, source, media, task, fruit, part, per_second for a video); its
        images are then fetched and annotated in the background."""
        try:
            path = config.new(configs, body["name"].strip(), body["source"].strip(), body["media"], body["task"], body["fruit"],
                              body["part"],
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

    @app.post("/api/pick-folder")
    def folder_pick():
        """Open the folder dialog on this computer and return the folder picked."""
        return pick_folder()

    @app.get("/api/collections/{name}/config")
    def collection_config(name: str):
        """Classes (in key order 1..9), the reviewing user, the collection and its running step if any."""
        cfg, store = opened(name)
        about = {"name": name, "source": cfg["source"].get("path", ""), "media": cfg["source"].get("media", "images"),
                 "path": cfg["collection"].get("path", "")}
        return {"classes": list(cfg["classes"]), "user": cfg.get("user") or user, "collection": about, "job": jobs.state(name),
                **export_state(cfg, store)}

    @app.post("/api/collections/{name}/export")
    def export_collection(name: str, body: dict | None = None):
        """Export the finished collection in the background (the same step as make export); an exported one again
        only with body's again: "new" (a folder beside it) or "replace". 400 while an image is still in review."""
        writable(name)
        cfg, collection = opened(name)
        out, again = export.latest(cfg["export"]["out"], collection.exports()), (body or {}).get("again")
        if why := export.problem(collection.records(), out, again):
            raise HTTPException(400, why)
        jobs.start(name, ["export"], cfg["_file"], ["--again", again] if export.is_exported(out) else [])
        return {"collection": name, "job": jobs.state(name)}

    @app.post("/api/collections/{name}/complete-all")
    def complete_all(name: str):
        """Complete every image still in review, as if Complete was pressed on each (a shortcut, maybe removed later)."""
        writable(name)
        collection = opened(name)[1]
        left = export.unfinished(collection.records())
        for r in left:
            collection.save(review.complete(r, user))
        return {"completed": len(left)}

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


def app_from_env():
    """The app over the configs folder named in CONFIGS_ENV (set by serve); changes are saved as the login name."""
    return create_app(os.environ.get(CONFIGS_ENV, str(config.FOLDER)), getpass.getuser())


def serve(cfg=None, port=PORT):
    """The GUI at localhost, on cfg's collection when one is given; it restarts by itself when the code changes (not
    the configs: they are read on every call), so no restart by hand."""
    import uvicorn
    print(f"open http://localhost:{port}/" + (f"?collection={cfg['name']}" if cfg else ""), flush=True)
    root = HERE.parent
    uvicorn.run("gui.server:app_from_env", factory=True, host="127.0.0.1", port=port, reload=True, app_dir=str(root),
                reload_dirs=[str(root / d) for d in ("core", "dataio", "gui")], reload_includes=["*.py"])
