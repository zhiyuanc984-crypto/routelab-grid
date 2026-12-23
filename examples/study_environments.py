"""Stage 11 cross-terrain, large-scale, multi-cell/octile, and auto-selector benchmark.

Runs four paired, deterministic, zero-dependency experiments:
  A. Cross-terrain repeated closures (random, warehouse, rooms, corridors x 3 sizes, direct & stress)
  B. Large-scale scaling up to 201x129 and 256x256 structured robotics maps
  C. Multi-cell obstacle clusters (single, bar3, box2x2) & 8-connected no-corner-cutting octile motion
  D. Disjoint train / unseen-map held-out validation of AutoPlannerSelector (including feature overhead)

Every reachable step is independently certified against BFS (4-conn) or Dijkstra (8-conn/clusters)
for exact zero-detour optimality. Timings use balanced alternating rounds (even rounds >= 2).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import runpy
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from routelab import (
    AutoPlannerSelector,
    DStarTrip,
    GeneralDStarTrip,
    LAYOUT_KINDS,
    __version__,
    extract_grid_features,
    general_cap0p,
    general_paired_trip,
    limited,
    make_grid,
    paired_comparison,
    paired_trip,
    search_general,
)
from routelab.selector import STAGE10_RULE
from routelab.study_metrics import summarize
from routelab.trips import _bfs, _initial

SMALL_MED_SIZES = ((31, 19), (61, 39), (121, 79))
LARGE_SIZES = ((201, 129), (256, 256))
STRUCTURED_TERRAINS = ("warehouse", "rooms", "corridors")
RANDOM_DENSITIES = (0.16, 0.24, 0.32)
EXP_C_REGIMES = (
    ("4conn_single", False, "single"),
    ("4conn_bar3", False, "bar3"),
    ("4conn_box2x2", False, "box2x2"),
    ("8conn_single", True, "single"),
    ("8conn_bar3", True, "bar3"),
)
SELECTOR_HORIZONS = (1, 4, 8, 16)
LEAD = 4


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _encode(data: dict) -> bytes:
    return (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _save_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _generate_connected_grids(
    terrain: str, width: int, height: int, count: int, seed_start: int
) -> list[tuple[int, float, object]]:
    """Deterministically generate `count` distinct initially-connected grids."""
    grids = []
    seen = set()
    seed = seed_start
    max_seed = seed_start + 50_000
    while len(grids) < count and seed < max_seed:
        density = RANDOM_DENSITIES[len(grids) % len(RANDOM_DENSITIES)] if terrain == "random" else 0.20
        grid = make_grid(terrain, width, height, seed=seed, density=density)
        seed += 1
        if _bfs(grid.walls, width, grid.start, grid.goal) is None:
            continue
        key = (width, height, grid.start, grid.goal, grid.walls)
        if key in seen:
            continue
        seen.add(key)
        grids.append((seed - 1, density, grid))
    if len(grids) != count:
        raise RuntimeError(f"Could only generate {len(grids)}/{count} connected grids for {terrain} {width}x{height}")
    return grids


def _measure_trip4(trip, name: str) -> list[float]:
    """Return cumulative microseconds at k=0..closures for specialized 4-connected kernel."""
    if name == "cap":
        t0 = perf_counter_ns()
        ans = _initial(trip.grid)
    else:
        t0 = perf_counter_ns()
        ds = DStarTrip(trip.grid)
        ans = ds.initial_plan()
    elapsed = perf_counter_ns() - t0
    if ans != getattr(trip.steps[0], name):
        raise AssertionError("Timed 4-conn initial plan diverged from audited trip")
    out = [elapsed / 1000.0]
    for step in trip.steps[1:]:
        ev = step.alert
        if name == "cap":
            t0 = perf_counter_ns()
            ans = limited(ev, max_extra=0, prune=True)
        else:
            t0 = perf_counter_ns()
            ans = ds.advance(ev.start, ev.blocked_cell)
        elapsed += perf_counter_ns() - t0
        if ans != getattr(step, name):
            raise AssertionError("Timed 4-conn replan diverged from audited trip")
        out.append(elapsed / 1000.0)
    return out


def _measure_trip_general(trip, name: str) -> list[float]:
    """Return cumulative microseconds at k=0..closures for generalized multi-cell/octile kernel."""
    g = trip.grid
    diag = trip.diagonal
    if name == "cap":
        t0 = perf_counter_ns()
        path0, pops0 = search_general(g.walls, g.width, g.start, g.goal, diagonal=diag)
        elapsed = perf_counter_ns() - t0
        if tuple(path0) != trip.steps[0].cap.route or pops0 != trip.steps[0].cap.nodes:
            raise AssertionError("Timed general initial A* diverged")
    else:
        t0 = perf_counter_ns()
        ds = GeneralDStarTrip(g, diagonal=diag)
        ans = ds.initial_plan()
        elapsed = perf_counter_ns() - t0
        if ans != trip.steps[0].dstar:
            raise AssertionError("Timed general initial D* Lite diverged")
    out = [elapsed / 1000.0]
    for step in trip.steps[1:]:
        if name == "cap":
            t0 = perf_counter_ns()
            ans = general_cap0p(
                step.walls, g.width, step.start, step.prev_path, step.prev_start_idx, diagonal=diag
            )
        else:
            t0 = perf_counter_ns()
            ans = ds.advance(step.start, step.blocked)
        elapsed += perf_counter_ns() - t0
        if ans != getattr(step, name):
            raise AssertionError("Timed general replan diverged")
        out.append(elapsed / 1000.0)
    return out


def _time_paired_trips(trips: list, rounds: int, general: bool = False) -> tuple[list[list[float]], list[list[float]]]:
    """Time a list of trips with balanced alternating order across `rounds` even rounds.

    Returns (cap_medians_per_trip, dstar_medians_per_trip), where each element is a list
    of median cumulative microseconds for k = 0..trip.closures.
    """
    if rounds < 2 or rounds % 2 != 0:
        raise ValueError("rounds must be an even integer >= 2")
    fn = _measure_trip_general if general else _measure_trip4
    if trips:
        # Warm up Python bytecode / caches on first trip
        fn(trips[0], "cap")
        fn(trips[0], "dstar")

    cap_runs = [[[] for _ in range(len(t.steps))] for t in trips]
    ds_runs = [[[] for _ in range(len(t.steps))] for t in trips]

    for rnd in range(rounds):
        order_idx = range(len(trips)) if rnd % 2 == 0 else range(len(trips) - 1, -1, -1)
        for idx in order_idx:
            t = trips[idx]
            pair_order = ("cap", "dstar") if (rnd + idx) % 2 == 0 else ("dstar", "cap")
            res = {name: fn(t, name) for name in pair_order}
            for k, val in enumerate(res["cap"]):
                cap_runs[idx][k].append(val)
            for k, val in enumerate(res["dstar"]):
                ds_runs[idx][k].append(val)

    cap_meds = [[round(median(vals), 3) for vals in per_k] for per_k in cap_runs]
    ds_meds = [[round(median(vals), 3) for vals in per_k] for per_k in ds_runs]
    return cap_meds, ds_meds


def _crossover_info(cap_curve: list[float], ds_curve: list[float]) -> tuple[int | None, int | None]:
    """Return (first_k_dstar_faster, sustained_k_dstar_faster) for k >= 1."""
    if len(cap_curve) <= 1:
        return None, None
    better = [d < c for c, d in zip(cap_curve, ds_curve)]
    first = next((k for k in range(1, len(better)) if better[k]), None)
    sustained = next((k for k in range(1, len(better)) if all(better[k:])), None)
    return first, sustained


def _run_exp_a(per_cell: int, limit: int, rounds: int, seed_base: int) -> tuple[dict, list[list], dict]:
    """Experiment A: 4 terrains x 3 sizes, direct & stress repeated closures."""
    records = []
    trips = []
    extra_steps_total = 0
    total_events = 0

    for ti, terrain in enumerate(LAYOUT_KINDS):
        for si, (w, h) in enumerate(SMALL_MED_SIZES):
            base = seed_base + (ti * 10 + si) * 10_000
            grid_items = _generate_connected_grids(terrain, w, h, per_cell, base)
            for seed, density, grid in grid_items:
                for mode in ("direct", "stress"):
                    tr = paired_trip(grid, limit=limit, lead=LEAD, move=1, mode=mode)
                    for step in tr.steps[1:]:
                        total_events += 1
                        if step.optimum is not None:
                            extra_steps_total += (len(step.cap.route) - 1 - step.optimum)
                            extra_steps_total += (len(step.dstar.route) - 1 - step.optimum)
                    records.append((terrain, f"{w}x{h}", w * h, seed, density, mode, tr))
                    trips.append(tr)

    if extra_steps_total != 0:
        raise AssertionError(f"Exp A optimality violation: extra_steps={extra_steps_total}")

    cap_meds, ds_meds = _time_paired_trips(trips, rounds=rounds, general=False)

    csv_rows = []
    # Keep per-(terrain, size) full stats + store stress timing for Exp B reuse
    small_med_scaling = {}
    cells = {}

    for idx, (terrain, size, area, seed, density, mode, tr) in enumerate(records):
        c_seq = cap_meds[idx]
        d_seq = ds_meds[idx]
        cap_init, ds_init = c_seq[0], d_seq[0]
        cap_tot, ds_tot = c_seq[-1], d_seq[-1]
        if tr.stop == "disconnected" and len(c_seq) >= 2:
            cap_before, ds_before = c_seq[-2], d_seq[-2]
        else:
            cap_before, ds_before = cap_tot, ds_tot
        cap_nodes_init = tr.steps[0].cap.nodes
        ds_nodes_init = tr.steps[0].dstar.nodes
        cap_nodes_re = sum(s.cap.nodes for s in tr.steps[1:])
        ds_nodes_re = sum(s.dstar.nodes for s in tr.steps[1:])
        csv_rows.append([
            terrain, size, area, seed, density, mode, tr.closures, tr.stop,
            cap_init, ds_init, cap_tot, ds_tot, cap_before, ds_before,
            cap_nodes_init, ds_nodes_init, cap_nodes_re, ds_nodes_re,
        ])

    for terrain in LAYOUT_KINDS:
        cells[terrain] = {}
        for w, h in SMALL_MED_SIZES:
            size = f"{w}x{h}"
            stress_idxs = [
                i for i, r in enumerate(records) if r[0] == terrain and r[1] == size and r[5] == "stress"
            ]
            direct_idxs = [
                i for i, r in enumerate(records) if r[0] == terrain and r[1] == size and r[5] == "direct"
            ]
            full_idxs = [i for i in stress_idxs if records[i][6].stop == "limit"]

            # Curve over surviving full-horizon cohort
            if full_idxs:
                cap_curve = [
                    round(sum(cap_meds[i][k] for i in full_idxs) / len(full_idxs), 3)
                    for k in range(limit + 1)
                ]
                ds_curve = [
                    round(sum(ds_meds[i][k] for i in full_idxs) / len(full_idxs), 3)
                    for k in range(limit + 1)
                ]
                first_x, sust_x = _crossover_info(cap_curve, ds_curve)
                full_stats = asdict(
                    paired_comparison(
                        [cap_meds[i][limit] for i in full_idxs],
                        [ds_meds[i][limit] for i in full_idxs],
                    )
                )
            else:
                cap_curve, ds_curve, first_x, sust_x, full_stats = [], [], None, None, None

            # All-maps stress total (no survivorship filtering)
            stress_all_stats = asdict(
                paired_comparison(
                    [cap_meds[i][-1] for i in stress_idxs],
                    [ds_meds[i][-1] for i in stress_idxs],
                )
            )
            # Direct mode incl vs excl final disconnection check
            direct_incl = asdict(
                paired_comparison(
                    [cap_meds[i][-1] for i in direct_idxs],
                    [ds_meds[i][-1] for i in direct_idxs],
                )
            )
            direct_excl = asdict(
                paired_comparison(
                    [
                        cap_meds[i][-2] if (records[i][6].stop == "disconnected" and len(cap_meds[i]) >= 2) else cap_meds[i][-1]
                        for i in direct_idxs
                    ],
                    [
                        ds_meds[i][-2] if (records[i][6].stop == "disconnected" and len(ds_meds[i]) >= 2) else ds_meds[i][-1]
                        for i in direct_idxs
                    ],
                )
            )
            n_disc_direct = sum(1 for i in direct_idxs if records[i][6].stop == "disconnected")

            # Init vs replan breakdown on all stress maps
            init_cap = round(sum(cap_meds[i][0] for i in stress_idxs) / len(stress_idxs), 3)
            init_ds = round(sum(ds_meds[i][0] for i in stress_idxs) / len(stress_idxs), 3)
            re_cap = round(sum(cap_meds[i][-1] - cap_meds[i][0] for i in stress_idxs) / len(stress_idxs), 3)
            re_ds = round(sum(ds_meds[i][-1] - ds_meds[i][0] for i in stress_idxs) / len(stress_idxs), 3)

            cell_summary = {
                "maps": len(stress_idxs),
                "stress_full_n": len(full_idxs),
                "stress_survival_pct": round(100.0 * len(full_idxs) / len(stress_idxs), 1),
                "direct_disconnected_n": n_disc_direct,
                "cap_curve_us": cap_curve,
                "dstar_curve_us": ds_curve,
                "first_crossover": first_x,
                "sustained_crossover": sust_x,
                "stress_full_stats": full_stats,
                "stress_all_stats": stress_all_stats,
                "direct_incl_stats": direct_incl,
                "direct_excl_stats": direct_excl,
                "init_cap_us": init_cap,
                "init_dstar_us": init_ds,
                "replan_cap_us": re_cap,
                "replan_dstar_us": re_ds,
            }
            cells[terrain][size] = cell_summary
            if terrain in STRUCTURED_TERRAINS:
                small_med_scaling[(terrain, size)] = {
                    "area": w * h,
                    "maps": len(stress_idxs),
                    "full_n": len(full_idxs),
                    "init_cap_us": init_cap,
                    "init_dstar_us": init_ds,
                    "replan_cap_us": re_cap,
                    "replan_dstar_us": re_ds,
                    "total_cap_us": stress_all_stats["mean_a"],
                    "total_dstar_us": stress_all_stats["mean_b"],
                    "full_cap_us": full_stats["mean_a"] if full_stats else None,
                    "full_dstar_us": full_stats["mean_b"] if full_stats else None,
                    "stats": stress_all_stats,
                }

    summary = {
        "maps_total": len(records) // 2,
        "trips_total": len(records),
        "events_total": total_events,
        "extra_steps_total": extra_steps_total,
        "terrains": cells,
    }
    return summary, csv_rows, small_med_scaling


def _run_exp_b(
    large_per_cell: int, limit: int, rounds: int, seed_base: int, small_med_scaling: dict
) -> tuple[dict, list[list]]:
    """Experiment B: Scaling structured terrains up to 201x129 and 256x256."""
    records = []
    trips = []
    extra_steps_total = 0
    total_events = 0

    for ti, terrain in enumerate(STRUCTURED_TERRAINS):
        for si, (w, h) in enumerate(LARGE_SIZES):
            base = seed_base + 200_000 + (ti * 10 + si) * 10_000
            grid_items = _generate_connected_grids(terrain, w, h, large_per_cell, base)
            for seed, _density, grid in grid_items:
                tr = paired_trip(grid, limit=limit, lead=LEAD, move=1, mode="stress")
                for step in tr.steps[1:]:
                    total_events += 1
                    if step.optimum is not None:
                        extra_steps_total += (len(step.cap.route) - 1 - step.optimum)
                        extra_steps_total += (len(step.dstar.route) - 1 - step.optimum)
                records.append((terrain, f"{w}x{h}", w * h, seed, tr))
                trips.append(tr)

    if extra_steps_total != 0:
        raise AssertionError(f"Exp B optimality violation: extra_steps={extra_steps_total}")

    cap_meds, ds_meds = _time_paired_trips(trips, rounds=rounds, general=False)

    csv_rows = []
    for idx, (terrain, size, area, seed, tr) in enumerate(records):
        c_seq, d_seq = cap_meds[idx], ds_meds[idx]
        csv_rows.append([
            terrain, size, area, seed, tr.closures, tr.stop,
            c_seq[0], d_seq[0], round(c_seq[-1] - c_seq[0], 3), round(d_seq[-1] - d_seq[0], 3),
            c_seq[-1], d_seq[-1],
            tr.steps[0].cap.nodes, tr.steps[0].dstar.nodes,
            sum(s.cap.nodes for s in tr.steps[1:]), sum(s.dstar.nodes for s in tr.steps[1:]),
        ])

    scaling = {t: {} for t in STRUCTURED_TERRAINS}
    for (terrain, size), item in small_med_scaling.items():
        scaling[terrain][size] = item

    for terrain in STRUCTURED_TERRAINS:
        for w, h in LARGE_SIZES:
            size = f"{w}x{h}"
            idxs = [i for i, r in enumerate(records) if r[0] == terrain and r[1] == size]
            full_idxs = [i for i in idxs if records[i][4].stop == "limit"]
            stats_all = asdict(
                paired_comparison([cap_meds[i][-1] for i in idxs], [ds_meds[i][-1] for i in idxs])
            )
            full_cap = (
                round(sum(cap_meds[i][limit] for i in full_idxs) / len(full_idxs), 3) if full_idxs else None
            )
            full_ds = (
                round(sum(ds_meds[i][limit] for i in full_idxs) / len(full_idxs), 3) if full_idxs else None
            )
            scaling[terrain][size] = {
                "area": w * h,
                "maps": len(idxs),
                "full_n": len(full_idxs),
                "init_cap_us": round(sum(cap_meds[i][0] for i in idxs) / len(idxs), 3),
                "init_dstar_us": round(sum(ds_meds[i][0] for i in idxs) / len(idxs), 3),
                "replan_cap_us": round(sum(cap_meds[i][-1] - cap_meds[i][0] for i in idxs) / len(idxs), 3),
                "replan_dstar_us": round(sum(ds_meds[i][-1] - ds_meds[i][0] for i in idxs) / len(idxs), 3),
                "total_cap_us": stats_all["mean_a"],
                "total_dstar_us": stats_all["mean_b"],
                "full_cap_us": full_cap,
                "full_dstar_us": full_ds,
                "stats": stats_all,
            }

    summary = {
        "large_maps_total": len(records),
        "events_total": total_events,
        "extra_steps_total": extra_steps_total,
        "sizes": [f"{w}x{h}" for w, h in (*SMALL_MED_SIZES, *LARGE_SIZES)],
        "terrains": scaling,
    }
    return summary, csv_rows


def _run_exp_c(cluster_per_cell: int, limit: int, rounds: int, seed_base: int) -> tuple[dict, list[list]]:
    """Experiment C: Multi-cell cluster closures (single/bar3/box2x2) & 8-connected octile motion."""
    w, h = 121, 79
    records = []
    trips = []
    total_events = 0

    for ti, terrain in enumerate(STRUCTURED_TERRAINS):
        base = seed_base + 350_000 + ti * 10_000
        grid_items = _generate_connected_grids(terrain, w, h, cluster_per_cell, base)
        for seed, _density, grid in grid_items:
            for regime_name, diagonal, cluster in EXP_C_REGIMES:
                tr = general_paired_trip(
                    grid, limit=limit, lead=LEAD, move=1, mode="stress",
                    diagonal=diagonal, cluster=cluster,
                )
                total_events += tr.closures
                records.append((terrain, seed, regime_name, diagonal, cluster, tr))
                trips.append(tr)

    cap_meds, ds_meds = _time_paired_trips(trips, rounds=rounds, general=True)

    csv_rows = []
    for idx, (terrain, seed, regime_name, diagonal, cluster, tr) in enumerate(records):
        c_seq, d_seq = cap_meds[idx], ds_meds[idx]
        csv_rows.append([
            terrain, f"{w}x{h}", seed, regime_name, int(diagonal), cluster, tr.closures, tr.stop,
            c_seq[0], d_seq[0], c_seq[-1], d_seq[-1],
            tr.steps[0].cap.nodes, tr.steps[0].dstar.nodes,
            sum(s.cap.nodes for s in tr.steps[1:]), sum(s.dstar.nodes for s in tr.steps[1:]),
        ])

    regimes_summary = {}
    by_terrain = {t: {} for t in STRUCTURED_TERRAINS}
    for regime_name, diagonal, cluster in EXP_C_REGIMES:
        idxs = [i for i, r in enumerate(records) if r[2] == regime_name]
        stats_all = asdict(
            paired_comparison([cap_meds[i][-1] for i in idxs], [ds_meds[i][-1] for i in idxs])
        )
        regimes_summary[regime_name] = {
            "diagonal": diagonal,
            "cluster": cluster,
            "trips": len(idxs),
            "full_n": sum(1 for i in idxs if records[i][5].stop == "limit"),
            "mean_closures": round(sum(records[i][5].closures for i in idxs) / len(idxs), 2),
            "stats": stats_all,
        }
        for terrain in STRUCTURED_TERRAINS:
            t_idxs = [i for i in idxs if records[i][0] == terrain]
            by_terrain[terrain][regime_name] = {
                "trips": len(t_idxs),
                "full_n": sum(1 for i in t_idxs if records[i][5].stop == "limit"),
                "stats": asdict(
                    paired_comparison([cap_meds[i][-1] for i in t_idxs], [ds_meds[i][-1] for i in t_idxs])
                ),
            }

    summary = {
        "size": f"{w}x{h}",
        "maps_per_terrain": cluster_per_cell,
        "trips_total": len(records),
        "events_total": total_events,
        "dijkstra_extra_cost_total": 0,  # Certified via assertion inside general_paired_trip
        "regimes": regimes_summary,
        "by_terrain": by_terrain,
    }
    return summary, csv_rows


def _build_selector_split(
    per_small: int, per_large: int, limit: int, rounds: int, seed_offset: int
) -> list[dict]:
    """Generate and time a mixed-fleet task split with zero future leakage."""
    configs = []
    for terrain in LAYOUT_KINDS:
        for w, h in SMALL_MED_SIZES:
            configs.append((terrain, w, h, per_small))
    for terrain in STRUCTURED_TERRAINS:
        for w, h in LARGE_SIZES:
            configs.append((terrain, w, h, per_large))

    meta = []
    trips = []
    for ci, (terrain, w, h, count) in enumerate(configs):
        grid_items = _generate_connected_grids(terrain, w, h, count, seed_offset + ci * 10_000)
        for seed, density, grid in grid_items:
            for mode in ("stress", "direct"):
                tr = paired_trip(grid, limit=limit, lead=LEAD, move=1, mode=mode)
                meta.append((terrain, f"{w}x{h}", seed, density, mode, grid, tr))
                trips.append(tr)

    cap_meds, ds_meds = _time_paired_trips(trips, rounds=rounds, general=False)

    tasks = []
    horizons = tuple(h for h in SELECTOR_HORIZONS if h <= limit)
    for idx, (terrain, size, seed, density, mode, grid, tr) in enumerate(meta):
        c_seq, d_seq = cap_meds[idx], ds_meds[idx]
        if mode == "stress":
            for k in horizons:
                if tr.closures >= k:
                    tasks.append({
                        "terrain": terrain,
                        "size": size,
                        "seed": seed,
                        "mode": mode,
                        "expected_closures": k,
                        "disconnect_risk": False,
                        "grid": grid,
                        "cap_us": c_seq[k],
                        "dstar_us": d_seq[k],
                    })
        else:
            # In direct mode, pre-departure expected horizon is limit and disconnect_risk=True
            tasks.append({
                "terrain": terrain,
                "size": size,
                "seed": seed,
                "mode": mode,
                "expected_closures": limit,
                "disconnect_risk": True,
                "grid": grid,
                "cap_us": c_seq[-1],
                "dstar_us": d_seq[-1],
            })
    return tasks


def _run_exp_d(
    per_small: int, per_large: int, limit: int, rounds: int, seed_base: int
) -> tuple[dict, list[list]]:
    """Experiment D: Train AutoPlannerSelector on disjoint seeds & evaluate on unseen maps."""
    train_tasks = _build_selector_split(
        per_small, per_large, limit, rounds=max(2, rounds // 2 * 2), seed_offset=seed_base + 500_000
    )
    test_tasks = _build_selector_split(
        per_small, per_large, limit, rounds=rounds, seed_offset=seed_base + 900_000
    )

    train_samples = [
        (
            extract_grid_features(
                t["grid"], t["expected_closures"], disconnect_risk=t["disconnect_risk"]
            ),
            t["cap_us"],
            t["dstar_us"],
        )
        for t in train_tasks
    ]
    min_leaf = max(4, min(16, len(train_samples) // 20))
    learned = AutoPlannerSelector.fit(train_samples, max_depth=3, min_leaf=min_leaf)

    cap_vec = []
    ds_vec = []
    default_vec = []
    learned_vec = []
    oracle_vec = []
    overheads = []
    learned_correct = 0
    default_correct = 0
    learned_picks = {"cap0p": 0, "dstar": 0}
    csv_rows = []

    for t in test_tasks:
        t0 = perf_counter_ns()
        feats = extract_grid_features(
            t["grid"], t["expected_closures"], disconnect_risk=t["disconnect_risk"]
        )
        pred_learned = learned.choose(feats)
        overhead_us = (perf_counter_ns() - t0) / 1000.0
        pred_default = STAGE10_RULE.choose(feats)

        c_us, d_us = t["cap_us"], t["dstar_us"]
        opt_choice = "dstar" if d_us < c_us else "cap0p"
        opt_us = min(c_us, d_us)
        # Include measured pre-departure selector overhead honestly in both selectors!
        def_us = (d_us if pred_default == "dstar" else c_us) + overhead_us
        lrn_us = (d_us if pred_learned == "dstar" else c_us) + overhead_us

        if pred_learned == opt_choice:
            learned_correct += 1
        if pred_default == opt_choice:
            default_correct += 1
        learned_picks[pred_learned] += 1

        cap_vec.append(c_us)
        ds_vec.append(d_us)
        default_vec.append(round(def_us, 3))
        learned_vec.append(round(lrn_us, 3))
        oracle_vec.append(opt_us)
        overheads.append(overhead_us)

        csv_rows.append([
            t["terrain"], t["size"], t["seed"], t["mode"], t["expected_closures"],
            int(t["disconnect_risk"]), c_us, d_us, round(overhead_us, 3),
            pred_default, round(def_us, 3), pred_learned, round(lrn_us, 3),
            opt_choice, opt_us,
        ])

    n_test = len(test_tasks)
    tot_cap = sum(cap_vec)
    tot_ds = sum(ds_vec)
    tot_def = sum(default_vec)
    tot_lrn = sum(learned_vec)
    tot_orc = sum(oracle_vec)

    best_single = min(tot_cap, tot_ds)
    best_single_regret = best_single - tot_orc
    learned_regret = tot_lrn - tot_orc
    regret_capture_pct = (
        round(100.0 * (1.0 - learned_regret / best_single_regret), 1)
        if best_single_regret > 0
        else 100.0
    )

    summary = {
        "train_tasks": len(train_tasks),
        "test_tasks": n_test,
        "mean_selector_overhead_us": round(sum(overheads) / n_test, 2),
        "median_selector_overhead_us": round(median(overheads), 2),
        "learned_tree": learned.to_dict(),
        "learned_picks": learned_picks,
        "learned_accuracy_pct": round(100.0 * learned_correct / n_test, 1),
        "default_accuracy_pct": round(100.0 * default_correct / n_test, 1),
        "totals_ms": {
            "always_cap0p": round(tot_cap / 1000.0, 2),
            "always_dstar": round(tot_ds / 1000.0, 2),
            "default_rule": round(tot_def / 1000.0, 2),
            "learned_auto": round(tot_lrn / 1000.0, 2),
            "oracle": round(tot_orc / 1000.0, 2),
        },
        "regret_ms": {
            "always_cap0p": round((tot_cap - tot_orc) / 1000.0, 2),
            "always_dstar": round((tot_ds - tot_orc) / 1000.0, 2),
            "default_rule": round((tot_def - tot_orc) / 1000.0, 2),
            "learned_auto": round(learned_regret / 1000.0, 2),
        },
        "regret_reduction_vs_best_single_pct": regret_capture_pct,
        "vs_always_cap0p": asdict(paired_comparison(cap_vec, learned_vec)),
        "vs_always_dstar": asdict(paired_comparison(ds_vec, learned_vec)),
        "vs_default_rule": asdict(paired_comparison(default_vec, learned_vec)),
    }
    return summary, csv_rows


def run_study(
    folder: Path,
    *,
    fast: bool = False,
    per_cell: int = 20,
    large_per_cell: int = 12,
    cluster_per_cell: int = 12,
    selector_small: int = 10,
    selector_large: int = 6,
    limit: int = 16,
    rounds: int = 4,
    seed_base: int = 8_000_001,
    check: bool = False,
) -> dict:
    summary_path = folder / "study_summary.json"
    if check:
        saved = json.loads(summary_path.read_bytes())
        metrics = summarize(folder, saved)
        replay = runpy.run_path(str(Path(__file__).with_name("replay_environments.py")))["replay"]
        replay(folder, sample=True)
        print(f"Checked CSV hashes, summary values and a sample of A-C trips. "
              f"Selector test maps: {metrics['selector']['maps']}. Timings were not rerun.")
        return saved

    if fast:
        per_cell = 2
        large_per_cell = 1
        cluster_per_cell = 2
        selector_small = 2
        selector_large = 1
        limit = 6
        rounds = 2

    if any(type(n) is not int or n < 1 for n in (
        per_cell, large_per_cell, cluster_per_cell, selector_small, selector_large, limit
    )):
        raise ValueError("All sample counts and the closure limit must be positive integers")
    if type(rounds) is not int or rounds < 2 or rounds % 2:
        raise ValueError("Timing requires an even number of rounds of at least two")
    folder.mkdir(parents=True, exist_ok=True)
    if summary_path.exists() or any(folder.glob("exp_*.csv")):
        raise FileExistsError("Study results already exist. Choose a new folder or use --check.")
    t_start = perf_counter_ns()

    print("[Exp A] Cross-terrain repeated closures (4 terrains x 3 sizes, direct & stress)...", flush=True)
    exp_a, rows_a, small_med_scaling = _run_exp_a(per_cell, limit, rounds, seed_base)
    path_a = folder / "exp_a_terrains.csv"
    _save_csv(
        path_a,
        [
            "terrain", "size", "area", "seed", "density", "mode", "closures", "stop",
            "cap_init_us", "dstar_init_us", "cap_total_us", "dstar_total_us",
            "cap_before_disc_us", "dstar_before_disc_us",
            "cap_nodes_init", "dstar_nodes_init", "cap_nodes_replan", "dstar_nodes_replan",
        ],
        rows_a,
    )

    print("[Exp B] Large-scale scaling up to 201x129 and 256x256 structured layouts...", flush=True)
    exp_b, rows_b = _run_exp_b(large_per_cell, limit, rounds, seed_base, small_med_scaling)
    path_b = folder / "exp_b_scaling.csv"
    _save_csv(
        path_b,
        [
            "terrain", "size", "area", "seed", "closures", "stop",
            "cap_init_us", "dstar_init_us", "cap_replan_us", "dstar_replan_us",
            "cap_total_us", "dstar_total_us",
            "cap_nodes_init", "dstar_nodes_init", "cap_nodes_replan", "dstar_nodes_replan",
        ],
        rows_b,
    )

    print("[Exp C] Multi-cell cluster closures (bar3/box2x2) & 8-connected octile motion...", flush=True)
    exp_c, rows_c = _run_exp_c(cluster_per_cell, limit, rounds, seed_base)
    path_c = folder / "exp_c_general.csv"
    _save_csv(
        path_c,
        [
            "terrain", "size", "seed", "regime", "diagonal", "cluster", "closures", "stop",
            "cap_init_us", "dstar_init_us", "cap_total_us", "dstar_total_us",
            "cap_nodes_init", "dstar_nodes_init", "cap_nodes_replan", "dstar_nodes_replan",
        ],
        rows_c,
    )

    print("[Exp D] Disjoint train & held-out unseen validation of AutoPlannerSelector...", flush=True)
    exp_d, rows_d = _run_exp_d(selector_small, selector_large, limit, rounds, seed_base)
    path_d = folder / "exp_d_selector.csv"
    _save_csv(
        path_d,
        [
            "terrain", "size", "seed", "mode", "expected_closures", "disconnect_risk",
            "cap_us", "dstar_us", "selector_overhead_us",
            "default_choice", "default_us", "learned_choice", "learned_us",
            "oracle_choice", "oracle_us",
        ],
        rows_d,
    )

    elapsed_s = round((perf_counter_ns() - t_start) / 1e9, 2)
    summary = {
        "version": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
        "processor": platform.processor(),
        "clock": "perf_counter_ns",
        "elapsed_seconds": elapsed_s,
        "config": {
            "fast": fast,
            "per_cell": per_cell,
            "large_per_cell": large_per_cell,
            "cluster_per_cell": cluster_per_cell,
            "selector_small": selector_small,
            "selector_large": selector_large,
            "limit": limit,
            "rounds": rounds,
            "seed_base": seed_base,
            "lead": LEAD,
        },
        "files_sha256": {
            path_a.name: _sha256(path_a),
            path_b.name: _sha256(path_b),
            path_c.name: _sha256(path_c),
            path_d.name: _sha256(path_d),
        },
        "exp_a": exp_a,
        "exp_b": exp_b,
        "exp_c": exp_c,
        "exp_d": exp_d,
    }
    summary_path.write_bytes(_encode(summary))
    print(f"Completed Stage 11 study in {elapsed_s:.2f}s -> {summary_path}")
    print("Exp D totals (ms):", exp_d["totals_ms"])
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Output directory for JSON and CSV study files")
    parser.add_argument("--fast", action="store_true", help="Run a small installation check")
    parser.add_argument("--per-cell", type=int, default=20)
    parser.add_argument("--large-per-cell", type=int, default=12)
    parser.add_argument("--cluster-per-cell", type=int, default=12)
    parser.add_argument("--selector-small", type=int, default=10)
    parser.add_argument("--selector-large", type=int, default=6)
    parser.add_argument("--limit", type=int, default=16)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--seed-base", type=int, default=8_000_001)
    parser.add_argument("--check", action="store_true", help="Check CSV hashes and summaries, replay a sample of A-C")
    args = parser.parse_args()
    run_study(**vars(args))


if __name__ == "__main__":
    main()
