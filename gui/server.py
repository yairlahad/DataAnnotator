"""The review GUI's web server: a small JSON API over the store, and the page's files.

Another GUI can replace this one by speaking the same API, or by using the store directly.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from core import review
from core.schema import Annotation, from_dict, to_dict

HERE = Path(__file__).parent
PAGE_FILES = {".html", ".js", ".css"}  # what the page may load from this folder
NO_CACHE = {"Cache-Control": "no-cache"}  # the browser re-checks the page files, so a reload always gets the latest


def create_app(store, classes, user, project):
    """The web app reviewing the store's images with these classes, saving changes as user; project names the
    project and where its images and work live, for the page to show."""
    app = FastAPI()

    def record(image_id):
        """One record, or a 404 for an unknown id."""
        if not store.has(image_id):
            raise HTTPException(404, f"no image {image_id}")
        return store.load(image_id)

    @app.get("/")
    def page():
        """The review page."""
        return FileResponse(HERE / "index.html", headers=NO_CACHE)

    @app.get("/{name}")
    def page_file(name: str):
        """One of the page's own files (scripts, styles)."""
        path = HERE / name
        if path.suffix not in PAGE_FILES or not path.is_file():
            raise HTTPException(404, name)
        return FileResponse(path, headers=NO_CACHE)

    @app.get("/api/config")
    def config():
        """Classes (in key order 1..9), the reviewing user and the project."""
        return {"classes": classes, "user": user, "project": project}

    @app.get("/api/images")
    def images():
        """The review queue: every image with its size, box count, doubt, state and who edited it, most doubtful first."""
        return [{"id": r.id, "name": Path(r.path).name, "width": r.width, "height": r.height, "boxes": sum(a.status != "rejected" for a in r.annotations),
                 "doubt": round(review.doubt(r), 3), "status": r.status, "state": review.state(r),
                 "editors": sorted({h["by"] for h in r.history})}
                for r in review.queue(store.records())]

    @app.get("/api/images/{image_id}")
    def image(image_id: str):
        """One image's record."""
        return to_dict(record(image_id))

    @app.get("/api/images/{image_id}/file")
    def image_file(image_id: str):
        """The image itself."""
        return FileResponse(record(image_id).path)

    @app.put("/api/images/{image_id}")
    def save(image_id: str, body: dict):
        """Save a human's version of the image's annotations and state."""
        anns = from_dict({**to_dict(record(image_id)), "annotations": body["annotations"]}).annotations
        r = review.save(record(image_id), anns, body["status"], user)
        store.save(r)
        return to_dict(r)

    return app
