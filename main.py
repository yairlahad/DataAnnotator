"""DataAnnotator CLI: one command per step, all settings from a config file.

    python main.py fetch  -c configs/example.yaml    add the source's new images to the store
    python main.py annotate -c configs/example.yaml  the model's boxes on every image still to review
    python main.py export -c configs/example.yaml    copy images into the storage layout with their labels
    python main.py serve  -c configs/example.yaml    the review GUI at http://localhost:8000
"""
import argparse
import getpass
from pathlib import Path

import yaml

from core import annotate, export, fetch, plugins


def load_config(path):
    """The config file as a dict."""
    with open(path) as f:
        return yaml.safe_load(f)


def cmd_fetch(cfg):
    """Fetch step from the config."""
    n = fetch.run(plugins.create("sources", cfg["source"]), plugins.create("stores", cfg["store"]), cfg.get("meta", {}))
    print(f"added {n} images")


def cmd_annotate(cfg):
    """Annotate step from the config."""
    images, boxes = annotate.run(plugins.create("annotators", cfg["annotator"]), plugins.create("stores", cfg["store"]),
                                 cfg["classes"])
    print(f"annotated {images} images, {boxes} boxes added")


def cmd_export(cfg):
    """Export step from the config."""
    e = cfg["export"]
    out = export.run(plugins.create("stores", cfg["store"]).records(),
                     [plugins.create("exporters", {"name": f}) for f in e["formats"]],
                     list(cfg["classes"]), e["statuses"], e.get("layout", ""), e["out"])
    print(f"exported to {out}")


def cmd_serve(cfg):
    """Review GUI over the store; the reviewer is the config's user, else the login name."""
    import uvicorn

    from gui.server import create_app
    project = {"name": cfg["project"], "images": cfg["source"].get("root", ""), "work": cfg["store"].get("root", "")}
    app = create_app(plugins.create("stores", cfg["store"]), list(cfg["classes"]), cfg.get("user") or getpass.getuser(), project)
    uvicorn.run(app, host="127.0.0.1", port=cfg.get("port", 8000))


COMMANDS = {"fetch": cmd_fetch, "annotate": cmd_annotate, "export": cmd_export, "serve": cmd_serve}


def main():
    """Run the command given on the command line."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("-c", "--config", required=True)
    args = p.parse_args()
    cfg = load_config(args.config)
    cfg.setdefault("project", Path(args.config).stem)
    COMMANDS[args.command](cfg)


if __name__ == "__main__":
    main()
