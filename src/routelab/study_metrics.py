"""Check Stage 11 tables against the saved summaries and derive report metrics."""
from __future__ import annotations

import csv
import hashlib
import io
import math
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from statistics import fmean, median

from .stats import paired_comparison

_FILES = ("exp_a_terrains.csv", "exp_b_scaling.csv", "exp_c_general.csv", "exp_d_selector.csv")


def _require(ok, name):
    if not ok:
        raise ValueError(f"Inconsistent study data in {name}")


def _match(saved, **expected):
    """Allow for rounding in saved summaries and different Python summation orders."""
    for name, value in expected.items():
        got = saved[name]
        if isinstance(value, float):
            tol = 0 if name == "p_value" else 0.001000001
            _require(math.isclose(got, value, rel_tol=1e-10, abs_tol=tol), name)
        else:
            _require(got == value, name)


def _read(folder, name, digest):
    raw = (folder / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch for {name}")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    _require(rows, name)
    for r in rows:
        r["seed"] = int(r["seed"])
        _require(None not in r and None not in r.values(), name)
        for field, value in r.items():
            if field.endswith("_us"):
                t = float(value)
                _require(math.isfinite(t) and t >= 0, field)
                r[field] = t
    return rows


def _stats(saved, rows, a="cap_total_us", b="dstar_total_us"):
    stats = paired_comparison([r[a] for r in rows], [r[b] for r in rows])
    _match(saved, **asdict(stats))


def _events(rows, saved, limit):
    for r in rows:
        n, stop = int(r["closures"]), r["stop"]
        r["closures"] = n
        _require(0 <= n <= limit and (
            (stop == "limit" and n == limit) or (stop == "disconnected" and n > 0)
            or (stop == "too_short" and n < limit)), "closures/stop")
        for policy in ("cap", "dstar"):
            init, total = r[policy+"_init_us"], r[policy+"_total_us"]
            before = r.get(policy+"_before_disc_us", total)
            _require(init <= before <= total and (stop == "disconnected" or before == total), policy)
            if policy+"_replan_us" in r:
                _require(abs(total-init-r[policy+"_replan_us"]) < 0.001, policy+"_replan_us")
    events = sum(r["closures"] for r in rows)
    # A disconnection ends a trip on its one unreachable event. A short path
    # ends it before another event is scheduled.
    stops = Counter(r["stop"] for r in rows)
    failed = stops["disconnected"]
    _match(saved, events_total=events)
    return dict(trips=len(rows), events=events, reachable=events-failed,
                unreachable=failed, too_short=stops["too_short"])


def _curve(cell, full, limit):
    curves = []
    for policy in ("cap", "dstar"):
        seq = cell[policy+"_curve_us"]
        _require(len(seq) == (limit+1 if full else 0), "curve length")
        if full:
            _require(all(math.isfinite(x) and 0 <= x <= y for x, y in zip(seq, seq[1:])),
                     "cumulative time")
            for i, kind in ((0, "_init_us"), (-1, "_total_us")):
                _require(abs(seq[i]-fmean(r[policy+kind] for r in full)) <= 0.000501, "curve endpoint")
        curves.append(seq)
    ahead = [b < a for a, b in zip(*curves)]
    _match(cell, first_crossover=next((i for i in range(1, len(ahead)) if ahead[i]), None),
           sustained_crossover=next((i for i in range(1, len(ahead)) if all(ahead[i:])), None))


def _terrains(rows_a, rows_b, a, b, limit):
    """Validate full cohorts and all-map means, including B's reused A cells."""
    _match(a, trips_total=len(rows_a), maps_total=len(rows_a)//2, extra_steps_total=0)
    _match(b, large_maps_total=len(rows_b), extra_steps_total=0)
    grouped = defaultdict(list)
    for r in rows_a + rows_b:
        grouped[r["terrain"], r["size"]].append(r)
    a_keys = {(t, s) for t, cells in a["terrains"].items() for s in cells}
    b_keys = {(t, s) for t in b["terrains"] for s in b["sizes"]}
    _require(grouped.keys() == a_keys | b_keys, "terrain groups")
    for (terrain, size), rows in grouped.items():
        direct = [r for r in rows if r.get("mode") == "direct"]
        stress = [r for r in rows if r.get("mode", "stress") == "stress"]
        full = [r for r in stress if r["stop"] == "limit"]
        seeds = {r["seed"] for r in stress}
        _require(stress and len(stress) == len(seeds) and len(stress)+len(direct) == len(rows), "trip keys")
        times = {}
        for p in ("cap", "dstar"):
            init = fmean(r[p+"_init_us"] for r in stress)
            times["init_"+p+"_us"] = init
            times["replan_"+p+"_us"] = fmean(r[p+"_total_us"] for r in stress)-init
        if (terrain, size) in a_keys:
            _require(len(direct) == len(stress) and {r["seed"] for r in direct} == seeds, "A pairs")
            cell = a["terrains"][terrain][size]
            _match(cell, maps=len(stress), stress_full_n=len(full),
                   stress_survival_pct=round(100*len(full)/len(stress), 1),
                   direct_disconnected_n=sum(r["stop"] == "disconnected" for r in direct), **times)
            _stats(cell["stress_all_stats"], stress)
            _stats(cell["direct_incl_stats"], direct)
            _stats(cell["direct_excl_stats"], direct, "cap_before_disc_us", "dstar_before_disc_us")
            _curve(cell, full, limit)
            if full:
                _stats(cell["stress_full_stats"], full)
            else:
                _require(cell["stress_full_stats"] is None, "empty full cohort")
        if (terrain, size) in b_keys:
            cell = b["terrains"][terrain][size]
            for p in ("cap", "dstar"):
                key = p+"_total_us"
                times["total_"+p+"_us"] = fmean(r[key] for r in stress)
                times["full_"+p+"_us"] = fmean(r[key] for r in full) if full else None
            _match(cell, maps=len(stress), full_n=len(full), area=math.prod(map(int, size.split("x"))),
                   **times)
            _stats(cell["stats"], stress)


def _regimes(rows, saved):
    _match(saved, trips_total=len(rows), dijkstra_extra_cost_total=0)
    _require(set(saved["regimes"]) == {r["regime"] for r in rows}, "regimes")
    _require(set(saved["by_terrain"]) == {r["terrain"] for r in rows}, "regime terrains")
    for name, regime in saved["regimes"].items():
        subset = [r for r in rows if r["regime"] == name]
        _match(regime, mean_closures=round(fmean(r["closures"] for r in subset), 2))
        for r in subset:
            _match(regime, diagonal=bool(int(r["diagonal"])), cluster=r["cluster"])
        groups = [(regime, subset)]
        for t, cells in saved["by_terrain"].items():
            groups.append((cells[name], [r for r in subset if r["terrain"] == t]))
        for cell, group in groups:
            _match(cell, trips=len(group), full_n=sum(r["stop"] == "limit" for r in group))
            _stats(cell["stats"], group)


def _selector(rows, saved, limit):
    """One paired observation per map, equally weighted across maps."""
    by_map = defaultdict(dict)
    picks = Counter()
    choices = []
    for r in rows:
        tasks = by_map[r["terrain"], r["size"], r["seed"]]
        key = r["mode"], int(r["expected_closures"])
        _require(key not in tasks and 0 < key[1] <= limit and
                 (key == ("direct", limit) or key[0] == "stress"), "selector task key")
        _require(int(r["disconnect_risk"]) == int(key[0] == "direct"), "disconnect_risk")
        tasks[key] = r
        costs = {"cap0p": r["cap_us"], "dstar": r["dstar_us"]}
        _match(r, oracle_choice=min(costs, key=costs.get), oracle_us=min(costs.values()))
        for policy in ("learned", "default"):
            price = costs[r[policy+"_choice"]] + r["selector_overhead_us"]
            _require(abs(price-r[policy+"_us"]) < 0.001, policy+"_us")
        picks[r["learned_choice"]] += 1
        choices.append(costs[r["learned_choice"]]-r["cap_us"])
    n = len(rows)
    overhead = [r["selector_overhead_us"] for r in rows]
    _match(saved, test_tasks=n, mean_selector_overhead_us=round(sum(overhead)/n, 2),
           median_selector_overhead_us=round(median(overhead), 2),
           learned_picks={p: picks[p] for p in ("cap0p", "dstar")})
    for policy in ("learned", "default"):
        wins = sum(r[policy+"_choice"] == r["oracle_choice"] for r in rows)
        _match(saved, **{policy+"_accuracy_pct": round(100*wins/n, 1)})
    columns = dict(always_cap0p="cap_us", always_dstar="dstar_us", default_rule="default_us",
                   learned_auto="learned_us", oracle="oracle_us")
    totals = {label: sum(r[col] for r in rows) for label, col in columns.items()}
    for label, total in totals.items():
        _match(saved["totals_ms"], **{label: round(total/1000, 2)})
        if label != "oracle":
            _match(saved["regret_ms"], **{label: round((total-totals["oracle"])/1000, 2)})
        if label in ("always_cap0p", "always_dstar", "default_rule"):
            _stats(saved["vs_"+label], rows, columns[label], "learned_us")
    _require(all(("direct", limit) in ts for ts in by_map.values()), "missing direct task")

    def per_map(field):
        return [fmean(t[field] for t in tasks.values()) for tasks in by_map.values()]

    stats = paired_comparison(per_map("cap_us"), per_map("learned_us"))
    cap_wins = sum(r["oracle_choice"] == "cap0p" for r in rows)
    return dict(maps=len(by_map), tasks=n, cap_accuracy_pct=round(100*cap_wins/n, 2),
                overhead_ms=round(math.fsum(overhead)/1000, 6),
                choice_delta_ms=round(math.fsum(choices)/1000, 6),
                total_delta_ms=round((totals["learned_auto"]-totals["always_cap0p"])/1000, 6),
                map_stats=asdict(stats))


def summarize(folder: Path, summary: dict) -> dict:
    """Check CSV hashes and report arithmetic without re-running or timing planners.

    Only endpoints of cumulative curves are present in the CSVs. Interior
    points are checked for monotonicity and crossover consistency. Selector
    deltas use all task totals, while map_stats compares mean µs per map.
    """
    try:
        hashes = summary["files_sha256"]
        _require(set(hashes) == set(_FILES), "CSV file list")
        a, b, c, d = [_read(folder, name, hashes[name]) for name in _FILES]
        limit = summary["config"]["limit"]
        events = {k: _events(rows, summary[k], limit)
                  for k, rows in (("exp_a", a), ("exp_b", b), ("exp_c", c))}
        events["all"] = {k: sum(v[k] for v in events.values()) for k in events["exp_a"]}
        _terrains(a, b, summary["exp_a"], summary["exp_b"], limit)
        _regimes(c, summary["exp_c"])
        return {"events": events, "selector": _selector(d, summary["exp_d"], limit)}
    except (KeyError, TypeError, AttributeError, IndexError, ZeroDivisionError, csv.Error) as err:
        raise ValueError(f"Malformed study data ({err})") from err
