# CLAUDE.md

Read README.md, `core/__init__.py`, `dataio/__init__.py` and `gui/README.md` first.

## Purpose
Label images fast: a model proposes boxes (masks later), a person reviews and fixes them in the GUI, and the
result is exported in training formats into the company layout.
The GUI has a collections page (make, prepare, change and delete collections; steps run as jobs, `gui/jobs.py`)
and a review page. What comes next is in FUTURE_IMPROVEMENTS.md.

## Rules
- `core/schema.py` is the one data model; every component speaks only its types.
- Collections, annotators and exporters are swappable: one file each, picked by `name` in the config
  (`core/plugins.py`), with a `create(**settings)`. A component file holds only what is its own.
- `dataio/` (getting images from a source in a format) imports nothing from `core/`: it may become its own repo.
- What an image is (farm, country, date ...) is decided only in `core/meta.py`.
- The collection is the only source of truth; exports are derived and never edited.
- The GUI reaches the collection only through `gui/server.py`'s API, which only routes to `core/backend.py`;
  another GUI can replace it.
- Format (exporter) and layout (path template in config) stay independent.
- Settings go in `configs/<collection>.yaml`; facts the code relies on stay as constants next to that code.
- Every function says its intent in a 1-3 line docstring. Docs say intent, not mechanics.
- `run.sh` runs every step in a container (`Dockerfile`: libraries only, the repo is mounted).
- No new directories without the user's agreement. Only models free for commercial use.

## Later
See [FUTURE_IMPROVEMENTS.md](FUTURE_IMPROVEMENTS.md); add new items there.
