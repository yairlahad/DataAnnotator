# Shortcuts to run DataAnnotator (main.py). Run `make` to list them. CONFIG=configs/<project>.yaml picks the project.

CONFIG ?= configs/example.yaml
PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: help setup fetch annotate export serve

help:
	@echo "  make setup     install uv if missing, then create .venv with the pinned libraries"
	@echo "  make fetch     add the source's new images to the store"
	@echo "  make annotate  the model's boxes on every image still to review"
	@echo "  make export    copy images into the storage layout with their labels"
	@echo "  make serve     the review GUI at http://localhost:8000"

setup:
	@command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
	uv sync

fetch:
	$(PY) main.py fetch -c $(CONFIG)

annotate:
	$(PY) main.py annotate -c $(CONFIG)

export:
	$(PY) main.py export -c $(CONFIG)

serve:
	$(PY) main.py serve -c $(CONFIG)
