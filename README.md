# DataAnnotator

DataAnnotator makes annotations for training data from images or videos. A model annotates every object you name
(e.g. "orange"), you check and fix its work in the browser, and the result is exported in training formats into the
company's folder layout. 

<p align="center"><a href="app/docs/review.jpg"><img src="app/docs/review.jpg" alt="Reviewing the model's boxes in the browser" width="760"></a></p>

## How it works

1. **Fetch**: bring images into a collection from a folder or MinIO (images, videos cut into frames, or a COCO / YOLO / CVAT dataset to fix).
2. **Filter**: leave out frames not worth labelling, such as blurry or near-identical ones.
3. **Annotate**: a model (Grounding DINO today) draws boxes from a text prompt such as "orange".
4. **Review**: in the browser, people verify and correct the model's boxes ([app/README.md](app/README.md)).
5. **Export**: once every image is complete (or only the done ones, if you choose so), the images and approved boxes go into the company's shared data store.

Each step's work is saved in the collection, so steps can be re-run, and people can stop and continue at any time.

## Getting started

1. **Get the code**

       git clone https://github.com/yairlahad/DataAnnotator.git && cd DataAnnotator

2. **Install** (once; installs uv if missing, then Python 3.12 and the libraries; torch in its GPU build when an
   NVIDIA GPU is found, else the smaller CPU build)

       make setup

3. **MinIO login** (only for images on MinIO): `cp .env.example .env`, then fill in the user and password.
4. **Connect the training data share** (160 today): in the file manager, Other Locations, `smb://10.10.20.160/rnd`.
   Exports go there; another location can be set as `DATA_ROOT` in `.env`.
5. **Start the app**: `make serve`, then open http://localhost:8000 and make a **New collection**. How to use the app
   is in [app/README.md](app/README.md).

## Without the browser

Describe the collection in one YAML file (which images, what to label, the model's settings), starting from the
example, then run the steps:

    cp configs/default.yaml configs/<collection>.yaml

    make fetch    <collection>   # bring the images in
    make filter   <collection>   # leave out blurry and near-identical frames (restorable)
    make annotate <collection>   # the model draws boxes
    make serve    <collection>   # review at http://localhost:8000
    make export   <collection>   # when every image is complete

Or with only Docker installed: `./run.sh fetch configs/<collection>.yaml` (same for the other steps).
The model uses the GPU when one is reachable, else the CPU.

## Good to know

- **Settings**: every collection, also one made in the browser, is its file `configs/<collection>.yaml`. Change the
  prompt there, then `make annotate <collection>`: the model runs again only on images still
  in review that these settings have not annotated, so work already done stays.
- **Where your work is**: `collections/<collection>/`, one file per image, saved on every edit. It is on this computer
  only, so copy it (with `configs/`) somewhere safe; shared storage is planned
  ([FUTURE_IMPROVEMENTS.md](FUTURE_IMPROVEMENTS.md)).
- **Images**: MinIO downloads, video frames and copies of folder images (also from the share) are kept in `cache/`;
  the collection points to them, so keep it. Review then works offline; only fetch and export need the source and share.
- **Export**: goes to `<DATA_ROOT>/<task>/<fruit>/<pool|test>/<collection>/<recording>/`, laid out as the README.md
  there describes: a `collection.json` and `recordings.csv` for the collection, a `recording.json` and `frames.csv`
  in each recording's folder. While it runs the collection can be viewed but not changed. Each export is noted in
  `collections/<collection>/exports.jsonl`. An image or recording already in another collection of the fruit folder
  stops the export, naming them; **Export without them** leaves them out ([core/duplicates.py](core/duplicates.py)).
