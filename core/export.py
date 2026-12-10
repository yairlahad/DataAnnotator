"""Export: copy each image into its folder of the layout and write its labels there in every format asked.
A folder of frames from one video also gets a video.json: where the video came from and how it was labelled.

The layout is a path template over an image's metadata plus the export's part (the dataset split,
e.g. pool), e.g. "{fruit}/{part}/{country}/{scene}"; an empty layout puts everything in one folder.
"""
import json
import shutil
from collections import defaultdict
from pathlib import Path

EXPORTED = ("accepted", "edited")  # box review states that go out: approved or adjusted by a person


def folder(layout, record, part):
    """The image's folder under the export root, from its metadata and the part."""
    try:
        return layout.format(**{**record.meta, "part": part})
    except KeyError as e:
        raise ValueError(f"image {record.path} has no '{e.args[0]}' in its metadata, needed by the layout") from None


def kept(record, classes):
    """The annotations to export: a known class, approved or adjusted by a person."""
    return [a for a in record.annotations if a.label in classes and a.status in EXPORTED]


def unfinished(records):
    """The images still in review (not done, not deleted): export waits until there are none."""
    return [r for r in records if r.status not in ("done", "deleted")]


def run(records, exporters, classes, layout, part, out_root):
    """out_root/<folder>/ with the images and their label files; out_root must be new, so no stale files stay.
    Only a finished collection is exported: ValueError while any image is still in review."""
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
        items = [(copy_image(r, out_dir), r, kept(r, classes)) for r in group]
        for exporter in exporters:
            exporter.write(items, classes, out_dir)
        if about := video_info(out_dir.name, group, sum(len(k) for _, _, k in items)):
            (out_dir / "video.json").write_text(json.dumps(about, indent=1))
    return out_root


def video_info(name, group, boxes):
    """What a folder of one video's frames holds, for its video.json: the video's meta, where it is on MinIO, who
    labelled it, and how many frames and boxes; None when the images are not video frames."""
    meta, src = group[0].meta, group[0].meta.get("source", {})
    if "fps" not in src:
        return None
    models = sorted({a.made_by.split(":")[0] for r in group for a in r.annotations if not a.made_by.startswith("human")})
    people = sorted({h["by"] for r in group for h in r.history if not h.get("event")})
    time = meta.get("time", "")
    return {"name": name, "video": Path(src["path"]).stem,
            **{k: v for k, v in meta.items() if k != "source"},
            "time": f"{time[:2]}:{time[2:4]}:{time[4:6]}" if len(time) == 6 and time.isdigit() else time,
            src.get("type", "source"): f"{src.get('bucket', '')}/{src['path']}".lstrip("/"),  # e.g. "minio": bucket/path
            "labels": f"{', '.join(models) or 'no model'} pre-labels, checked by hand in DataAnnotator"
                      + (f" ({', '.join(people)})" if people else ""),
            "notes": f"every {src['frame_step']}th frame of a {src['fps']:g} fps video; frame = frame number in it",
            "frames": len(group), "boxes": boxes}


def copy_image(record, out_dir):
    """Copy the image into out_dir under its own name; two images of one folder may not share a name."""
    src = Path(record.path)
    dst = out_dir / src.name
    if dst.exists():
        raise ValueError(f"two images named {src.name} land in {out_dir}: add a layout level that tells them apart")
    shutil.copy2(src, dst)
    return dst.name
