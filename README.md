# DataAnnotator

Label images fast: a model draws the boxes, a person checks and fixes them, and the result is exported
in training formats into the company layout. Boxes today; masks can join later.

## How it works

1. **Fetch**: bring images into a project from a folder or MinIO (images, videos cut into frames, or a COCO / YOLO /
   CVAT dataset to fix), with what each image is (farm, country, date ...) read from its source.
2. **Annotate**: a model (Grounding DINO today) draws boxes from a text prompt such as "orange".
3. **Review**: in the browser, fix what the model got wrong and approve the rest ([gui/README.md](gui/README.md)).
4. **Export**: once every image is done, the approved boxes, as COCO and / or YOLO, into the company layout.

Each step's work is saved in the project, so steps can be re-run, and people can stop and continue at any time.

## Run

    make setup                                    # once
    make fetch    CONFIG=<project>
    make annotate CONFIG=<project>
    make serve    CONFIG=<project>   # then open http://localhost:8000
    make export   CONFIG=<project>

To fetch a flight from MinIO, copy the folder's URL from the MinIO web console into the config's `source.path`
(see [configs/flight.yaml](configs/flight.yaml)). The login is read from
`.env` once: `cp .env.example .env`, then fill in the user and password.

Or in a container, with nothing to install but Docker:

    ./run.sh fetch    configs/<project>.yaml      # same for annotate, serve, export

The first run builds the image (a few minutes). The model uses the GPU when Docker can reach it
(NVIDIA container toolkit), else the CPU.

## A project

A project is one config file: where the images come from, the classes, the model and its prompts,
where the work is kept and how the export is laid out. Start from [configs/example.yaml](configs/example.yaml).

## Swapping parts

Where images come from ([dataio/](dataio/__init__.py)), where work is kept, which model annotates and which formats are written are each
one small file, picked by name in the config. Adding one (a cloud bucket, a database, another model, the
company format) is adding a file; nothing else changes. See [core/__init__.py](core/__init__.py).
