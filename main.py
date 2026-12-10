"""DataAnnotator CLI: one command per step, all settings from a config file.

    python main.py fetch  -c configs/example.yaml    add the source's new images to the project
    python main.py annotate -c configs/example.yaml  the model's boxes on every image still to review
    python main.py export -c configs/example.yaml    copy images into the layout with their labels
    python main.py serve  -c configs/example.yaml    the review GUI at http://localhost:8000
"""
import argparse
import getpass
import os
from pathlib import Path

import yaml

from core import annotate, export, fetch, plugins, review

HERE = Path(__file__).parent
CONFIG_ENV = "DATAANNOTATOR_CONFIG"  # tells the reloading GUI server which project to serve


def load_config(path):
    """The config file as a dict; the project is named after the file unless the config gives a name."""
    with open(path) as f:
        cfg = yaml.safe_load(f)
    cfg.setdefault("name", Path(path).stem)
    return cfg


def cmd_fetch(cfg):
    """Fetch step from the config; the source's meta settings (core/meta.py) describe every image it brings."""
    source = dict(cfg["source"])
    meta_settings = {k: source.pop(k) for k in ("meta", "path_meta", "name_meta", "lookups") if k in source}
    added, refreshed = fetch.run(plugins.create("projects", cfg["project"]), meta_settings, **source)
    print(f"added {added} images" + (f", meta refreshed on {refreshed}" if refreshed else ""))


def check_prompts(cfg):
    """Stop when the annotator would draw a class the project does not have, as its boxes would never be exported."""
    unknown = set(cfg["annotator"].get("prompts", {})) - set(cfg["classes"])
    if unknown:
        raise SystemExit(f"annotator prompts {sorted(unknown)} are not in classes {cfg['classes']}")


def annotator_settings(cfg):
    """The annotator's settings for its create(): confidence is left out, as review uses it, not the model."""
    return {k: v for k, v in cfg["annotator"].items() if k != "confidence"}


def cmd_annotate(cfg):
    """Annotate step from the config."""
    check_prompts(cfg)
    images, boxes = annotate.run(plugins.create("annotators", annotator_settings(cfg)), plugins.create("projects", cfg["project"]))
    print(f"annotated {images} images, {boxes} boxes added")


def cmd_export(cfg):
    """Export step from the config; stops when an image is not done yet."""
    e = cfg["export"]
    try:
        out = export.run(plugins.create("projects", cfg["project"]).records(),
                         [plugins.create("exporters", {"name": f}) for f in e["formats"]],
                         list(cfg["classes"]), e["statuses"], e.get("layout", ""), e.get("part", "pool"), e["out"])
    except ValueError as err:
        raise SystemExit(f"not exported: {err}")
    print(f"exported to {out}")


def gui_app():
    """The review GUI over the project named by CONFIG_ENV; the reviewer is the config's user, else the login name."""
    from gui.server import create_app
    cfg = load_config(os.environ[CONFIG_ENV])
    about = {"name": cfg["name"], "source": cfg["source"].get("path", ""),
             "media": cfg["source"].get("media", "images"), "path": cfg["project"].get("path", "")}
    return create_app(plugins.create("projects", cfg["project"]), list(cfg["classes"]), cfg.get("user") or getpass.getuser(), about,
                      cfg["annotator"].get("confidence", review.CONFIDENCE))


def cmd_serve(cfg, config_path):
    """Review GUI at localhost; it restarts by itself when the code or the config changes, so no restart by hand."""
    import uvicorn
    os.environ[CONFIG_ENV] = str(Path(config_path).resolve())
    uvicorn.run("main:gui_app", factory=True, host="127.0.0.1", port=cfg.get("port", 8000), reload=True,
                reload_dirs=[str(HERE / d) for d in ("core", "dataio", "gui")] + [str(Path(config_path).resolve().parent)],
                reload_includes=["*.py", "*.yaml"])


COMMANDS = {"fetch": cmd_fetch, "annotate": cmd_annotate, "export": cmd_export, "serve": cmd_serve}


def main():
    """Run the command given on the command line."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("-c", "--config", required=True)
    args = p.parse_args()
    cfg = load_config(args.config)
    COMMANDS[args.command](*((cfg, args.config) if args.command == "serve" else (cfg,)))


if __name__ == "__main__":
    main()
