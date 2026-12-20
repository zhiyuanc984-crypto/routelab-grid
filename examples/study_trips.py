"""Paired repeated closures, including a separately labelled survivable stress test."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from routelab import DStarTrip, Grid, Trip, __version__, limited, paired_trip
from routelab.trips import _bfs, _initial

SIZES = ((31, 19), (61, 39), (121, 79))
DENSITIES = (16, 26, 36)
GROUPS = ("all", *(f"{w}x{h}" for w, h in SIZES))
MODES = ("direct", "stress")
LEAD = 4


@dataclass(frozen=True)
class Run:
    case: str
    size: str
    pct: int
    seed: int
    trip: Trip


def generate(per_group, limit, seed_base):
    seen = set()
    for i, (w, h) in enumerate(SIZES):
        size = f"{w}x{h}"
        for j, pct in enumerate(DENSITIES):
            first = seed_base + (3*i+j)*100_000
            kept = 0
            for seed in range(first, first+100_000):
                grid = Grid.random(w, h, pct/100, seed)
                if _bfs(grid.walls, w, grid.start, grid.goal) is None:
                    continue
                key = w, h, bytes(grid.walls)
                if key in seen:
                    raise AssertionError("Repeated grid")
                seen.add(key)
                for mode in MODES:
                    trip = paired_trip(grid, limit=limit, mode=mode, lead=LEAD)
                    yield Run(f"{size}_p{pct}_s{seed}", size, pct, seed, trip)
                kept += 1
                if kept == per_group:
                    break
            if kept != per_group:
                raise ValueError("Insufficient eligible maps")


def events(runs):
    yield ("mode,case,size,pct,seed,k,start,blocked,lead,reachable,bfs_steps,"
           "cap_steps,dstar_steps,cap_nodes,dstar_nodes,refreshes,cap_probes,"
           "cap_model_calls,cap_rechecks,dstar_prior_hit,terminal").split(",")
    for r in runs:
        t = r.trip
        for k, step in enumerate(t.steps):
            e = step.alert
            yield (t.mode, r.case, r.size, r.pct, r.seed, k,
                   e.start if e else t.grid.start, e.blocked_cell if e else None,
                   e.lead if e else None, int(step.optimum is not None), step.optimum,
                   len(step.cap.route)-1 if step.cap.route else None,
                   len(step.dstar.route)-1 if step.dstar.route else None,
                   step.cap.nodes, step.dstar.nodes, step.refreshes,
                   step.cap.probes, step.cap.model_calls, int(step.cap.over_budget),
                   None if e is None else int(step.dstar_hit),
                   t.stop if k == t.closures else "")


def fixed(t):
    return t.stop == "limit"


def counts(runs):
    direct, stress = ([r.trip for r in runs if r.trip.mode == m] for m in MODES)
    full = [t for t in stress if fixed(t)]
    group = dict(maps=len(stress), fixed=len(full), stopped=len(stress)-len(full),
                 direct_stopped=sum(t.stop == "disconnected" for t in direct),
                 direct_complete=sum(map(fixed, direct)),
                 fixed_events=sum(t.closures for t in full),
                 extra=sum(len(s.cap.route)+len(s.dstar.route)-2-2*s.optimum
                           for t in full for s in t.steps[1:]))
    for name, trips in [("direct", direct), ("stress", stress)]:
        steps = [s for t in trips for s in t.steps[1:]]
        group[name] = dict(events=len(steps), disconnected=sum(t.stop == "disconnected" for t in trips),
                           too_short=sum(t.stop == "too_short" for t in trips),
                           reachable=sum(s.optimum is not None for s in steps),
                           changed_leads=sum(s.alert.lead != LEAD for s in steps),
                           dstar_prior_hits=sum(s.dstar_hit for s in steps),
                           cap_extra=sum(len(s.cap.route)-1-s.optimum for s in steps if s.cap.route),
                           dstar_extra=sum(len(s.dstar.route)-1-s.optimum for s in steps if s.dstar.route))
    return group


def measure(t, name):
    """Run a fresh journey. Only initial planning and each online call are timed."""
    if name == "cap":
        t0 = perf_counter_ns()
        answer = _initial(t.grid)
    else:
        t0 = perf_counter_ns()
        ds = DStarTrip(t.grid)
        answer = ds.initial_plan()
    elapsed = perf_counter_ns()-t0
    if answer != getattr(t.steps[0], name):
        raise AssertionError("Timed initial plan changed")
    samples = [elapsed]
    for step in t.steps[1:]:
        event = step.alert
        start, blocked = event.start, event.blocked_cell
        del answer
        if name == "cap":
            t0 = perf_counter_ns()
            answer = limited(event, max_extra=0, prune=True)
        else:
            t0 = perf_counter_ns()
            answer = ds.advance(start, blocked)
        elapsed += perf_counter_ns()-t0
        if answer != getattr(step, name):
            raise AssertionError("Timed result differs from audited replay")
        samples.append(elapsed)
    return samples


def order(rnd, index):
    return ("cap", "dstar") if (rnd+index//2) % 2 else ("dstar", "cap")


def timing_rows(runs, rounds):
    yield ("round", "mode", "case", "size", "k", "cap_ns", "dstar_ns", "first")
    for mode in MODES:
        first = next(r for r in runs if r.trip.mode == mode)
        for policy in ("cap", "dstar"):
            measure(first.trip, policy)
    for rnd in range(1, rounds+1):
        indices = range(len(runs))
        for i in (indices if rnd % 2 else reversed(indices)):
            r = runs[i]
            policies = order(rnd, i)
            samples = {key: measure(r.trip, key) for key in policies}
            for k, (cap, ds) in enumerate(zip(samples["cap"], samples["dstar"], strict=True)):
                yield rnd, r.trip.mode, r.case, r.size, k, cap, ds, policies[0]


def series(group, runs, log, rounds, limit):
    sel = [r for r in runs if group in ("all", r.size)]
    cohort = [r for r in sel if r.trip.mode == "stress" and fixed(r.trip)]
    direct = [r for r in sel if r.trip.mode == "direct"]

    def point(sub, k, *, omit_failure=False):
        means = []
        for rnd in range(1, rounds+1):
            keys = [(rnd, r.trip.mode, r.case, k if k is not None else
                     r.trip.closures - int(omit_failure and r.trip.stop == "disconnected"))
                    for r in sub]
            means.append(tuple(sum(log[key][col] for key in keys)/len(keys)/1000 for col in (0, 1)))
        return (round(median(a for a, b in means), 3), round(median(b for a, b in means), 3),
                sum(b < a for a, b in means))

    direct_cap, direct_ds, direct_wins = point(direct, None)
    before_cap, before_ds, _ = point(direct, None, omit_failure=True)
    seq = [point(cohort, k) for k in range(limit+1)] if cohort else []
    def trip_delta(r, k):
        samples = [log[j, "stress", r.case, k] for j in range(1, rounds+1)]
        return median(b-a for a, b in samples)

    map_wins = [sum(trip_delta(r, k) < 0 for r in cohort) for k in range(len(seq))]
    better = [b < a for a, b, _ in seq]
    return dict(n=len(cohort), cap0p=[v[0] for v in seq], dstar=[v[1] for v in seq],
                wins=[v[2] for v in seq], first=next((i for i in range(1, len(seq)) if better[i]), None),
                sustained=next((i for i in range(1, len(seq)) if all(better[i:])), None),
                direct_cap_us=direct_cap, direct_dstar_us=direct_ds, direct_wins=direct_wins,
                map_wins=map_wins, before_cap_us=before_cap, before_dstar_us=before_ds)


def save_csv(path, rows):
    with path.open("x", newline="", encoding="utf8") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(data):
    return (json.dumps(data, indent=2, allow_nan=False)+"\n").encode()


def process(folder, *, per_group=30, limit=16, rounds=6, seed_base=7_000_001, check=False):
    conf = folder/"summary.json"
    times = folder/"times.csv"
    report = folder/"timing.json"
    if check:
        saved = json.loads(conf.read_bytes())
        per_group, limit, seed_base = (saved[k] for k in ("per_group","limit","seed_base"))
        meta = json.loads(report.read_bytes())
        rounds = meta["rounds"]
    if not (1 <= per_group <= 100 and 1 <= limit <= 50 and 2 <= rounds <= 30 and rounds % 2 == 0):
        raise ValueError("Expected 1..100 maps per group, 1..50 closures and 2..30 even rounds")
    if not check:
        folder.mkdir(parents=True, exist_ok=False)
    runs = list(generate(per_group, limit, seed_base))
    real = folder/"events.csv"
    if check:
        with TemporaryDirectory() as tmp:
            temp = Path(tmp)/"events.csv"
            save_csv(temp, events(runs))
            if temp.read_bytes() != real.read_bytes():
                raise ValueError("Deterministic event records changed")
    else:
        save_csv(real, events(runs))
    summary = dict(version=__version__, per_group=per_group, limit=limit, seed_base=seed_base,
                   lead=LEAD, move=1, events_sha256=digest(real),
                   groups={k: counts([r for r in runs if k in ("all", r.size)]) for k in GROUPS})
    if not check:
        conf.write_bytes(encode(summary))
        print("Verified against BFS. Timing fresh replays now.", flush=True)
        save_csv(times, timing_rows(runs, rounds))
        meta = dict(rounds=rounds, python=platform.python_version(), system=platform.system(),
                    cpu=platform.processor(), unit="microseconds", clock="perf_counter_ns")
    with times.open(encoding="utf8", newline="") as f:
        log = {}
        indices = {(r.trip.mode, r.case): i for i, r in enumerate(runs)}
        for row in csv.DictReader(f):
            key = int(row["round"]), row["mode"], row["case"], int(row["k"])
            if key[1:3] not in indices or row["first"] != order(key[0], indices[key[1:3]])[0]:
                raise ValueError("Inconsistent planner order")
            pair = int(row["cap_ns"]), int(row["dstar_ns"])
            if key in log or min(pair) < 0:
                raise ValueError("Invalid timing row")
            log[key] = pair
    if len(log) != rounds*sum(len(r.trip.steps) for r in runs):
        raise ValueError("Missing or additional timing rows")
    for rnd in range(1, rounds+1):
        for r in runs:
            prev = (0, 0)
            for i in range(len(r.trip.steps)):
                pair = log[rnd, r.trip.mode, r.case, i]
                if any(a < b for a, b in zip(pair, prev)):
                    raise ValueError("Decreasing cumulative duration")
                prev = pair
    meta.update(times_sha256=digest(times), events_sha256=digest(real),
                groups={g: series(g, runs, log, rounds, limit) for g in GROUPS})
    if not check:
        report.write_bytes(encode(meta))
    if encode(summary) != conf.read_bytes() or encode(meta) != report.read_bytes():
        raise ValueError("Event or timing summary differs")
    print("Replayed events and checked saved timing arithmetic." if check else "Saved observations.")
    for g, group in meta["groups"].items():
        print(g, "fixed", group["n"], "first", group["first"], "sustained", group["sustained"],
              "direct total us", group["direct_cap_us"], group["direct_dstar_us"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--per-group", type=int, default=30)
    parser.add_argument("--seed-base", type=int, default=7_000_001)
    parser.add_argument("--limit", type=int, default=16)
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--check", action="store_true", help="Use saved settings and clocks, no writes")
    a = parser.parse_args()
    process(**vars(a))
