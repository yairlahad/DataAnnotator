"""DataAnnotator: label images fast. A collection's flow, one step per command, all settings from its config:

    load      configs/<collection>.yaml
    fetch     bring the source's new images into the collection
    annotate  the model draws its boxes on every image still to review
    (review)  a person checks the boxes in the GUI (serve)
    export    the finished collection into the company's training data

    python main.py fetch    -c configs/<collection>.yaml
    python main.py annotate -c configs/<collection>.yaml
    python main.py prepare  -c configs/<collection>.yaml    fetch, then annotate (what New collection runs)
    python main.py export   -c configs/<collection>.yaml [--again new|replace]
    python main.py serve   [-c configs/<collection>.yaml]   the GUI at http://localhost:8000
"""
import argparse

from core import config, export, steps
from gui import server

COMMANDS = ("fetch", "annotate", "prepare", "export", "serve")


def main():
    """Run the step asked for on the collection."""
    args = arguments()
    cfg = config.load(args.config) if args.config else None
    try:
        if args.command == "serve":
            server.serve(cfg, args.port)
        if args.command in ("fetch", "prepare"):
            steps.fetch(cfg)
        if args.command in ("annotate", "prepare"):
            steps.annotate(cfg)
        if args.command == "export":
            steps.export(cfg, args.again)
    except ValueError as err:
        raise SystemExit(f"{args.command} stopped: {err}")


def arguments():
    """The command line: the step, the collection's config (optional for serve), and step options."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=COMMANDS)
    p.add_argument("-c", "--config", help="the collection's config; optional for serve")
    p.add_argument("--port", type=int, default=server.PORT, help="serve only")
    p.add_argument("--again", choices=export.AGAIN, help="export only, for a collection already exported: as a new "
                                                         "folder beside it, or replacing it")
    args = p.parse_args()
    if not args.config and args.command != "serve":
        p.error(f"{args.command} needs -c <config>")
    return args


if __name__ == "__main__":
    main()
