# DataAnnotator

DataAnnotator makes annotations for training data from images or videos. A model annotates every object you name
(e.g. "orange"), you check and fix its work in the browser, and the result is exported in training formats into the
company's folder layout. Boxes today; segmentation masks later.

## How it works

1. **Fetch**: bring images into a collection from a folder or MinIO (images, videos cut into frames, or a COCO / YOLO / CVAT dataset to fix).
2. **Annotate**: a model (Grounding DINO today) draws boxes from a text prompt such as "orange".
3. **Review**: in the browser, fix what the model got wrong and approve the rest ([gui/README.md](gui/README.md)).
4. **Export**: once every image is done, the images and approved boxes (YOLO) into the company's training data.

Each step's work is saved in the collection, so steps can be re-run, and people can stop and continue at any time.

## Getting started

1. **Get the code**

       git clone https://github.com/yairlahad/DataAnnotator.git && cd DataAnnotator

2. **Install** (once; installs uv if missing, then Python 3.12 and the libraries; torch in its GPU build when an
   NVIDIA GPU is found, else the smaller CPU build)

       make setup

3. **MinIO login** (only for images on MinIO): `cp .env.example .env`, then fill in the user and password.

Then start a collection, in the browser or from the command line.

### In the browser: start to finish

1. **Connect the training data share** (160 today): in the file manager, Other Locations, `smb://10.10.20.160/rnd`.
   Exports go there; another location can be set as `DATA_ROOT` in `.env`.
2. **Start the app**: `make serve`, then open http://localhost:8000.
3. **New collection**: paste a MinIO link (the folder's URL from the MinIO web console) or press **Browse** to pick a
   folder; give it a name; choose media (video or images), task (OD), fruit, and Pool or Test. Press **Create**.
4. **Wait**: the list shows the images coming in, then the model drawing boxes. The collection opens when ready.
5. **Review**: open it, fix the model's boxes and press **Complete** on each image ([gui/README.md](gui/README.md)).
6. **Export**: when every image is done, press **Export** (top right). The list then marks the collection
   **Exported**. Pressing Export again offers to replace that export or write a new folder beside it.

### From the command line

Describe the collection in one YAML file (which images, what to label, the model's settings), starting from the
example, then run the steps:

    cp configs/example.yaml configs/<collection>.yaml

    make fetch    <collection>   # bring the images in
    make filter   <collection>   # move blurry and near-copy images to Deleted, restorable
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
- **Images**: MinIO downloads, video frames and copies of folder images (also from the share) are kept in `cache/`;
  the collection points to them, so keep it. Review then works offline; only fetch and export need the source and share.
- **Frames**: on the collections page, change how many frames are kept per second of
  video (new ones are added and annotated; frames no longer picked are removed, with any work done on them) and turn
  the Blurry and Near-copy filters on or off (only the filter runs again).
- **Delete**: a collection (collections page) loses its boxes and review work; the images stay on disk. An image
  (review page) only leaves review and export, and can be restored.
- **Export**: goes to `<DATA_ROOT>/<task>/<fruit>/<pool|test>/<collection>/<video>/`, as the README.md there asks,
  and rebuilds its index. While it runs the collection can be viewed but not changed. Each export is noted in
  `collections/<collection>/exports.jsonl` (hover Exported in the list).
