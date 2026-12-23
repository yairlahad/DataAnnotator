"""Review: which images need a human first, and recording who changed what when a human saves an image."""
import re
from dataclasses import asdict, replace
from datetime import datetime, timezone

FINISHED = ("done", "deleted")  # image states out of review
DONE_LAST = -1.0  # doubt of an image a human marked done: always at the end of the queue
CONFIDENCE = 0.35  # default: model boxes scoring at least this are taken as likely right


def unfinished(records):
    """The images still in review: export waits until there are none."""
    return [r for r in records if r.status not in FINISHED]


def counts(records):
    """How many images the collection shows (deleted ones left out), how many are done, how many deleted."""
    return {"images": sum(r.status != "deleted" for r in records), "done": sum(r.status == "done" for r in records),
            "deleted": sum(r.status == "deleted" for r in records)}


def doubt(record, confidence=CONFIDENCE):
    """How much an image needs a look, 0..1: the share of its boxes not reviewed yet that score below confidence;
    1 when it has no boxes at all (fruit may have been missed); 0 when every box is reviewed."""
    if record.status in FINISHED:
        return DONE_LAST
    pending = [a.score for a in record.annotations if a.status == "auto"]
    if pending:
        return sum(s < confidence for s in pending) / len(pending)
    return 1.0 if not record.annotations else 0.0


def state(record):
    """Where an image is: "new" (no human change yet), "editing" (a human changed something), "done" or "deleted"."""
    if record.status in FINISHED:
        return record.status
    return "editing" if any(a.changed_by for a in record.annotations) else "new"


def queue(records, confidence=CONFIDENCE):
    """Records ordered by doubt, most doubtful first."""
    return sorted(records, key=lambda r: doubt(r, confidence), reverse=True)


def save(record, annotations, status, user):
    """Apply a human's version of the image: every annotation that differs from before is stamped with
    the user and the time, a reshaped box (even an approved one) becomes "edited", and the change goes in the history."""
    before = [asdict(a) for a in record.annotations]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    changed = [a for a in annotations if asdict(a) not in before]
    for i, a in enumerate(annotations):
        if a in changed and reshaped(a, record.annotations[i] if i < len(record.annotations) else None):
            a.status = "edited" if a.status in ("auto", "accepted") else a.status
    for a in changed:
        a.changed_by, a.changed_at = user, now
    completed = status == "done" and record.status != "done"
    if changed or completed:
        log(record, user, now[:10], len(changed), completed)
    record.annotations, record.status = annotations, status
    return record


def complete(record, user):
    """Finish the image as the page's Complete does: approve its unchecked and adjusted boxes, mark it done."""
    approved = [replace(a, status="accepted") if a.status in ("auto", "edited") else replace(a) for a in record.annotations]
    return save(record, approved, "done", user)


def delete(record, user, why="deleted", **details):
    """Take the image out of review and export, keeping its record, boxes and history so it can be restored and
    fetch does not bring it back; the history says who deleted it, when, why, and where it stood, plus any details
    (e.g. copy_of: the id of the image it is a near-copy of)."""
    record.history.append({**event(user, why), "was": record.status, **details})
    record.status = "deleted"
    return record


def deletion(record):
    """Why a deleted image was deleted, short for the image table: "Blurry", "Copy of 320" or "Copy of IMG_12" (with
    copy_of: the copied image's id), "By hand", or any other reason's text without its details; None when not deleted."""
    if record.status != "deleted":
        return None
    last = next((h for h in reversed(record.history) if "was" in h), {})
    why = re.sub(r"^dropped: | \(.*\)$", "", last.get("event", "deleted"))
    label = {"deleted": "By hand"}.get(why) or re.sub(r"^near-copy of (frame )?", "Copy of ", why)
    return {"reason": label[:1].upper() + label[1:], **({"copy_of": last["copy_of"]} if "copy_of" in last else {})}


def restore(record, user, why="restored"):
    """A deleted image back where it stood before (todo or done), boxes as they were; the history says who and why."""
    was = next((h.get("was") for h in reversed(record.history) if "was" in h), "todo")
    record.status = was if was != "deleted" else "todo"
    record.history.append(event(user, why))
    return record


def event(user, what):
    """A history entry for something done to the whole image, e.g. "deleted"."""
    return {"by": user, "day": datetime.now(timezone.utc).date().isoformat(), "boxes": 0, "completed": False, "event": what}


def reshaped(new, old):
    """True when a person moved, resized or relabelled a box (or drew it): not when they only approved or removed it."""
    return old is None or new.shape != old.shape or new.label != old.label


def log(record, user, day, boxes, completed):
    """Add to the image's history: one entry per person per day, so it stays short however often they save."""
    last = record.history[-1] if record.history else None
    if last and last["by"] == user and last["day"] == day:
        last["boxes"] += boxes
        last["completed"] = last["completed"] or completed
    else:
        record.history.append({"by": user, "day": day, "boxes": boxes, "completed": completed})
