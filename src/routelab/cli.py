"""Offline command line for isolated alerts and persistent trips."""

import argparse
import csv
from functools import partial
from pathlib import Path
import sys

from ._dstar import dstar_planner
from .bench import POLICIES, benchmark, limited, write_csv
from .maps import Grid
from .trips import paired_trip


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
        description="Compare replanning on isolated alerts or repeated closures.",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    trip = commands.add_parser("trip", help="Move and close cells on the same trip.")
    trip.add_argument("map", type=Path, help="A rectangular UTF-8 text map.")
    trip.add_argument("--limit", type=int, default=16, help="Maximum closures (default 16)")
    trip.add_argument("--lead", type=int, default=4, help="Preferred warning distance (default 4)")
    trip.add_argument("--move", type=int, default=1, help="Moves before each alert (default 1)")
    trip.add_argument("--mode", choices=("direct", "stress"), default="direct",
                      help="Fixed lead or a simulated preference for survivable closures")
    trip.add_argument("--csv", type=Path, help="New CSV file. Existing files are protected.")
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


def _trip(args):
    trip = paired_trip(Grid.load(args.map), limit=args.limit, mode=args.mode,
                       lead=args.lead, move=args.move)
    fields = ("k", "start", "blocked", "lead", "remaining", "cap_pops",
              "dstar_updates", "cap_path", "dstar_path", "terminal")
    records = []
    for k, step in enumerate(trip.steps):
        e = step.alert
        records.append((k, e.start if e else trip.grid.start,
                        e.blocked_cell if e else None, e.lead if e else None,
                        step.optimum, step.cap.nodes, step.dstar.nodes,
                        " ".join(map(str, step.cap.route)), " ".join(map(str, step.dstar.route)),
                        trip.stop if k == trip.closures else ""))
    if args.csv:
        with args.csv.open("x", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(fields)
            writer.writerows(records)
    print("Matched trip on the cap0p reference route. Row 0 is initial planning.")
    print("   k   start    wall   lead  steps   cap pops  D* updates")
    for k, start, wall, lead, steps, cap, ds, *_ in records:
        print(f"{k:4} {start:7} {str(wall if k else '-'):>7} {str(lead or '-'):>6}"
              f" {str(steps if steps is not None else 'stop'):>6} {cap:10} {ds:11}")
    print(f"Mode {trip.mode}, closures {trip.closures}, stop reason {trip.stop}.")
    print("Both path lengths checked with BFS. Work counts do not measure time.")


def main(argv=None) -> int:
    """Run commands with explicit arguments or sys.argv. Return the process exit code."""
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    try:
        if args.command == "trip":
            _trip(args)
            return 0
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
        hint = "Choose another file." if args.command == "trip" else "Use --force to replace it."
        print(f"routelab: {args.csv} already exists. {hint}", file=sys.stderr)
    except (ValueError, OSError) as exc:
        print(f"routelab: {exc}", file=sys.stderr)
    return 2
