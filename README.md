# DataAnnotator

Label images fast: a model draws the boxes, a person checks and fixes them, and the result is exported
in training formats into the company's folder layout. Boxes today; masks can join later.

## How it works

1. **Fetch**: bring images into a project, with any labels they already have.
2. **Annotate**: a model (Grounding DINO today) draws boxes from a text prompt such as "orange".
3. **Review**: in the browser, fix what the model got wrong and approve the rest ([gui/README.md](gui/README.md)).
4. **Export**: the approved boxes, as COCO and / or YOLO, into the company folder layout.

Each step's work is saved in the project, so steps can be re-run, and people can stop and continue at any time.

## Run

    make setup                                    # once
    make fetch    CONFIG=configs/<project>.yaml
    make annotate CONFIG=configs/<project>.yaml
    make serve    CONFIG=configs/<project>.yaml   # then open http://localhost:8000
    make export   CONFIG=configs/<project>.yaml

## A project

A project is one config file: where the images come from, the classes and their prompts, the model,
where the work is kept and how the export is laid out. Start from [configs/example.yaml](configs/example.yaml).

## Swapping parts

Where images come from, where work is kept, which model annotates and which formats are written are each
one small file, picked by name in the config. Adding one (a cloud bucket, a database, another model, the
company format) is adding a file; nothing else changes. See [core/__init__.py](core/__init__.py).
