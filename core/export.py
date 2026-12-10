"""Export: copy each image into its folder of the layout and write its labels there in every format asked.

The layout is a path template over an image's metadata plus the export's part (the dataset split,
e.g. pool), e.g. "{fruit}/{part}/{country}/{scene}"; an empty layout puts everything in one folder.
"""
import shutil
from collections import defaultdict
from pathlib import Path


def folder(layout, record, part):
    """The image's folder under the export root, from its metadata and the part."""
    try:
        return layout.format(**{**record.meta, "part": part})
    except KeyError as e:
        raise ValueError(f"image {record.path} has no '{e.args[0]}' in its metadata, needed by the layout") from None


def kept(record, classes, statuses):
    """The annotations to export: a known class and a review status to keep."""
    return [a for a in record.annotations if a.label in classes and a.status in statuses]


def unfinished(records):
    """The images still in review (not done, not deleted): export waits until there are none."""
    return [r for r in records if r.status not in ("done", "deleted")]


def run(records, exporters, classes, statuses, layout, part, out_root):
    """out_root/<folder>/ with the images and their label files; out_root must be new, so no stale files stay.
    Only a finished project is exported: ValueError while any image is still in review."""
    records = list(records)
    if left := unfinished(records):
        raise ValueError(f"{len(left)} of {len(records)} images are not done yet; complete them in the GUI first")
    out_root = Path(out_root)
    out_root.mkdir(parents=True)
    groups = defaultdict(list)
    for r in records:
        if r.status != "deleted":
            groups[folder(layout, r, part)].append(r)
    for sub, group in groups.items():
        out_dir = out_root / sub
        out_dir.mkdir(parents=True, exist_ok=True)
        items = [(copy_image(r, out_dir), r, kept(r, classes, statuses)) for r in group]
        for exporter in exporters:
            exporter.write(items, classes, out_dir)
    return out_root


def copy_image(record, out_dir):
    """Copy the image into out_dir under its own name; two images of one folder may not share a name."""
    src = Path(record.path)
    dst = out_dir / src.name
    if dst.exists():
        raise ValueError(f"two images named {src.name} land in {out_dir}: add a layout level that tells them apart")
    shutil.copy2(src, dst)
    return dst.name
