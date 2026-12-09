"""DataAnnotator core: the steps and the swappable parts they use.

Steps, one per command:
    fetch.py      images (and labels they already have) into the project
    annotate.py   the model's boxes on the images still to review
    export.py     approved boxes in training formats, in the storage layout
review.py: for the GUI, which images need a person first, and who changed what.

Swappable parts, each picked by name in the config (plugins.py):
    sources/      where images come from
    stores/       where the project's work is kept (the one source of truth)
    annotators/   models that propose boxes
    exporters/    label formats written on export

schema.py is the one data model they all share.
"""
