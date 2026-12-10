"""The review GUI's web server: a small JSON API over the project, and the page's files.

Another GUI can replace this one by speaking the same API, or by using the project directly.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from core import review
from core.schema import Annotation, from_dict, to_dict

HERE = Path(__file__).parent
PAGE_FILES = {".html", ".js", ".css"}  # what the page may load from this folder
NO_CACHE = {"Cache-Control": "no-cache"}  # the browser re-checks the page files, so a reload always gets the latest


def source_folder(record):
    """The readable folder an image came from (bucket/folder for MinIO), or "" when unknown."""
    src = record.meta.get("source", {})
    folder = str(Path(src.get("path", "")).parent) if src.get("path") else ""
    return f"{src['bucket']}/{folder}" if src.get("bucket") else folder


def video_of(record):
    """The video an image was cut from: its path, frames per second, frame count and the step kept; None for a photo."""
    src = record.meta.get("source", {})
    return {k: src[k] for k in ("path", "fps", "frames", "frame_step")} if "fps" in src else None


def create_app(project, classes, user, about, confidence=review.CONFIDENCE):
    """The web app reviewing the project's images with these classes, saving changes as user; about gives the
    project's name, source and folder, for the page to show; confidence sets doubt (core/review.py)."""
    app = FastAPI()

    def record(image_id):
        """One record, or a 404 for an unknown id."""
        if not project.has(image_id):
            raise HTTPException(404, f"no image {image_id}")
        return project.load(image_id)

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
        return {"classes": classes, "user": user, "project": about}

    @app.get("/api/images")
    def images():
        """The review queue: every image with its size, box count, doubt, state, meta (without its source), source folder
        and who edited it,
        most doubtful first."""
        return [{"id": r.id, "name": Path(r.path).name, "width": r.width, "height": r.height, "boxes": sum(a.status != "rejected" for a in r.annotations),
                 "doubt": round(review.doubt(r, confidence), 3), "status": r.status, "state": review.state(r),
                 "meta": {k: v for k, v in r.meta.items() if k != "source"}, "folder": source_folder(r),
                 "editors": sorted({h["by"] for h in r.history}), "video": video_of(r)}
                for r in review.queue(project.records(), confidence)]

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
        r = record(image_id)
        anns = from_dict({**to_dict(r), "annotations": body["annotations"]}).annotations
        r = review.save(r, anns, body["status"], user)
        project.save(r)
        return to_dict(r)

    @app.delete("/api/images/{image_id}")
    def delete(image_id: str):
        """Mark the image deleted: out of review and export, its record kept so it can be restored."""
        project.save(review.delete(record(image_id), user))
        return {"deleted": image_id}

    @app.post("/api/images/{image_id}/restore")
    def restore(image_id: str):
        """A deleted image back in review."""
        project.save(review.restore(record(image_id), user))
        return {"restored": image_id}

    return app
