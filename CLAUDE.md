# CLAUDE.md

Read README.md, `core/__init__.py` and `gui/README.md` first.

## Purpose
Label images fast: a model proposes boxes (masks later), a person reviews and fixes them in the GUI, and the
result is exported in training formats into the company storage layout.
Next: container + run.sh; the company storage layout (pending, a path template in the config); re-running the
annotator on a zoomed area from the GUI.

## Rules
- `core/schema.py` is the one data model; every component speaks only its types.
- Stores, sources, annotators and exporters are swappable: one file each, picked by `name` in the config
  (`core/plugins.py`), with a `create(**settings)`. A component file holds only what is its own.
- The store is the only source of truth; exports are derived and never edited.
- The GUI reaches the project only through `gui/server.py`'s API; another GUI can replace it.
- Format (exporter) and storage layout (path template in config) stay independent.
- Settings go in `configs/<project>.yaml`; facts the code relies on stay as constants next to that code.
- Every function says its intent in a 1-3 line docstring. Docs say intent, not mechanics.
- No new directories without the user's agreement. Only models free for commercial use.
