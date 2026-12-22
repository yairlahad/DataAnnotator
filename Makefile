# Shortcuts to run DataAnnotator (main.py). Run `make` to list them.
# `make <command> <collection>` runs main.py's command on configs/<collection>.yaml (a path to a .yaml works too).

# Any goal but help and setup is a command of main.py. The word after it is the collection: taken as CONFIG, and made a
# do-nothing goal so make does not try to build it.
COMMAND := $(filter-out help setup,$(firstword $(MAKECMDGOALS)))
ifneq ($(COMMAND),)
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
# Every command loads .env (the MinIO login, git-ignored) when it exists. See .env.example.
RUN := set -a; [ ! -f .env ] || . ./.env; set +a; $(PY) main.py

.PHONY: help setup $(COMMAND)

help:
	@echo "  make setup                   install uv if missing, then create .venv with the pinned libraries"
	@echo "  make <command> <collection>  a command of main.py on configs/<collection>.yaml; serve needs no collection"
	@$(PY) main.py -h | sed -n '/^commands:/,/^$$/p'

# torch's build: gpu when an NVIDIA GPU answers, else cpu (pyproject.toml)
TORCH := $(if $(shell nvidia-smi -L 2>/dev/null),gpu,cpu)

setup:
	@command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
	@echo "installing with the $(TORCH) build of torch"
	uv sync --extra $(TORCH)

$(COMMAND):  # serve with no collection: the collections page
	$(RUN) $@ $(if $(COLLECTION)$(filter-out example,$(CONFIG)),-c $(CONFIG_FILE))
