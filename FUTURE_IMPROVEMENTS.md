# Future improvements

Ideas agreed on but not built yet.

- Test `run.sh`: needs the user in the docker group, and the NVIDIA container toolkit for the GPU (else annotate runs on the CPU).
- Move the repo to the `teveltech` GitHub org, then add the CI workflow that publishes the image to JFrog
  (as `algo-investigation-tools/.github/workflows/docker-template.yml`) and make `run.sh` pull it before building.
- Data fetcher: check all `teveltech` repos for an existing one (`InvestigationDataLoader` has a MinIO connector),
  then consider moving it to its own repo so ObjectDetection can share it.
- Relate export to the source: let the export layout use where an image came from (e.g. its MinIO flight folder),
  not only its meta.
- Run the steps from the review GUI (localhost:8000): buttons for fetch, annotate and export, so no make command is
  needed after `make serve`.
- Sharing (may be more a team practice than code):
  - Where projects (projects/<name>) live so others can open them: a shared drive, MinIO, or a database project.
  - How others get and use configs: today configs/ is personal and git-ignored, apart from the example.
  - Two or more annotators on one project: who reviews which images, and how their saves avoid overwriting each other.
