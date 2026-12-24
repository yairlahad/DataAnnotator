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

## 3. No image twice in the training data
Built (core/duplicates.py): export stops on an image (md5) or recording already in another collection of the fruit
folder, and can export without them; the fruit folder's `frames.csv` lists every frame, kept up to date by export.
"Export as a new folder" is gone. Left:
- Repair the fruit `frames.csv` when it is wrong (a hand copy or delete on the share, two exports at once): a command
  that rebuilds it from the recordings' own `frames.csv`. Until then: delete it, the next export rebuilds it.
- Say it in the share's README (needs Noam's OK).
- The overlap made before the check: nicola_night_check's 256 images are also in pool/nicola; decide which keeps them.
- md5 finds exact copies only; a perceptual hash could warn about near-copies of images that are no video frames.

## 4. Segmentation
New collection shows the Segmentation task greyed out: it needs an annotator that draws masks (a second
`core/annotators/` file) and an export of `<frame>_seg.png` per the share's Segmentation README.
- The share's Segmentation folders (oranges, apples, cables) are still in the old layout (`video.json`, `index.csv`,
  `make_index.py`, `sources.csv`): convert them as OD was (`recording.json`, `frames.csv`, `collection.json`,
  `recordings.csv`), then check the draft `Segmentation/README.md` against the data and drop its draft note.

## 5. ArucoCleaner
The share's `ArucoCleaner/all` is in the old layout too, and DataAnnotator does not make its labels (`_clean.png`,
`_mask.png`). Convert it as OD was, then check the draft `ArucoCleaner/README.md` (what the model removes, the UVC
camera) and drop its draft note.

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
- Publish (`make publish`): copy the latest build to the share (first / replace / new, atomic).
- The GUI's Export button does both in one click; if the share is unreachable, the build is kept and the next
  click only publishes it.
- Open: builds link to `cache/` images (small, plus `make pack` to zip a standalone copy) or copy them.

## Other
- Who did a change or an export is the computer's login name; people sharing one account all show as it.
- Collection and Recording in core/schema.py, as the share's README lays them out: today the schema has only
  images, each repeating its recording's details (site, drone, flight ...) in its meta, and a recording is found by
  grouping images (core/meta.py `recording`, used by export and the collection menu).
- Docker (parked): `run.sh`: test it (needs the user in the docker group, and the NVIDIA container toolkit for the GPU, else annotate
  runs on the CPU); let `serve` run with no config (the collections page); New collection in the container sees only
  the folders mounted, so mount the folders a new local source needs.
- Move the repo to the `teveltech` GitHub org, then add the CI workflow that publishes the image to JFrog
  (as `algo-investigation-tools/.github/workflows/docker-template.yml`) and make `run.sh` pull it before building.
- Move dataio/ (the data fetcher) to its own repo so ObjectDetection can share it.
- Several links in one collection (e.g. a few flights): `source.path` as a list that fetch reads in turn, and a way
  to add links in New collection. Export and the menu already work per recording, and collection.json lists links.
- GUI: an Update button in a collection's menu (fetch new images, annotate them); meta fields in New collection for a
  local folder (company, site, date).
