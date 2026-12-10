# Future improvements

Ideas agreed on but not built yet.

## 1. Frame picking methods
How a collection's frames are taken from its videos, chosen in New collection and in the Frames dialog of the
collections list (config `source.frames`, read by dataio/formats/video.py). Built: a fixed rate, frames per second
of video. Next, "A few per scene" (shown greyed out): cut candidates often, start a new scene when a frame's
perceptual hash (imagehash, BSD) differs enough from the scene's first, keep at most N sharp frames per scene, spread
across it, e.g. `frames: {per_scene: 3, scene_change: 0.3}`. Tune scene_change on a real flight first.

## 2. Re-annotate regions or images
Run the model again from the GUI on one image, a chosen set of images, or a zoomed area of an image (small fruit the
model missed at full size). New boxes join as unchecked; boxes already reviewed stay as they are.

## 3. Export to the 160 share
Export into the company layout on the 160 share (training_data_updated/<task>/<fruit>/<pool|test>/<collection>/<video>/,
rules in its README.md), set once in code so no collection's config needs an export section. Only the share's root
is a setting, in .env (it differs per machine). An Export button in the GUI, with its last run and who ran it.

## 4. Data storage
Today every collection is only on this machine (collections/<name>, git-ignored): a disk failure loses the review work.
- Where collections live so they are backed up and others can open them: the 160 share, MinIO, or a database collection.
- How others get and use configs: today configs/ is personal and git-ignored, apart from the example.
- Two or more annotators on one collection: who reviews which images, and how their saves avoid overwriting each
  other (a version check on save).
- Records point to images in the local cache; a shared collection should point to their place in MinIO
  (`meta.source` already holds it).

## Other
- `run.sh`: test it (needs the user in the docker group, and the NVIDIA container toolkit for the GPU, else annotate
  runs on the CPU); let `serve` run with no config (the collections page); New collection in the container sees only
  the folders mounted, so mount the folders a new local source needs.
- Move the repo to the `teveltech` GitHub org, then add the CI workflow that publishes the image to JFrog
  (as `algo-investigation-tools/.github/workflows/docker-template.yml`) and make `run.sh` pull it before building.
- Move dataio/ (the data fetcher) to its own repo so ObjectDetection can share it.
- Several links in one collection (e.g. a few flights): `source.path` as a list that fetch reads in turn, and a way
  to add links in New collection. Meta and export already work per image.
- GUI: an Update button in a collection's menu (fetch new images, annotate them); meta fields in New collection for a
  local folder (company, farm, date).
