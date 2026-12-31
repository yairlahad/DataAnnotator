"""The review GUI's web server: a small JSON API over every collection in configs/, and the page's files.

    /                         the collections page: every collection, and New collection
    /?collection=<name>          the review page of one collection
    /api/collections/...         the API; one collection's calls are under /api/collections/<name>/

It only routes: what the collections hold and how they change is core/backend.py's, so another GUI can replace this
one by speaking the same API, or by using the backend directly.
"""
import getpass
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from core import config
from core.backend import Backend, NotFound
from app.jobs import Jobs

HERE = Path(__file__).parent
WEB = HERE / "web"  # what the browser loads: pages/, components/, editor/, api/, lib/, style.css
PAGE_FILES = {".html", ".js", ".css"}  # what the page may load from it
NO_CACHE = {"Cache-Control": "no-cache"}  # the browser re-checks the page files, so a reload always gets the latest
NEW_STEPS = ["prepare"]  # what a new collection runs before it can be reviewed: fetch, filter, annotate (main.py)
FETCHED = {"sources", "rate", "takeoff"}  # edits that fetch again (takeoff needs the videos' flight data)
CONFIGS_ENV = "DATAANNOTATOR_CONFIGS"  # tells the reloading server where the configs are
PORT = 8000


@contextmanager
def answered():
    """The backend's errors as HTTP answers: an unknown collection or image is 404; a request it refuses, or one
    missing a field, is 400."""
    try:
        yield
    except NotFound as e:
        raise HTTPException(404, str(e))
    except KeyError as e:
        raise HTTPException(400, f"missing {e}")
    except ValueError as e:
        raise HTTPException(400, str(e))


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
    app, jobs, backend = FastAPI(), Jobs(), Backend(configs, user)

    def writable(name):
        """Stop a change while a step is writing the collection's images (409), so neither overwrites the other."""
        if jobs.busy(name):
            raise HTTPException(409, f"{name} is busy: {jobs.state(name)['step']} is running")

    @app.get("/")
    def page(collection: str = ""):
        """The review page of a collection, else the collections page."""
        return FileResponse(WEB / "pages" / ("review.html" if collection else "home.html"), headers=NO_CACHE)

    @app.get("/api/collections")
    def collections():
        """Every collection, with its images counted and its running step if any; the choices New collection offers."""
        with answered():
            rows = [{**row, "job": jobs.state(row["name"])} for row in backend.collections()]
            return {"collections": rows, **backend.choices()}

    @app.post("/api/collections")
    def new_collection(body: dict):
        """A new collection from the New collection form (name, sources, media, task, fruit, per_second for a video,
        filters on or off, an optional description, its annotator); its images are then fetched, filtered and annotated in the background."""
        with answered():
            path = backend.create(body["name"].strip(), body["sources"], body["media"], body["task"],
                                  body["fruit"], body.get("per_second"), body.get("filters"),
                                  body.get("description", "").strip(), body.get("annotator"))
        jobs.start(path.stem, NEW_STEPS, path)
        return {"created": path.stem}

    @app.post("/api/exports/check")
    def check_exports():
        """Look on the training data for each export: a collection whose export folder was deleted counts as not
        exported again. The names of those."""
        return {"forgotten": backend.forget_deleted_exports(skip={n for n in jobs.jobs if jobs.busy(n)})}

    @app.get("/api/collections/{name}/settings")
    def settings(name: str):
        """Everything the Edit form shows of the collection."""
        with answered():
            return backend.settings(name)

    @app.patch("/api/collections/{name}")
    def edit_collection(name: str, body: dict):
        """Change any of the collection's name (only before its first export), description, sources (those it has, then
        new ones), a video's per_second, filters on or off, annotator. What the change needs then runs in
        the background; images already done keep their review."""
        writable(name)
        with answered():
            path, changed = backend.edit(name, {k: v.strip() if isinstance(v, str) else v for k, v in body.items()})
        jobs.rename(name, path.stem)
        if changed:
            jobs.start(path.stem, NEW_STEPS if FETCHED & set(changed) else ["filter", "annotate"], path)
        return {"collection": path.stem, "changed": changed}

    @app.delete("/api/collections/{name}")
    def delete_collection(name: str):
        """Delete a collection: its config and its review work. The images and video frames on disk stay."""
        writable(name)
        with answered():
            backend.delete(name)
        return {"deleted": name}

    @app.post("/api/pick-folder")
    def folder_pick():
        """Open the folder dialog on this computer and return the folder picked."""
        return pick_folder()

    @app.get("/api/collections/{name}/config")
    def collection_config(name: str):
        """Classes (in key order 1..9), the reviewing user, the collection and its running step if any."""
        with answered():
            return {**backend.describe(name), "job": jobs.state(name)}

    @app.post("/api/collections/{name}/export")
    def export_collection(name: str, body: dict | None = None):
        """Export the finished collection in the background (the same step as make export); an exported one again
        only with body's again: "replace"; body's skip_existing leaves out images already in the training data; body's
        part (pool or test) is needed by a first export; body's only_done leaves out images still in review, which
        otherwise give a 400."""
        writable(name)
        body = body or {}
        with answered():
            cfg_file, args = backend.export_plan(name, body.get("again"), bool(body.get("skip_existing")), body.get("part"),
                                                 bool(body.get("only_done")))
        jobs.start(name, ["export"], cfg_file, args)
        return {"collection": name, "job": jobs.state(name)}

    @app.post("/api/collections/{name}/complete-all")
    def complete_all(name: str):
        """Complete every image still in review, as if Complete was pressed on each (a shortcut, maybe removed later)."""
        writable(name)
        with answered():
            return {"completed": backend.complete_all(name)}

    @app.get("/api/collections/{name}/images")
    def images(name: str):
        """The review queue: every image's table line, most doubtful first."""
        with answered():
            return backend.queue(name)

    @app.get("/api/collections/{name}/about")
    def collection_about(name: str):
        """Everything the collection's menu shows."""
        with answered():
            return backend.about(name)

    @app.get("/api/collections/{name}/images/{image_id}/row")
    def image_row(name: str, image_id: str):
        """One image's table line, to refresh it after a change."""
        with answered():
            return backend.image_row(name, image_id)

    @app.get("/api/collections/{name}/images/{image_id}")
    def image(name: str, image_id: str):
        """One image's record."""
        with answered():
            return backend.image(name, image_id)

    @app.get("/api/collections/{name}/images/{image_id}/file")
    def image_file(name: str, image_id: str):
        """The image itself."""
        with answered():
            return FileResponse(backend.image_file(name, image_id))

    @app.put("/api/collections/{name}/images/{image_id}")
    def save(name: str, image_id: str, body: dict):
        """Save a human's version of the image's annotations, state and threshold (its confidence bar)."""
        writable(name)
        with answered():
            return backend.save_image(name, image_id, body["annotations"], body["status"], body.get("threshold"))

    @app.delete("/api/collections/{name}/images/{image_id}")
    def delete(name: str, image_id: str):
        """Mark the image deleted: out of review and export, its record kept so it can be restored."""
        writable(name)
        with answered():
            backend.delete_image(name, image_id)
        return {"deleted": image_id}

    @app.post("/api/collections/{name}/images/{image_id}/restore")
    def restore(name: str, image_id: str):
        """A deleted image back in review."""
        writable(name)
        with answered():
            backend.restore_image(name, image_id)
        return {"restored": image_id}

    @app.get("/{name:path}")
    def page_file(name: str):
        """One of the page's own files (scripts, styles), only from inside the web folder; last, so the API comes first."""
        path = (WEB / name).resolve()
        if path.suffix not in PAGE_FILES or not path.is_file() or not path.is_relative_to(WEB.resolve()):
            raise HTTPException(404, name)
        return FileResponse(path, headers=NO_CACHE)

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
    uvicorn.run("app.server:app_from_env", factory=True, host="127.0.0.1", port=port, reload=True, app_dir=str(root),
                reload_dirs=[str(root / d) for d in ("core", "dataio", "app")], reload_includes=["*.py"])
