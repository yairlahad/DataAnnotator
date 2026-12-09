"""Review: which images need a human first, and recording who changed what when a human saves an image."""
from dataclasses import asdict
from datetime import datetime, timezone

DONE_LAST = -1.0  # doubt of an image a human marked done: always at the end of the queue


def doubt(record):
    """How much an image needs a look, 0..1: 1 - the lowest score not reviewed yet; 1 when it has no boxes at all
    (fruit may have been missed); 0 when every box is reviewed."""
    if record.status == "done":
        return DONE_LAST
    pending = [a.score for a in record.annotations if a.status == "auto"]
    if pending:
        return 1 - min(pending)
    return 1.0 if not record.annotations else 0.0


def state(record):
    """Where an image is: "new" (no human change yet), "editing" (a human changed something) or "done"."""
    if record.status == "done":
        return "done"
    return "editing" if any(a.changed_by for a in record.annotations) else "new"


def queue(records):
    """Records ordered by doubt, most doubtful first."""
    return sorted(records, key=doubt, reverse=True)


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
