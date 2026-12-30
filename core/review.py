"""Review: which images need a human first, and recording who changed what when a human saves an image.

A model's boxes are all kept, down to a low score. Those nobody has checked that score below the image's threshold (the
one picked on its confidence bar, else start: the collection's) are hidden: not counted, not approved by Complete, not
exported. A box a person approved, adjusted or drew never hides."""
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


def unchecked_model_box(a):
    """A box a model drew that no person has looked at yet: a new run replaces it, the confidence bar may hide it."""
    return a.status == "auto" and not a.made_by.startswith(("human", "import:"))


def threshold(record, start):
    """The score below which the image's unchecked model boxes are hidden."""
    return start if record.threshold is None else record.threshold


def shown(record, start=0.0):
    """The image's boxes that its threshold does not hide."""
    at = threshold(record, start)
    return [a for a in record.annotations if not (unchecked_model_box(a) and a.score < at)]


def doubt(record, confidence=CONFIDENCE, start=0.0):
    """How much an image needs a look, 0..1: the share of its shown boxes not reviewed yet that score below
    confidence; 1 when it shows no boxes at all (fruit may have been missed); 0 when every box is reviewed."""
    if record.status in FINISHED:
        return DONE_LAST
    boxes = shown(record, start)
    pending = [a.score for a in boxes if a.status == "auto"]
    if pending:
        return sum(s < confidence for s in pending) / len(pending)
    return 0.0 if boxes else 1.0


def state(record):
    """Where an image is: "new" (no human change yet), "editing" (a human changed something), "done" or "deleted"."""
    if record.status in FINISHED:
        return record.status
    return "editing" if record.threshold is not None or any(a.changed_by for a in record.annotations) else "new"


def queue(records, confidence=CONFIDENCE, start=0.0):
    """Records ordered by doubt, most doubtful first."""
    return sorted(records, key=lambda r: doubt(r, confidence, start), reverse=True)


def save(record, annotations, status, user, at=None):
    """Apply a human's version of the image: every annotation that differs from before is stamped with
    the user and the time, a reshaped box (even an approved one) becomes "edited", and the change goes in the history. at: the image's
    threshold; a done image keeps one, so changing the collection's later does not change what it shows."""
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
    record.annotations, record.status, record.threshold = annotations, status, at
    return record


def complete(record, user, start=0.0):
    """Finish the image as the page's Complete does: approve its shown unchecked and adjusted boxes, mark it done."""
    boxes = {id(a) for a in shown(record, start)}
    approved = [replace(a, status="accepted") if a.status in ("auto", "edited") and id(a) in boxes else replace(a)
                for a in record.annotations]
    return save(record, approved, "done", user, threshold(record, start))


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
