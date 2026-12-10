# Future improvements

Ideas agreed on but not built yet.

- Test `run.sh`: needs the user in the docker group, and the NVIDIA container toolkit for the GPU (else annotate runs on the CPU).
- Move the repo to the `teveltech` GitHub org, then add the CI workflow that publishes the image to JFrog
  (as `algo-investigation-tools/.github/workflows/docker-template.yml`) and make `run.sh` pull it before building.
- Move dataio/ (the data fetcher) to its own repo so ObjectDetection can share it.
- Diverse frame picking from videos, instead of every Nth frame (`frame_step`): cut candidates often (e.g. every
  3rd frame), start a new scene when a frame's perceptual hash (imagehash, BSD) differs enough from the scene's first,
  keep at most N sharp frames per scene, spread across it. Config e.g. `frames: {every: 3, per_scene: 3,
  scene_change: 0.3}`, in dataio/formats/video.py. Tune scene_change on a real flight first.
- Turn the make runs into buttons in the review GUI (localhost:8000): fetch, annotate and export start from the page
  and show their progress, so no make command is needed after `make serve`.
- Sharing (may be more a team practice than code):
  - Where projects (projects/<name>) live so others can open them: a shared drive, MinIO, or a database project.
  - How others get and use configs: today configs/ is personal and git-ignored, apart from the example.
  - Two or more annotators on one project: who reviews which images, and how their saves avoid overwriting each other.
