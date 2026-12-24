"""DataAnnotator core: the commands main.py runs and the swappable parts they use.

One file per command, each with its function that takes a collection's config (main.py lists them):
    fetch.py      images (and annotations they already have) into the collection, through dataio/; frames
                  no longer picked are removed
    filter.py     blurry and near-copy video frames moved to Deleted, restorable
    annotate.py   the model's boxes on the images still to review
    export.py     approved boxes in training formats, in the layout
review.py: for the GUI, which images need a person first, and who changed what.
backend.py: everything a GUI asks of the collections, as plain dicts; the GUI's server only routes to it.
config.py: reads collection configs, and writes them for the GUI (a new collection, a new frame rate).
duplicates.py: export's check that no image or recording goes into the training data twice.
share.py: the company's training data share (DATA_ROOT): reachable or not, how places on it are named.

Swappable parts, each picked by name in the config (plugins.py):
    collections/   where the collection's work is kept (the one source of truth)
    annotators/   models that propose boxes
    exporters/    label formats written on export

schema.py is the one data model they all share; meta.py says what each image is (site, country, date ...).
"""
