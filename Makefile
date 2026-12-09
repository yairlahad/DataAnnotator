# Shortcuts to run DataAnnotator (main.py). Run `make` to list them. CONFIG=<project> picks configs/<project>.yaml.

CONFIG ?= example
CONFIG_FILE := $(if $(filter %.yaml,$(CONFIG)),$(CONFIG),configs/$(CONFIG).yaml)  # a full path works too
PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
# Every step loads .env (the MinIO login, git-ignored) when it exists. See .env.example.
RUN := set -a; [ ! -f .env ] || . ./.env; set +a; $(PY) main.py

.PHONY: help setup fetch annotate export serve

help:
	@echo "  make setup     install uv if missing, then create .venv with the pinned libraries"
	@echo "  make fetch     add the source's new images to the project"
	@echo "  make annotate  the model's boxes on every image still to review"
	@echo "  make export    copy images into the layout with their labels"
	@echo "  make serve     the review GUI at http://localhost:8000"

setup:
	@command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
	uv sync

fetch:
	$(RUN) fetch -c $(CONFIG_FILE)

annotate:
	$(RUN) annotate -c $(CONFIG_FILE)

export:
	$(RUN) export -c $(CONFIG_FILE)

serve:
	$(RUN) serve -c $(CONFIG_FILE)
