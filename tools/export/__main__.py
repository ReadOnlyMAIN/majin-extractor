"""Export resources from a PS3 game dump.

    python -m tools.export --game DUMP --list
    python -m tools.export --game DUMP --target godot --out PROJECT chr300 map513
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from .game import CATEGORIES, find_kb, scan
from .job import Job
from .targets import discover

WORK_PREFIX = ".majin-work-"


def main(argv=None) -> int:
    targets = discover()
    parser = argparse.ArgumentParser(prog="python -m tools.export", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("resources", nargs="*", help="resource IDs, or a category such as maps")
    parser.add_argument("--game", type=Path, required=True, help="game dump folder")
    parser.add_argument("--list", action="store_true", help="list the resources of the game")
    parser.add_argument("--target", choices=targets, default="open")
    parser.add_argument("--out", type=Path, help="destination folder")
    parser.add_argument("--option", action="append", default=[], metavar="KEY=VALUE",
                        help="target setting, such as animations=false")
    args = parser.parse_args(argv)

    kb = find_kb(args.game.resolve())
    if not kb:
        parser.error(f"no PS3 game files found in {args.game} (expected KB/package/static.pak)")
    catalog = scan(kb)
    if args.list:
        for item in catalog:
            print(f"{item.id:18} {CATEGORIES[item.category]:20} {item.size / 1e6:8.1f} MB  {item.title}")
        return 0

    known = {item.id for item in catalog} | set(CATEGORIES)
    if unknown := [name for name in args.resources if name not in known]:
        parser.error("unknown resources: " + ", ".join(unknown))
    selected = [item for item in catalog
                if item.id in args.resources or item.category in args.resources]
    if not selected or not args.out:
        parser.error("choose --out and at least one resource (see --list)")

    target = targets[args.target]
    out = args.out.resolve()
    if reason := target.check(out):
        parser.error(reason)
    options = {option.key: option.default for option in target.options}
    for setting in args.option:
        key, separator, value = setting.partition("=")
        if not separator or key not in options:
            parser.error(f"--option {setting}: expected one of {', '.join(options) or 'none'}")
        options[key] = value

    out.mkdir(parents=True, exist_ok=True)
    for stale in out.glob(WORK_PREFIX + "*"):  # left behind by a stopped export
        shutil.rmtree(stale, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=out) as work:
        job = Job(kb, out, Path(work), selected, catalog, options)
        target.export(job)
    print(f"\nExport finished with {len(job.problems)} problem(s): {out}")
    for problem in job.problems[:20]:
        print(f"  - {problem}")
    return 2 if job.problems else 0


if __name__ == "__main__":
    sys.exit(main())
