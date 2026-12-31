"""DataAnnotator: label images fast. A collection's flow, one command each, all settings from its config
(configs/<collection>.yaml):

    fetch → filter → annotate → review in the GUI (serve) → export

    python main.py <command> -c configs/<collection>.yaml
"""
import argparse
import inspect
from pathlib import Path

from core import config
from core.annotate import annotate
from core.export import AGAIN, export
from core.fetch import fetch
from core.filter import filter_images
from app.server import PORT, serve

def prepare(cfg):
    """Fetch, filter, then annotate: what a new collection runs before it can be reviewed."""
    problems = fetch(cfg)
    filter_images(cfg)
    annotate(cfg)
    if problems:
        raise ValueError("the other sources are ready, but " + "; ".join(problems))


COMMANDS = {  # the flow, in order
    "fetch": fetch,             # bring the source's images in
    "filter": filter_images,    # drop blurry and near-copy images
    "annotate": annotate,       # the model draws boxes
    "prepare": prepare,         # fetch, filter, annotate (what New collection runs)
    "serve": serve,             # a person reviews and fixes them in the GUI
    "export": export,           # into the company's training data
}


def main():
    """Run the command asked for on the collection, with the options it takes."""
    args = arguments()
    run = COMMANDS[args.command]
    try:
        run(config.load(args.config) if args.config else None,
            **{k: v for k, v in vars(args).items() if k in inspect.signature(run).parameters})
    except ValueError as err:
        raise SystemExit(f"{args.command} stopped: {err}")


def arguments():
    """The command line: the command, the collection's config (optional for serve), and command options."""
    listed = "\n".join(f"  {n:9} {' '.join(f.__doc__.split()).split('. ')[0]}" for n, f in COMMANDS.items())
    p = argparse.ArgumentParser(description=f"{__doc__}\ncommands:\n{listed}\n",
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS, metavar="command")
    p.add_argument("-c", "--config", help="the collection's config; optional for serve")
    p.add_argument("--port", type=int, default=PORT, help="serve only")
    p.add_argument("--again", choices=AGAIN, help="export only, for a collection already exported: replacing it")
    p.add_argument("--skip-existing", action="store_true", help="export only: leave out images already in the "
                                                                "training data instead of stopping")
    p.add_argument("--only-done", action="store_true", help="export only: leave out images still in review instead "
                                                            "of stopping")
    p.add_argument("--part", choices=config.PARTS, help="export only, the first time: pool (trained on) or test "
                                                       "(only for scoring models); kept from then on")
    args = p.parse_args()
    if not args.config and args.command != "serve":
        p.error(f"{args.command} needs -c <config>")
    if args.config and not Path(args.config).is_file():
        p.error(f"no collection {Path(args.config).stem}; there are: {', '.join(config.names(Path(args.config).parent))}")
    return args


if __name__ == "__main__":
    main()
