"""Rebuild Stage 11 trips A–C from their saved map settings and audit each path.

The CSVs store work counts and stopping conditions, not the paths themselves.
This checks the replayed paths against shortest distances, without requiring
the same choice between equally short routes. No timing or file writes.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from heapq import heappop, heappush
import json
from pathlib import Path

from routelab import general_paired_trip, make_grid, paired_trip


FILES = {"exp_a": "exp_a_terrains.csv", "exp_b": "exp_b_scaling.csv",
         "exp_c": "exp_c_general.csv"}


def _octile_cost(walls, width, start, goal):
    """Reverse Dijkstra independent of the planners' neighbor function."""
    height = len(walls) // width
    dist = [float("inf")] * len(walls)
    dist[goal] = 0
    queue = [(0, goal)]
    while queue:
        cost, u = heappop(queue)
        if dist[u] != cost:
            continue
        if u == start:
            return cost
        y, x = divmod(u, width)
        for dy in (-1, 0, 1):
            if not 0 <= y + dy < height or walls[u + dy * width]:
                continue
            for dx in (-1, 0, 1):
                if not 0 <= x + dx < width or walls[u + dx] or not (dx or dy):
                    continue
                v = u + dy * width + dx
                new = cost + (1414 if dx and dy else 1000)
                if not walls[v] and new < dist[v]:
                    dist[v] = new
                    heappush(queue, (new, v))
    return None


def _check_path(path, walls, width, start, goal, diagonal, best):
    if best is None:
        if path:
            raise ValueError("Path returned for disconnected endpoints")
        return
    if not path or path[0] != start or path[-1] != goal:
        raise ValueError("Incorrect path endpoints")
    if any(not 0 <= cell < len(walls) or walls[cell] for cell in path):
        raise ValueError("Path outside free space")
    cost = 0
    for prev, nxt in zip(path, path[1:]):
        y, x = divmod(prev, width)
        row, col = divmod(nxt, width)
        dx, dy = abs(x - col), abs(y - row)
        if dx + dy == 1:
            cost += 1000 if diagonal else 1
        elif diagonal and dx == dy == 1:
            if walls[y * width + col] or walls[row * width + x]:
                raise ValueError("Diagonal crosses a blocked corner")
            cost += 1414
        else:
            raise ValueError("Illegal move")
    if cost != best:
        raise ValueError(f"Route cost {cost} differs from optimum {best}")


def _replay_row(group, row, cfg, hist):
    width, height = map(int, row["size"].split("x"))
    grid = make_grid(row["terrain"], width, height, seed=int(row["seed"]),
                     density=float(row["density"]) if group == "exp_a" else 0.20)
    mode = row["mode"] if group == "exp_a" else "stress"
    args = dict(limit=cfg["limit"], lead=cfg["lead"], move=1, mode=mode)
    general = group == "exp_c"
    diagonal = general and row["diagonal"] == "1"
    if general:
        cluster = row["cluster"]
        expected = ("8conn_" if diagonal else "4conn_") + cluster
        if row["diagonal"] not in ("0", "1") or row["regime"] != expected:
            raise ValueError("Regime does not match motion and cluster")
        trip = general_paired_trip(grid, diagonal=diagonal, cluster=cluster, **args)
    else:
        trip = paired_trip(grid, **args)

    if row["stop"] != trip.stop or int(row["closures"]) != trip.closures:
        raise ValueError("Closure count or stop reason changed")
    for name in ("cap", "dstar"):
        init = getattr(trip.steps[0], name).nodes
        updates = sum(getattr(s, name).nodes for s in trip.steps[1:])
        if int(row[name + "_nodes_init"]) != init or int(row[name + "_nodes_replan"]) != updates:
            raise ValueError(f"{name} search counts changed")

    walls = list(grid.walls)
    start = grid.start
    unreachable = 0
    for k, step in enumerate(trip.steps):
        if k:
            previous = trip.steps[k - 1].cap.route
            start = previous[1]
            e = step if general else step.alert
            blocked = step.blocked if general else (e.blocked_cell,)
            if e.start != start or previous[1 + e.lead] not in blocked:
                raise ValueError("Motion or closure anchor changed")
            for v in blocked:
                if v in (start, grid.goal) or not 0 <= v < len(walls) or walls[v]:
                    raise ValueError("Invalid blocked cell")
                walls[v] = True
            if tuple(walls) != e.walls:
                raise ValueError("Unexpected change in occupancy")
            if general:
                hist.setdefault(row["regime"], Counter())[len(blocked)] += 1

        best = step.optimum_cost if general else step.optimum
        if diagonal and best != _octile_cost(walls, width, start, grid.goal):
            raise ValueError("Independent no-corner-cutting distance differs")
        if best is None:
            if not k or k != trip.closures:
                raise ValueError("Disconnection must end the trip")
            unreachable += 1
        for plan in (step.cap, step.dstar):
            _check_path(plan.route, walls, width, start, grid.goal, diagonal, best)

    if unreachable != int(trip.stop == "disconnected"):
        raise ValueError("Stop reason differs from reachability")
    return trip.closures, unreachable


def replay(folder: Path, sample: bool = False) -> dict:
    """Check all rows or the first row per terrain, size and mode/regime."""
    folder = Path(folder)
    saved = json.loads((folder / "study_summary.json").read_bytes())
    report = {}
    for group, filename in FILES.items():
        strata, seen = set(), set()
        trips = events = failures = 0
        hist = {}
        with (folder / filename).open(encoding="utf-8", newline="") as f:
            for n, row in enumerate(csv.DictReader(f), 2):
                try:
                    stratum = row["terrain"], row["size"], row.get("mode"), row.get("regime")
                    key = stratum, int(row["seed"])
                    if key in seen:
                        raise ValueError("Duplicate trial")
                    seen.add(key)
                    if sample and stratum in strata:
                        continue
                    strata.add(stratum)
                    count, failed = _replay_row(group, row, saved["config"], hist)
                except (AssertionError, IndexError, KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{filename} row {n} (seed {row.get('seed')}): {exc}") from exc
                trips += 1
                events += count
                failures += failed
        group_data = saved[group]
        count_key = "large_maps_total" if group == "exp_b" else "trips_total"
        if not seen or len(seen) != group_data[count_key]:
            raise ValueError(f"Trip count differs for {group}")
        if not sample and events != group_data["events_total"]:
            raise ValueError(f"Event count differs for {group}")
        report[group] = dict(trips=trips, events=events, reachable=events - failures,
                             unreachable=failures)
        if group == "exp_c":
            report[group]["blocked_cells_per_event"] = {
                name: dict(sorted(counts.items())) for name, counts in hist.items()
            }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--sample", action="store_true", help="First trip in each stratum")
    args = parser.parse_args()
    print(json.dumps(replay(args.folder, args.sample), indent=2))
