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

## 3. Faster export: rebuild the index only when needed
Built: Export into the data root (DATA_ROOT, 160 today), Replace that updates only what changed, and a log of each
export. What stays slow is the data root's own `make_index.py` (in each fruit folder), run after every export: it
re-reads every label of the fruit folder over the network (about 16,000 for OD/oranges), minutes each time. Its
`index.csv` lists each image with its box count and the video.json fields, so the rebuild can be skipped when an
export adds or removes no image and keeps every image's box count (e.g. boxes only moved). A faster index itself
is the share owner's change (`index.csv` is never edited by hand, per its README).

## 4. No image twice in the training data (pending Noam's OK)
The data root's README rule 1: every frame is there once (checked by md5); rule 2: one video's frames never on two
sides (pool and test). Today export checks neither, and it already happened: nicola_night_check (256 images of
training_data/OD_datasets/oranges/nicola_night_dataset/train) duplicates part of pool/nicola, which Noam migrated
with Nicola's hand labels. "Export as a new folder" (_v2) also copies the same images again.
- Where the facts are: each fruit folder's `sources.csv` (image, md5, boxes, old_path) lists every image Noam's
  migration (build_od.py, 2026-12-07, old training_data/ -> training_data_updated/) brought in; nothing updates it
  since. `video.json` describes a folder only (its "local"/"minio" key holds just the first image's path).
- Agreed plan: one source of truth, `sources.csv`. Export appends a row per image it adds (md5 of the source image,
  computed locally, and where it came from) and removes rows of images it removes (Replace, deletions). Before
  writing, export computes the md5s of its images and stops when any is already in `sources.csv`, in pool or test,
  naming where. Videos can also be matched by folder name (<drone>_<flight>_<segment>_vid_<date>_<time>).
- Ask Noam first: `sources.csv` is his file and his README does not say others may write to it.
- Then reconsider "Export as a new folder": it always breaks rule 1.

## 5. Segmentation
New collection shows the Segmentation task greyed out: it needs an annotator that draws masks (a second
`core/annotators/` file) and an export of `<frame>_seg.png` per the data root's README.

## 6. Data storage
Today every collection is only on this machine (collections/<name>, git-ignored): a disk failure loses the review work.
- Where collections live so they are backed up and others can open them: the 160 share, MinIO, or a database collection.
- How others get and use configs: today configs/ is personal and git-ignored, apart from the example.
- Two or more annotators on one collection: who reviews which images, and how their saves avoid overwriting each
  other (a version check on save).
- Another person's app sees an export folder of the same collection name as already exported (no history of its
  own) and offers Replace, which would rewrite that export to match their collection. Allow Replace only on a
  folder this collection's own log (collections/<name>/exports.jsonl) exported; else only a new folder.
- The app's server listens only on this computer (127.0.0.1): a shared server for the team would need that opened.
- Records point to images in the local cache; a shared collection should point to their place in MinIO
  (`meta.source` already holds it).

## 7. Export and publish as two steps
Today export writes straight to the share, so it needs the VPN. Split when offline exports or other destinations
(MinIO, another machine) are needed:
- Build (`make export`): the layout, labels and a manifest into `exports/<collection>/<date>/`, offline.
- Publish (`make publish`): copy the latest build to the share (first / replace / new, atomic), then `make_index.py`.
- The GUI's Export button does both in one click; if the share is unreachable, the build is kept and the next
  click only publishes it.
- Open: builds link to `cache/` images (small, plus `make pack` to zip a standalone copy) or copy them.

## Other
- Who did a change or an export is the computer's login name; people sharing one account all show as it.
- Code tidy, agreed for later: fold core/steps.py into the step files (each reads its own part of the config);
  merge core/schema.py and core/meta.py into one file about an image.
- Docker (parked): `run.sh`: test it (needs the user in the docker group, and the NVIDIA container toolkit for the GPU, else annotate
  runs on the CPU); let `serve` run with no config (the collections page); New collection in the container sees only
  the folders mounted, so mount the folders a new local source needs.
- Move the repo to the `teveltech` GitHub org, then add the CI workflow that publishes the image to JFrog
  (as `algo-investigation-tools/.github/workflows/docker-template.yml`) and make `run.sh` pull it before building.
- Move dataio/ (the data fetcher) to its own repo so ObjectDetection can share it.
- Several links in one collection (e.g. a few flights): `source.path` as a list that fetch reads in turn, and a way
  to add links in New collection. Meta and export already work per image.
- GUI: an Update button in a collection's menu (fetch new images, annotate them); meta fields in New collection for a
  local folder (company, farm, date).
