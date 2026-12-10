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

3. **Describe your collection** in one YAML file: which images to use, what to label, and where the results go.
   Start from the example:

       cp configs/example.yaml configs/<collection>.yaml

4. **MinIO login** (only for images on MinIO): `cp .env.example .env`, then fill in the user and password.
   For `source.path`, copy the folder's URL from the MinIO web console.

5. **Run the steps**, or run `make serve` and press **New collection** at http://localhost:8000 (it fetches and annotates
   for you)

       make fetch    <collection>   # bring the images in
       make annotate <collection>   # the model draws boxes
       make serve    <collection>   # review at http://localhost:8000
       make export   <collection>   # when every image is done

Or with only Docker installed: `./run.sh fetch configs/<collection>.yaml` (same for annotate, serve, export).
The model uses the GPU when one is reachable, else the CPU.
