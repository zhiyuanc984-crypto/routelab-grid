"""Offline command line for single-closure route experiments."""

import argparse
from functools import partial
from pathlib import Path
import sys

from ._dstar import dstar_planner
from .bench import POLICIES, benchmark, limited, write_csv
from .maps import Grid


def _demo_maps():
    wall = "#####################"
    aisle = "#...................#"
    ends = "#.#################.#"
    direct = "#S.................G#"
    for name, upper in (
        ("wide", (wall, wall, aisle)),
        ("detour", (aisle, ends, ends)),
        ("sealed", (wall, wall, wall)),
    ):
        yield name, Grid.parse("\n".join((wall, *upper, direct, wall)))


def _parser():
    parser = argparse.ArgumentParser(
        prog="routelab",
        description="Compare replanning policies after a single cell closes.",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command, description in (
        ("demo", "Compare a short bypass, a long detour and a sealed aisle."),
        ("run", "Run an ASCII map with S (start), G (goal), . (open) and # (wall)."),
    ):
        cmd = commands.add_parser(
            command, help=description, description=description, allow_abbrev=False
        )
        if command == "run":
            cmd.add_argument("map", type=Path, help="A rectangular UTF-8 text map.")
        cmd.add_argument(
            "--lead", type=int, nargs="+", metavar="N", default=(1,),
            help="Advance warning in steps, e.g. --lead 1 4 8 (default 1).",
        )
        cmd.add_argument(
            "--block", type=int, metavar="INDEX",
            help="Zero-based index on the initial route, excluding start and goal "
                 "(default midpoint). Each lead must be between 1 and INDEX.",
        )
        cmd.add_argument(
            "--policies", choices=POLICIES, nargs="+", default=POLICIES,
            help="Compare these policies in order (default all).",
        )
        cmd.add_argument("--max-extra", type=int, nargs="+", metavar="N", default=(),
                         help="Also run the hybrid with each non-negative detour cap, e.g. 0 2.")
        cmd.add_argument(
            "--prune", action="store_true",
            help="Prune redundant distance-cap rechecks with suffix absorption and lower bounds.",
        )
        cmd.add_argument(
            "--dstar", action="store_true",
            help="Also run incremental D* Lite (pre-initialized on the unblocked map).",
        )
        cmd.add_argument("--csv", type=Path, metavar="PATH", help="Save per-policy results.")
        cmd.add_argument(
            "--force", action="store_true",
            help="Allow replacement of an existing output CSV. Input maps are protected.",
        )
    return parser


def _cases(args):
    if args.force and not args.csv:
        raise ValueError("--force requires --csv")
    if args.prune and not args.max_extra:
        raise ValueError("--prune requires --max-extra")
    if len(set(args.lead)) != len(args.lead):
        raise ValueError("each --lead value must be unique")
    if len(set(args.max_extra)) != len(args.max_extra) or any(d < 0 for d in args.max_extra):
        raise ValueError("detour limits must be unique non-negative integers")
    if len(set(args.policies)) != len(args.policies):
        raise ValueError("each policy must be specified only once")
    if args.command == "demo":
        return _demo_maps()
    grid = Grid.load(args.map)
    if args.csv and args.csv.exists() and args.csv.samefile(args.map):
        raise ValueError("output would overwrite the input map. Choose another --csv path")
    return [(args.map.name, grid)]


def _print_table(rows):
    previous = None
    for row in rows:
        if previous != row.case:
            print(f"\n{row.case}  |  closure at route index {row.block}")
            print("Lead  Policy   First   Retry   Pops  Probes  Calls  Steps  Extra  Status")
            previous = row.case
        first = "local" if row.local else "global"
        retry = "limit" if row.over_budget else "yes" if row.fallback else "no"
        status = "arrive" if row.reachable else "stop"
        steps = row.steps if row.reachable else "-"
        extra = row.extra if row.reachable else "-"
        print(f"{row.lead:>4}  {row.policy:<7}  {first:<6}  {retry:<5}  {row.nodes:>4}"
              f"  {row.probes:>6}  {row.model_calls:>5}  {steps:>5}  {extra:>5}  {status}")
    print("\nPops include A* retries. Probes count map checks. Calls count model runs.")
    print("Steps start at the alert. Extra is relative to a shortest remaining route.")
    if any(row.policy.startswith("cap") for row in rows):
        print("capN limits excess steps to N. Retry 'limit' means a valid detour was rechecked.")


def main(argv=None) -> int:
    """Run commands with explicit arguments or sys.argv. Return the process exit code."""
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    try:
        rows = []
        tag = "p" if args.prune else ""
        for case, grid in _cases(args):
            custom = {f"cap{d}{tag}": partial(limited, max_extra=d, prune=args.prune)
                      for d in args.max_extra}
            if args.dstar:
                custom["dstar"] = dstar_planner(grid)
            rows.extend(benchmark(grid, leads=tuple(args.lead), block=args.block,
                                  policies=tuple(args.policies), case=case, custom=custom))
        if args.csv:
            write_csv(rows, args.csv, force=args.force)
        _print_table(rows)
        if args.csv:
            print(f"Saved {len(rows)} rows to {args.csv}")
        return 0
    except FileExistsError:
        print(f"routelab: {args.csv} already exists. Use --force to replace it.", file=sys.stderr)
    except (ValueError, OSError) as exc:
        print(f"routelab: {exc}", file=sys.stderr)
    return 2
