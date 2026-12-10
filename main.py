"""DataAnnotator CLI: one command per step, all settings from a config file.

    python main.py fetch  -c configs/example.yaml    add the source's new images to the collection
    python main.py annotate -c configs/example.yaml  the model's boxes on every image still to review
    python main.py export -c configs/example.yaml    copy images into the layout with their labels
    python main.py serve                             the GUI at http://localhost:8000: every collection in configs/
    python main.py serve  -c configs/example.yaml    the same, starting on that collection's review page
"""
import argparse
import getpass
import os
from pathlib import Path

from core import annotate, config, export, fetch, plugins

HERE = Path(__file__).parent
CONFIGS = HERE / "configs"  # every collection's config; the GUI lists them and writes new ones here
CONFIGS_ENV = "DATAANNOTATOR_CONFIGS"  # tells the reloading GUI server where the configs are
PORT = 8000


def images_of_others(cfg):
    """The image files the other collections (configs next to cfg's) point to, so fetch never deletes them."""
    folder = Path(cfg.get("_file", CONFIGS / "x.yaml")).parent
    others = [config.load(folder / f"{n}.yaml") for n in config.names(folder) if n != cfg["name"]]
    return {r.path for o in others for r in plugins.create("collections", o["collection"]).records()}


def cmd_fetch(cfg):
    """Fetch step from the config; the source's meta settings (core/meta.py) describe every image it brings."""
    source = dict(cfg["source"])
    meta_settings = {k: source.pop(k) for k in ("meta", "path_meta", "name_meta", "lookups") if k in source}
    n = fetch.run(plugins.create("collections", cfg["collection"]), meta_settings, getpass.getuser(),
                  in_use=images_of_others(cfg), **source)
    print(", ".join(f"{k} {v}" for k, v in n.items() if v or k == "added") + " images")


def check_prompts(cfg):
    """Stop when the annotator would draw a class the collection does not have, as its boxes would never be exported."""
    unknown = set(cfg["annotator"].get("prompts", {})) - set(cfg["classes"])
    if unknown:
        raise SystemExit(f"annotator prompts {sorted(unknown)} are not in classes {cfg['classes']}")


def annotator_settings(cfg):
    """The annotator's settings for its create(): confidence is left out, as review uses it, not the model."""
    return {k: v for k, v in cfg["annotator"].items() if k != "confidence"}


def cmd_annotate(cfg):
    """Annotate step from the config."""
    check_prompts(cfg)
    images, boxes = annotate.run(plugins.create("annotators", annotator_settings(cfg)), plugins.create("collections", cfg["collection"]))
    print(f"annotated {images} images, {boxes} boxes added")


def cmd_export(cfg):
    """Export step from the config; stops when an image is not done yet."""
    e = cfg["export"]
    try:
        out = export.run(plugins.create("collections", cfg["collection"]).records(),
                         [plugins.create("exporters", {"name": f}) for f in e["formats"]],
                         list(cfg["classes"]), e.get("layout", ""), e.get("part", "pool"), e["out"])
    except ValueError as err:
        raise SystemExit(f"not exported: {err}")
    print(f"exported to {out}")


def gui_app():
    """The GUI over every collection in the configs folder (CONFIGS_ENV); changes are saved as the login name."""
    from gui.server import create_app
    return create_app(os.environ.get(CONFIGS_ENV, str(CONFIGS)), getpass.getuser())


def cmd_serve(cfg, port=PORT):
    """The GUI at localhost, on cfg's collection when one is given; it restarts by itself when the code changes (not
    the configs: they are read on every call), so no restart by hand."""
    import uvicorn
    print(f"open http://localhost:{port}/" + (f"?collection={cfg['name']}" if cfg else ""), flush=True)
    uvicorn.run("main:gui_app", factory=True, host="127.0.0.1", port=port, reload=True,
                reload_dirs=[str(HERE / d) for d in ("core", "dataio", "gui")], reload_includes=["*.py"])


COMMANDS = {"fetch": cmd_fetch, "annotate": cmd_annotate, "export": cmd_export, "serve": cmd_serve}


def main():
    """Run the command given on the command line."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("-c", "--config", help="the collection's config; optional for serve")
    p.add_argument("--port", type=int, default=PORT, help="serve only")
    args = p.parse_args()
    if not args.config and args.command != "serve":
        p.error(f"{args.command} needs -c <config>")
    cfg = config.load(args.config) if args.config else None
    COMMANDS[args.command](*((cfg, args.port) if args.command == "serve" else (cfg,)))


if __name__ == "__main__":
    main()
