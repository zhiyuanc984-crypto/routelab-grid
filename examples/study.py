"""Frozen exploratory protocol for 270 new grids, with optional local CPU timings."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
from functools import partial
import json
from pathlib import Path
import platform
import statistics
import time

from routelab import Grid, alerts, benchmark, limited, solve, write_csv, __version__

SIZES = ((31, 19), (61, 39), (121, 79))
PCTS = (16, 26, 36)
LEADS = (1, 4, 8)
FRACTIONS = ((1, 3), (1, 2), (2, 3))
PER_GROUP = 30
CAPS = {"cap0": partial(limited, max_extra=0), "cap2": partial(limited, max_extra=2)}
TIMED = {name: partial(solve, policy=name) for name in ("global", "rule", "ml", "hybrid")}
TIMED.update(CAPS)


def distances(walls, width, goal):
    """Reverse BFS, independent of A* and its tie breaks."""
    dist = {goal: 0}
    q = deque([goal])
    while q:
        u = q.popleft()
        x = u % width
        for v in (u+width, u-width, u-1 if x else -1, u+1 if x+1 < width else -1):
            if 0 <= v < len(walls) and v not in dist and not walls[v]:
                dist[v] = 1 + dist[u]
                q.append(v)
    return dist


def generate():
    seen = set()
    for i, (w, h) in enumerate(SIZES):
        for j, pct in enumerate(PCTS):
            start = 2_000_001 + (i*len(PCTS)+j)*100_000
            kept = 0
            for seed in range(start, start+100_000):
                g = Grid.random(w, h, pct/100, seed)
                steps = distances(g.walls, w, g.goal).get(g.start)
                if steps is None:
                    continue
                key = (w, h, bytes(g.walls))
                if key in seen:
                    raise AssertionError("Repeated grid")
                seen.add(key)
                n, d = FRACTIONS[kept % len(FRACTIONS)]
                block = steps*n//d
                label = f"{w}x{h}_p{pct}_seed{seed}"
                yield label, g, block, steps
                kept += 1
                if kept == PER_GROUP:
                    break
            if kept != PER_GROUP:
                raise ValueError("Could not fill a density group")


def totals(rows):
    out = {}
    hybrid = {(r.case, r.lead): r for r in rows if r.policy == "hybrid"}
    for name in ("global", "local", "rule", "ml", "hybrid", *CAPS):
        r = [v for v in rows if v.policy == name]
        out[name] = {
            "events": len(r), "reachable": sum(v.reachable for v in r),
            "model_calls": sum(v.model_calls for v in r), "nodes": sum(v.nodes for v in r),
            "probes": sum(v.probes for v in r), "retries": sum(v.fallback for v in r),
            "steps": sum(v.steps or 0 for v in r), "extra": sum(v.extra or 0 for v in r),
            "optimal": sum(v.extra == 0 for v in r),
            "limit_rechecks": sum(v.over_budget for v in r),
            "shortened": sum(v.over_budget and hybrid[v.case,v.lead].steps > v.steps for v in r),
            "max_extra": max(v.extra or 0 for v in r),
        }
    ml = {(r.case, r.lead): r for r in rows if r.policy == "ml"}
    out["hybrid_vs_ml"] = dict(
        different_first_decision=sum(r.local != ml[r.case, r.lead].local
                                     for r in rows if r.policy == "hybrid"),
        different_route=sum(r.route != ml[r.case, r.lead].route
                            for r in rows if r.policy == "hybrid"))
    return out


def measure(events):
    """One warmup per policy. Cyclic ordering puts each policy in each position once."""
    samples = {k: [] for k in TIMED}
    for fn in TIMED.values():
        for event in events:
            fn(event)
    names = list(TIMED)
    for i in range(len(names)):
        for name in names[i:] + names[:i]:
            fn = TIMED[name]
            start = time.perf_counter_ns()
            for event in events:
                fn(event)
            samples[name].append(round((time.perf_counter_ns()-start)/len(events)/1000, 4))
    return dict(events=len(events), batch_means_us=samples,
                median_us={k: round(statistics.median(v), 3) for k, v in samples.items()})


def run():
    all_rows, all_events = [], []
    for case, grid, block, initial in generate():
        events = alerts(grid, leads=LEADS, block=block)
        if len(events[0].path)-1 != initial:
            raise AssertionError("Initial route length disagrees with BFS")
        remaining = distances(events[0].walls, grid.width, grid.goal)
        rows = benchmark(grid, leads=LEADS, block=block, case=case, custom=CAPS)
        for r in rows:
            target = remaining.get(r.alert_cell)
            if r.reachable != (target is not None):
                raise AssertionError("Wrong reachability")
            if r.reachable and (r.steps-r.extra != target or r.extra < 0):
                raise AssertionError("Wrong shortest distance")
            if r.reachable and r.policy in CAPS and r.extra > int(r.policy[3:]):
                raise AssertionError("Distance cap violated")
        all_events.extend(events)
        all_rows.extend(rows)
    summary = dict(version=__version__, maps=len(all_events)//len(LEADS), leads=LEADS,
                   fractions=FRACTIONS, overall=totals(all_rows),
                   by_size={f"{w}x{h}": totals([r for r in all_rows if r.width == w])
                            for w, h in SIZES})
    return all_rows, all_events, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory, or prior run with --check")
    parser.add_argument("--check", action="store_true", help="Verify deterministic data without timing")
    args = parser.parse_args()
    folder = args.output
    if not args.check:
        folder.mkdir(parents=True, exist_ok=False)
    csv_path = folder/"events.csv"
    stats = folder/"summary.json"
    rows, events, summary = run()
    if args.check:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp)/"events.csv"
            write_csv(rows, check)
            if check.read_bytes() != csv_path.read_bytes():
                raise AssertionError("Event replay differs")
    else:
        write_csv(rows, csv_path)
    summary["events_sha256"] = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    data = (json.dumps(summary, indent=2)+"\n").encode()
    if args.check:
        if data != stats.read_bytes():
            raise AssertionError("Summary differs")
        print("Reproduced", len(rows), "policy outcomes and summary. No timing assertions.")
        return
    stats.write_bytes(data)
    result = dict(python=platform.python_version(), processor=platform.processor(),
                  system=platform.system(), overall=measure(events),
                  by_size={f"{w}x{h}": measure([e for e in events if e.width == w])
                           for w,h in SIZES})
    (folder/"timing.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(summary["overall"], indent=2))
    for label, group in [("all", result["overall"]), *result["by_size"].items()]:
        print(label, group["median_us"])


if __name__ == "__main__":
    main()
