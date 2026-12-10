# DataAnnotator

DataAnnotator makes annotations for training data from images or videos. A model annotates every object you name
(e.g. "orange"), you check and fix its work in the browser, and the result is exported in training formats into the
company's folder layout. Boxes today; segmentation masks later.

## How it works

1. **Fetch**: bring images into a collection from a folder or MinIO (images, videos cut into frames, or a COCO / YOLO /
   CVAT dataset to fix), with what each image is (farm, country, date ...) read from its source.
2. **Annotate**: a model (Grounding DINO today) draws boxes from a text prompt such as "orange".
3. **Review**: in the browser, fix what the model got wrong and approve the rest ([gui/README.md](gui/README.md)).
4. **Export**: once every image is done, the approved boxes, as COCO and / or YOLO, into the company layout.

Each step's work is saved in the collection, so steps can be re-run, and people can stop and continue at any time.

## Getting started

1. **Get the code**

       git clone https://github.com/yairlahad/DataAnnotator.git && cd DataAnnotator

2. **Install** (once; installs uv if missing, then Python 3.12 and the libraries)

       make setup

3. **MinIO login** (only for images on MinIO): `cp .env.example .env`, then fill in the user and password.

Then start a collection, in the browser or from the command line.

### In the browser

    make serve        # then open http://localhost:8000

Press **New collection**, give it a MinIO link (copy the folder's URL from the MinIO web console) or a folder on
this computer, a name, and what it holds. It brings the images in and the model draws its boxes; the list shows how
far it is, and the collection opens for review when ready ([gui/README.md](gui/README.md)).

### From the command line

Describe the collection in one YAML file (which images, what to label, the model's settings), starting from the
example, then run the steps:

    cp configs/example.yaml configs/<collection>.yaml

    make fetch    <collection>   # bring the images in
    make annotate <collection>   # the model draws boxes
    make serve    <collection>   # review at http://localhost:8000
    make export   <collection>   # when every image is done

Or with only Docker installed: `./run.sh fetch configs/<collection>.yaml` (same for annotate, serve, export).
The model uses the GPU when one is reachable, else the CPU.

## Good to know

- **Settings**: every collection, also one made in the browser, is its file `configs/<collection>.yaml`. Change the
  prompt or the model's threshold there, then `make annotate <collection>`: it redraws boxes only on images still
  to review, so work already done stays.
- **Where your work is**: `collections/<collection>/`, one file per image, saved on every edit. It is on this computer
  only, so copy it (with `configs/`) somewhere safe; shared storage is planned
  ([FUTURE_IMPROVEMENTS.md](FUTURE_IMPROVEMENTS.md)).
- **Images**: MinIO downloads and video frames are kept in `cache/`; the collection points to them, so keep it.
- **Frames** (video): on the collections page, Frames changes how many frames are kept per second of video. New ones
  are added and annotated; frames no longer picked are removed, with any work done on them.
- **Delete**: a collection (collections page) loses its boxes and review work; the images stay on disk. An image
  (review page) only leaves review and export, and can be restored.
- **Export**: goes to the config's `export.out`, a new folder each time, in COCO and / or YOLO. Writing into the
  company layout on the 160 share is planned.
