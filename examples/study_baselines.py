"""Compare cap0p with MPAA* and two D* Lite implementations on repeated closures.

Uses the maps of Stage 11 experiments A and B (same seeds, sizes and closure rules).
Every planner receives the same positions and closures. Two schedules are run on each
map. In one the robot follows cap0p's route, as in study_environments.py. In the other
it follows MPAA*'s route. A closure always lands on the followed route, so running both
shows whether a planner gains from closures that miss its own route.

    python examples/study_baselines.py RESULTS            full run
    python examples/study_baselines.py RESULTS --fast     small installation check
    python examples/study_baselines.py RESULTS --check    verify saved files, replay a sample
    python examples/study_baselines.py RESULTS --check --all

Each reachable answer is compared with breadth-first search. Timings vary between runs.
"""
from __future__ import annotations

import argparse
from collections import namedtuple
import csv
from dataclasses import asdict
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import runpy
from statistics import fmean, median
from time import perf_counter_ns

from routelab import (DStarTrip, FastDStarTrip, MPAATrip, Plan, __version__, limited,
                      paired_comparison)
from routelab import _search
from routelab.trips import _bfs, _closure, _initial

SMALL = (("random", "warehouse", "rooms", "corridors"), ((31, 19), (61, 39), (121, 79)))
LARGE = (("warehouse", "rooms", "corridors"), ((201, 129), (256, 256)))
OWNERS = ("cap0p", "mpaa")
LEAD, SEED_BASE = 4, 8_000_001
FIELDS = ("group", "terrain", "size", "mode", "followed", "seed", "closures", "stop",
          "planner", "init_us", "replan_us", "total_us", "pops_init", "pops_replan")
Step = namedtuple("Step", "alert optimum")
Task = namedtuple("Task", "group terrain size mode followed seed grid steps stop")


def suffix_search(event):
    """Ablation. Search from the robot and stop on the open part of the old route."""
    route, pops = _search.recheck_suffix(event.walls, event.width, event.start, event.path,
                                         event.block, len(event.walls) + 1, 0)
    return Plan(tuple(route or ()), pops)


def cap0p_lean(event):
    """Ablation. cap0p without the learned selector and without plain full A*."""
    grid, width, start, path, b = event.walls, event.width, event.start, event.path, event.block
    join = path[b + 1]
    box = _search.window(width, len(grid) // width, start, join)
    patch, pops = _search.search(grid, width, start, join, box)
    route, bound = (), len(grid) + 1
    if patch:
        route = tuple(_search.erase_loops(patch + list(path[b + 2:])))
        bound = len(route) - 1
        if bound <= len(path) - 1 - (b - event.lead):
            return Plan(route, pops, True)
    better, more = _search.recheck_suffix(grid, width, start, path, b, bound, 0)
    return Plan(tuple(better) if better else route, pops + more, True)


def cap0p(event):
    return limited(event, max_extra=0, prune=True)


STATELESS = {"cap0p": cap0p, "cap0p_lean": cap0p_lean, "suffix_search": suffix_search}
STATEFUL = {"mpaa": MPAATrip, "dstar": DStarTrip, "dstar_fast": FastDStarTrip}
PLANNERS = (*STATELESS, *STATEFUL)


def schedule(grid, followed, mode, limit=16):
    """Move one cell, close one cell ahead, repeat. Same rules as routelab.paired_trip."""
    memory = MPAATrip(grid) if followed == "mpaa" else None
    route = (memory.initial_plan() if memory else _initial(grid)).route
    walls, stop = grid.walls, "limit"
    steps = [Step(None, _bfs(walls, grid.width, grid.start, grid.goal))]
    for _ in range(limit):
        choice = _closure(walls, grid.width, route, 1, LEAD, mode)
        if choice is None:
            return steps, "too_short"
        event, optimum = choice
        walls = event.walls
        steps.append(Step(event, optimum))
        route = (memory.advance(event.start, event.blocked_cell) if memory else cap0p(event)).route
        if optimum is None:
            return steps, "disconnected"
    return steps, stop


def run_planner(name, task):
    """Return microseconds and plans for the first plan and every response."""
    if name in STATELESS:
        answer = STATELESS[name]
        begin = perf_counter_ns()
        plan = _initial(task.grid)
        elapsed = perf_counter_ns() - begin
    else:
        begin = perf_counter_ns()
        planner = STATEFUL[name](task.grid)
        plan = planner.initial_plan()
        elapsed = perf_counter_ns() - begin
    times, plans = [elapsed / 1000], [plan]
    for step in task.steps[1:]:
        event = step.alert
        if name in STATELESS:
            begin = perf_counter_ns()
            plan = answer(event)
            elapsed = perf_counter_ns() - begin
        else:
            start, blocked = event.start, event.blocked_cell
            begin = perf_counter_ns()
            plan = planner.advance(start, blocked)
            elapsed = perf_counter_ns() - begin
        times.append(elapsed / 1000)
        plans.append(plan)
    return times, plans


def verify(task, plans, name):
    """Check legality and length of every answer against BFS."""
    width = task.grid.width
    for step, plan in zip(task.steps, plans, strict=True):
        walls = step.alert.walls if step.alert else task.grid.walls
        start = step.alert.start if step.alert else task.grid.start
        route = plan.route
        where = f"{name} on {task.terrain} {task.size} seed {task.seed} {task.mode}"
        if step.optimum is None:
            if route:
                raise AssertionError(f"Route returned for a disconnected goal: {where}")
            continue
        if len(route) - 1 != step.optimum or route[0] != start or route[-1] != task.grid.goal:
            raise AssertionError(f"Not a shortest route: {where}")
        for a, b in zip(route, route[1:]):
            if walls[b] or abs(a % width - b % width) + abs(a // width - b // width) != 1:
                raise AssertionError(f"Illegal move: {where}")


def cells(per_small, per_large):
    for t, terrain in enumerate(SMALL[0]):
        for s, (w, h) in enumerate(SMALL[1]):
            yield "A", terrain, w, h, per_small, SEED_BASE + (t * 10 + s) * 10_000, ("stress", "direct")
    for t, terrain in enumerate(LARGE[0]):
        for s, (w, h) in enumerate(LARGE[1]):
            yield "B", terrain, w, h, per_large, SEED_BASE + 200_000 + (t * 10 + s) * 10_000, ("stress",)


def tasks(per_small, per_large, limit, keep=None):
    make = runpy.run_path(str(Path(__file__).with_name("study_environments.py")))["_generate_connected_grids"]
    for group, terrain, w, h, count, seed0, modes in cells(per_small, per_large):
        if count:
            for i, (seed, _, grid) in enumerate(make(terrain, w, h, count, seed0)):
                if keep is None or i < keep:
                    for mode in modes:
                        for followed in OWNERS:
                            steps, stop = schedule(grid, followed, mode, limit)
                            yield Task(group, terrain, f"{w}x{h}", mode, followed, seed, grid, steps, stop)


def summarize(rows, config):
    groups = {}
    for r in rows:
        key = (r["terrain"], r["size"], r["mode"], r["followed"])
        groups.setdefault(key, {}).setdefault(r["planner"], []).append(r)
    out = []
    for (terrain, size, mode, followed), planners in groups.items():
        total = {p: [float(r["total_us"]) for r in rs] for p, rs in planners.items()}
        pops = {p: fmean(int(r["pops_init"]) + int(r["pops_replan"]) for r in rs) for p, rs in planners.items()}
        out.append(dict(
            terrain=terrain, size=size, mode=mode, followed=followed, maps=len(total["mpaa"]),
            connected_to_limit=sum(r["stop"] == "limit" for r in planners["mpaa"]),
            mean_total_ms={p: round(fmean(v) / 1000, 4) for p, v in total.items()},
            mean_pops={p: round(v, 1) for p, v in pops.items()},
            mpaa_faster_maps={p: sum(m < v for m, v in zip(total["mpaa"], total[p])) for p in PLANNERS if p != "mpaa"},
            vs_mpaa={p: {k: v for k, v in asdict(paired_comparison(total["mpaa"], total[p])).items()
                         if k in ("p_value", "rank_biserial", "ci95_diff_low", "ci95_diff_high")}
                     for p in ("cap0p", "dstar", "dstar_fast")}))

    def ratios(slow, fast):
        q = [g["mean_total_ms"][slow] / g["mean_total_ms"][fast] for g in out]
        return dict(groups=len(q), above_one=sum(x > 1 for x in q), min=round(min(q), 3),
                    median=round(median(q), 3), max=round(max(q), 3))

    per_trip = {}
    for r in rows:
        key = (r["terrain"], r["size"], r["mode"], r["followed"], r["seed"])
        per_trip.setdefault(key, {})[r["planner"]] = float(r["total_us"])
    choice = {}
    for options in (("mpaa", "dstar_fast"), ("mpaa", "dstar_fast", "suffix_search")):
        for owner in OWNERS:
            trips = [v for k, v in per_trip.items() if k[3] == owner]
            fixed = sum(v["mpaa"] for v in trips)
            best = sum(min(v[p] for p in options) for v in trips)
            choice.setdefault(" or ".join(options), {})[owner] = round(100 * (1 - best / fixed), 2)
    return dict(
        config=config, trips=len(per_trip), rows=len(rows), groups=out,
        ratio_of_group_means={f"{s}/{f}": ratios(s, f) for s, f in (
            ("cap0p", "mpaa"), ("dstar", "mpaa"), ("dstar_fast", "mpaa"),
            ("suffix_search", "mpaa"), ("cap0p", "cap0p_lean"), ("cap0p", "suffix_search"),
            ("dstar", "dstar_fast"))},
        perfect_choice_saving_vs_always_mpaa_pct=choice)


def encode(data):
    return (json.dumps(data, indent=2, allow_nan=False) + "\n").encode()


def read_rows(folder):
    return list(csv.DictReader(io.StringIO((folder / "baselines.csv").read_bytes().decode())))


def run_study(folder, *, fast=False, per_small=20, per_large=12, limit=16, rounds=4):
    if fast:
        per_small, per_large, limit, rounds = 1, 0, 6, 2
    if type(rounds) is not int or rounds < 2 or rounds % 2:
        raise ValueError("Timing requires an even number of rounds of at least two")
    folder.mkdir(parents=True, exist_ok=True)
    if any((folder / n).exists() for n in ("baselines.csv", "baselines_summary.json")):
        raise FileExistsError("Baseline results already exist. Choose a new folder or use --check.")
    work = list(tasks(per_small, per_large, limit))
    print(f"{len(work)} trips built", flush=True)
    for name in PLANNERS:
        run_planner(name, work[-1])
    times, pops = {}, {}
    for turn in range(rounds):
        for i in range(len(work)) if turn % 2 == 0 else range(len(work) - 1, -1, -1):
            shift = (i + 2 * turn) % len(PLANNERS)
            for name in PLANNERS[shift:] + PLANNERS[:shift]:
                clock, plans = run_planner(name, work[i])
                times.setdefault((i, name), []).append(clock)
                nodes = [p.nodes for p in plans]
                if turn == 0:
                    verify(work[i], plans, name)
                    pops[i, name] = nodes
                elif nodes != pops[i, name]:
                    raise AssertionError("Search counts changed between rounds")
        print(f"round {turn + 1} of {rounds}", flush=True)
    rows = []
    for i, t in enumerate(work):
        for name in PLANNERS:
            mid = [median(c[k] for c in times[i, name]) for k in range(len(t.steps))]
            n = pops[i, name]
            rows.append(dict(zip(FIELDS, (
                t.group, t.terrain, t.size, t.mode, t.followed, t.seed, len(t.steps) - 1, t.stop, name,
                round(mid[0], 3), round(sum(mid[1:]), 3), round(sum(mid), 3), n[0], sum(n[1:])))))
    with (folder / "baselines.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    config = dict(per_small=per_small, per_large=per_large, limit=limit, rounds=rounds, lead=LEAD,
                  seed_base=SEED_BASE, version=__version__, python=platform.python_version(),
                  system=platform.system())
    summary = summarize(read_rows(folder), config)
    summary["csv_sha256"] = hashlib.sha256((folder / "baselines.csv").read_bytes()).hexdigest()
    (folder / "baselines_summary.json").write_bytes(encode(summary))
    return summary


def same(a, b):
    """Compare two summaries. Math libraries may differ in the last digits of a p-value."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(map(same, a, b))
    return math.isclose(a, b, rel_tol=1e-9) if isinstance(a, float) else a == b


def check_study(folder, everything=False):
    """Verify the hash and arithmetic, then replay schedules and search counts."""
    saved = json.loads((folder / "baselines_summary.json").read_bytes())
    raw = (folder / "baselines.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != saved["csv_sha256"]:
        raise ValueError("Checksum mismatch for baselines.csv")
    rows = read_rows(folder)
    again = summarize(rows, saved["config"])
    again["csv_sha256"] = saved["csv_sha256"]
    if not same(json.loads(encode(again)), saved):
        raise ValueError("baselines_summary.json does not match baselines.csv")
    index = {tuple(r[k] for k in ("terrain", "size", "mode", "followed", "seed", "planner")): r for r in rows}
    c, count = saved["config"], 0
    for t in tasks(c["per_small"], c["per_large"], c["limit"], None if everything else 1):
        for name in PLANNERS:
            row = index[t.terrain, t.size, t.mode, t.followed, str(t.seed), name]
            _, plans = run_planner(name, t)
            verify(t, plans, name)
            nodes = [p.nodes for p in plans]
            if (row["closures"], row["stop"], row["pops_init"], row["pops_replan"]) != (
                    str(len(t.steps) - 1), t.stop, str(nodes[0]), str(sum(nodes[1:]))):
                raise ValueError(f"Replay differs for {name} on {t.terrain} {t.size} seed {t.seed}")
        count += 1
    print(f"Checked hash and summary. Replayed {count} of {saved['trips']} trips. Timings were not rerun.")
    return saved


def show(summary):
    print(f"{'mean total ms per trip':42s}" + "".join(f"{p:>14s}" for p in PLANNERS))
    for g in summary["groups"]:
        label = f"{g['followed']:6s}{g['mode']:7s}{g['terrain']:10s}{g['size']:8s} n={g['maps']}"
        print(f"{label:42s}" + "".join(f"{g['mean_total_ms'][p]:14.3f}" for p in PLANNERS))
    for name, r in summary["ratio_of_group_means"].items():
        print(f"{name:22s} above 1 in {r['above_one']}/{r['groups']} groups, "
              f"min {r['min']:.2f}, median {r['median']:.2f}, max {r['max']:.2f}")
    print("Time saved over always using MPAA* by a perfect choice per trip (%), by followed route:")
    for options, saving in summary["perfect_choice_saving_vs_always_mpaa_pct"].items():
        print(f"  {options}: {saving}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fast", action="store_true", help="one small map per group")
    parser.add_argument("--check", action="store_true", help="verify saved results")
    parser.add_argument("--all", action="store_true", help="with --check, replay every trip")
    parser.add_argument("--rounds", type=int, default=4)
    args = parser.parse_args()
    if args.check:
        check_study(args.folder, args.all)
    else:
        show(run_study(args.folder, fast=args.fast, rounds=args.rounds))


if __name__ == "__main__":
    main()
