"""Two-ledger comparison of incremental D* Lite vs Hybrid and Pruned Cap-0 on 270 validation grids."""
from __future__ import annotations

import argparse
from collections import deque
from functools import partial
import hashlib
import json
from pathlib import Path
import platform
import statistics
import time

from routelab import Grid, alerts, benchmark, dstar_planner, limited, solve, write_csv, __version__
from routelab import _search

SIZES = ((31, 19), (61, 39), (121, 79))
PCTS = (16, 26, 36)
LEADS = (1, 4, 8)
FRACTIONS = ((1, 3), (1, 2), (2, 3))
PER_GROUP = 30


def distances(walls, width, goal):
    dist = {goal: 0}
    q = deque([goal])
    while q:
        u = q.popleft()
        x = u % width
        for v in (u + width, u - width, u - 1 if x else -1, u + 1 if x + 1 < width else -1):
            if 0 <= v < len(walls) and v not in dist and not walls[v]:
                dist[v] = 1 + dist[u]
                q.append(v)
    return dist


def generate(seed_base: int):
    seen = set()
    for i, (w, h) in enumerate(SIZES):
        for j, pct in enumerate(PCTS):
            start = seed_base + (i * len(PCTS) + j) * 100_000
            kept = 0
            for seed in range(start, start + 100_000):
                g = Grid.random(w, h, pct / 100, seed)
                steps = distances(g.walls, w, g.goal).get(g.start)
                if steps is None:
                    continue
                key = (w, h, bytes(g.walls))
                if key in seen:
                    raise AssertionError("Repeated grid")
                seen.add(key)
                n, d = FRACTIONS[kept % len(FRACTIONS)]
                block = steps * n // d
                label = f"{w}x{h}_p{pct}_seed{seed}"
                yield label, g, block, steps
                kept += 1
                if kept == PER_GROUP:
                    break
            if kept != PER_GROUP:
                raise ValueError("Could not fill a density group")


def totals(rows):
    out = {}
    for name in ("global", "hybrid", "cap0p", "dstar"):
        r = [v for v in rows if v.policy == name]
        out[name] = {
            "events": len(r),
            "reachable": sum(v.reachable for v in r),
            "model_calls": sum(v.model_calls for v in r),
            "replan_nodes": sum(v.nodes for v in r),
            "probes": sum(v.probes for v in r),
            "retries": sum(v.fallback for v in r),
            "steps": sum(v.steps or 0 for v in r),
            "extra": sum(v.extra or 0 for v in r),
            "optimal": sum(v.extra == 0 for v in r),
            "max_extra": max(v.extra or 0 for v in r),
        }
    return out


def measure_two_ledger(map_records):
    """Measure both pre-trip setup ledger (per map) and mid-trip replanning ledger (per event)."""
    # 1. Pre-trip setup ledger: Forward A* initial route (used by route-based methods) vs D* Lite initial tree
    astar_init_nodes = 0
    dstar_init_nodes = 0
    astar_init_us_samples = []
    dstar_init_us_samples = []

    for _, g, _, _ in map_records:
        _, n_a = _search.search(g.walls, g.width, g.start, g.goal)
        astar_init_nodes += n_a
        ds = dstar_planner(g)
        dstar_init_nodes += ds.init_nodes

    for _ in range(5):
        t0 = time.perf_counter_ns()
        for _, g, _, _ in map_records:
            _search.search(g.walls, g.width, g.start, g.goal)
        astar_init_us_samples.append(round((time.perf_counter_ns() - t0) / len(map_records) / 1000, 3))

        t0 = time.perf_counter_ns()
        for _, g, _, _ in map_records:
            dstar_planner(g)
        dstar_init_us_samples.append(round((time.perf_counter_ns() - t0) / len(map_records) / 1000, 3))

    # 2. Mid-trip response ledger: cyclic batch timing across paired (event, pre-initialized dstar)
    paired = []
    for _, g, block, _ in map_records:
        ds = dstar_planner(g)
        for ev in alerts(g, leads=LEADS, block=block):
            paired.append((ev, ds))

    runners = {
        "global": lambda pair: solve(pair[0], "global"),
        "hybrid": lambda pair: solve(pair[0], "hybrid"),
        "cap0p": lambda pair: limited(pair[0], max_extra=0, prune=True),
        "dstar": lambda pair: pair[1](pair[0]),
    }
    for fn in runners.values():
        for pair in paired:
            fn(pair)

    names = list(runners)
    samples = {k: [] for k in names}
    for i in range(len(names)):
        for name in names[i:] + names[:i]:
            fn = runners[name]
            t0 = time.perf_counter_ns()
            for pair in paired:
                fn(pair)
            samples[name].append(round((time.perf_counter_ns() - t0) / len(paired) / 1000, 4))

    return {
        "maps": len(map_records),
        "events": len(paired),
        "setup_ledger_per_map": {
            "forward_astar_total_init_nodes": astar_init_nodes,
            "forward_astar_median_init_us": round(statistics.median(astar_init_us_samples), 3),
            "dstar_lite_total_init_nodes": dstar_init_nodes,
            "dstar_lite_median_init_us": round(statistics.median(dstar_init_us_samples), 3),
        },
        "replan_ledger_per_event": {
            "median_us": {k: round(statistics.median(v), 3) for k, v in samples.items()},
            "batch_means_us": samples,
        },
    }


def run_study(seed_base: int = 5_000_001):
    records = list(generate(seed_base))
    all_rows = []
    for case, grid, block, initial in records:
        events = alerts(grid, leads=LEADS, block=block)
        if len(events[0].path) - 1 != initial:
            raise AssertionError("Initial route length disagrees with BFS")
        remaining = distances(events[0].walls, grid.width, grid.goal)
        ds = dstar_planner(grid)
        rows = benchmark(
            grid,
            leads=LEADS,
            block=block,
            policies=("global", "hybrid"),
            case=case,
            custom={
                "cap0p": partial(limited, max_extra=0, prune=True),
                "dstar": ds,
            },
        )
        for r in rows:
            target = remaining.get(r.alert_cell)
            if r.reachable != (target is not None):
                raise AssertionError("Wrong reachability")
            if r.reachable and r.policy in ("global", "cap0p", "dstar") and r.extra != 0:
                raise AssertionError(f"{r.policy} failed zero-detour optimality")
        all_rows.extend(rows)

    summary = {
        "version": __version__,
        "seed_base": seed_base,
        "maps": len(records),
        "events": len(records) * len(LEADS),
        "leads": LEADS,
        "overall": totals(all_rows),
        "by_size": {
            f"{w}x{h}": totals([r for r in all_rows if r.width == w])
            for w, h in SIZES
        },
        "by_lead": {
            f"lead_{d}": totals([r for r in all_rows if r.lead == d])
            for d in LEADS
        },
        "timing_and_ledgers": {
            "overall": measure_two_ledger(records),
            "by_size": {
                f"{w}x{h}": measure_two_ledger([rec for rec in records if rec[1].width == w])
                for w, h in SIZES
            },
        },
        "environment": {
            "python": platform.python_version(),
            "processor": platform.processor(),
            "system": platform.system(),
        },
    }
    return all_rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for D* Lite study outputs")
    parser.add_argument("--seed-base", type=int, default=5_000_001)
    args = parser.parse_args()
    folder = args.output
    folder.mkdir(parents=True, exist_ok=False)

    rows, summary = run_study(args.seed_base)
    csv_path = folder / "dstar_events.csv"
    write_csv(rows, csv_path)
    summary["events_sha256"] = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    (folder / "dstar_comparison.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print("=== Overall Mid-Trip Replanning Summary ===")
    t_med = summary["timing_and_ledgers"]["overall"]["replan_ledger_per_event"]["median_us"]
    for pol in ("global", "hybrid", "cap0p", "dstar"):
        s = summary["overall"][pol]
        print(f"  {pol:7s} | extra={s['extra']:3d} | replan_nodes={s['replan_nodes']:6d} | replan_median_us={t_med[pol]:7.2f}")
    print("=== Pre-Trip Setup Ledger (270 maps) ===")
    print(json.dumps(summary["timing_and_ledgers"]["overall"]["setup_ledger_per_map"], indent=2))
    print("=== By Map Size (Replan Nodes & Median us) ===")
    for sz in ("31x19", "61x39", "121x79"):
        tm = summary["timing_and_ledgers"]["by_size"][sz]["replan_ledger_per_event"]["median_us"]
        nds = {p: summary["by_size"][sz][p]["replan_nodes"] for p in ("global", "hybrid", "cap0p", "dstar")}
        print(f"  {sz}: nodes={nds} | median_us={tm}")


if __name__ == "__main__":
    main()
