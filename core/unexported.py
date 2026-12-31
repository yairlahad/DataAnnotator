"""An export whose folder was deleted from the training data by hand: its collection counts as not exported again, so its
next export asks pool or test anew. The boxes and review stay, and the old exports stay noted (past_exports.jsonl)."""
from pathlib import Path

from core import config, duplicates, share


def gone(out):
    """Whether the export folder was deleted: only when the folder it was in can be listed and lacks it, so a share out
    of reach never looks like a deletion."""
    if share.unreachable(out):
        return False
    try:
        return Path(out).name not in {p.name for p in Path(out).parent.iterdir()}
    except OSError:
        return False


def forget(cfg, store):
    """Take back the collection's exported state if its export folder is gone; whether it was."""
    log = store.exports()
    if not log or not gone(log[-1]["to"]):
        return False
    duplicates.forget(log[-1]["to"])
    config.clear_part(cfg["_file"])
    store.forget_exports()
    return True
