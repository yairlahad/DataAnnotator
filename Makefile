# Shortcuts to run DataAnnotator (main.py). Run `make` to list them.
# `make fetch <collection>` runs on configs/<collection>.yaml (a path to a .yaml works too).

STEPS := fetch annotate export serve
# The word after a step is the collection: taken as CONFIG, and made a do-nothing goal so make does not try to build it.
ifneq ($(filter $(STEPS),$(firstword $(MAKECMDGOALS))),)
  COLLECTION := $(word 2,$(MAKECMDGOALS))
  ifneq ($(COLLECTION),)
    CONFIG := $(COLLECTION)
    $(eval .PHONY: $(COLLECTION))
    $(eval $(COLLECTION):;@:)
  endif
endif
CONFIG ?= example
CONFIG_FILE := $(if $(filter %.yaml,$(CONFIG)),$(CONFIG),configs/$(CONFIG).yaml)  # a full path works too
PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
# Every step loads .env (the MinIO login, git-ignored) when it exists. See .env.example.
RUN := set -a; [ ! -f .env ] || . ./.env; set +a; $(PY) main.py

.PHONY: help setup fetch annotate export serve

help:
	@echo "  make setup                  install uv if missing, then create .venv with the pinned libraries"
	@echo "  make fetch    <collection>  add the source's new images to the collection"
	@echo "  make annotate <collection>  the model's boxes on every image still to review"
	@echo "  make serve                  the collections page at http://localhost:8000"
	@echo "  make serve    <collection>  the same, opening that collection's review page"
	@echo "  make export   <collection>  copy images into the layout with their labels, once every image is done"

# torch's build: gpu when an NVIDIA GPU answers, else cpu (pyproject.toml)
TORCH := $(if $(shell nvidia-smi -L 2>/dev/null),gpu,cpu)

setup:
	@command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
	@echo "installing with the $(TORCH) build of torch"
	uv sync --extra $(TORCH)

fetch:
	$(RUN) fetch -c $(CONFIG_FILE)

annotate:
	$(RUN) annotate -c $(CONFIG_FILE)

export:
	$(RUN) export -c $(CONFIG_FILE)

serve:  # with no collection: the collections page
	$(RUN) serve $(if $(COLLECTION)$(filter-out example,$(CONFIG)),-c $(CONFIG_FILE))
