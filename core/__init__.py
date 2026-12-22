"""DataAnnotator core: the steps and the swappable parts they use.

Steps, one per command:
    fetch.py      images (and annotations they already have) into the collection, through dataio/; frames
                  no longer picked are removed
    annotate.py   the model's boxes on the images still to review
    export.py     approved boxes in training formats, in the layout
steps.py: each step from a collection's config, as main.py runs them.
review.py: for the GUI, which images need a person first, and who changed what.
backend.py: everything a GUI asks of the collections, as plain dicts; the GUI's server only routes to it.
config.py: reads collection configs, and writes them for the GUI (a new collection, a new frame rate).
export.py also knows the company's data root (DATA_ROOT) and exports into it.

Swappable parts, each picked by name in the config (plugins.py):
    collections/   where the collection's work is kept (the one source of truth)
    annotators/   models that propose boxes
    exporters/    label formats written on export

schema.py is the one data model they all share; meta.py says what each image is (farm, country, date ...).
"""
