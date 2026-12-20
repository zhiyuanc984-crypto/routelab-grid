"""Create a paired single-closure benchmark and export event-level results."""
from __future__ import annotations

import csv
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Callable, Iterable, Mapping

from . import _model, _search
from .maps import Grid

POLICIES = ("global", "local", "rule", "ml", "hybrid")


@dataclass(frozen=True)
class Alert:
    """Updated occupancy and the original route. All indices use row-major order."""

    walls: tuple[bool, ...]
    width: int
    path: tuple[int, ...]
    block: int
    lead: int

    @property
    def start(self) -> int:
        return self.path[self.block - self.lead]

    @property
    def goal(self) -> int:
        return self.path[-1]

    @property
    def blocked_cell(self) -> int:
        return self.path[self.block]


@dataclass(frozen=True)
class Plan:
    """A complete answer from a planner, excluding benchmark-only measurements."""

    route: tuple[int, ...]
    nodes: int
    local: bool = False
    fallback: bool = False
    probes: int = 0
    model_calls: int = 0
    over_budget: bool = False


@dataclass(frozen=True)
class Result:
    """Single strategy, event and lead. Missing distances indicate no route."""

    case: str
    lead: int
    block: int
    policy: str
    local: bool
    reachable: bool
    fallback: bool
    nodes: int
    steps: int | None
    extra: int | None
    probes: int
    model_calls: int
    route: tuple[int, ...]
    width: int
    height: int
    alert_cell: int
    blocked_cell: int
    goal: int
    over_budget: bool


Planner = Callable[[Alert], Plan]


def alerts(grid: Grid, *, leads: Iterable[int] = (1,), block: int | None = None) -> tuple[Alert, ...]:
    """Plan once on the original grid. Then close one internal route cell."""
    distances = tuple(leads)
    if not distances or any(type(d) is not int or d < 1 for d in distances):
        raise ValueError("Provide at least one positive integer lead")
    if len(set(distances)) != len(distances):
        raise ValueError("Duplicate lead distances would count an event twice")
    original, _ = _search.search(grid.walls, grid.width, grid.start, grid.goal)
    if not original:
        raise ValueError("No original path from S to G before the closure")
    if len(original) < 3:
        raise ValueError("The original path needs at least two steps")
    b = (len(original)-1)//2 if block is None else block
    if type(b) is not int or not 1 <= b < len(original)-1:
        raise ValueError(f"Block index must be between 1 and {len(original)-2}")
    if max(distances) > b:
        raise ValueError(f"Lead cannot exceed the block index ({b})")
    cells = list(grid.walls)
    cells[original[b]] = True
    walls, path = tuple(cells), tuple(original)
    return tuple(Alert(walls, grid.width, path, b, d) for d in distances)


def repair(event: Alert, *, local: bool, probes: int = 0, model_calls: int = 0) -> Plan:
    """Run the selected search. Count both searches if bounded repair fails."""
    grid, w, s = event.walls, event.width, event.start
    after = event.block + 1
    effort = 0
    if local:
        join = event.path[after]
        box = _search.window(w, len(grid)//w, s, join)
        patch, effort = _search.search(grid, w, s, join, box)
        if patch:
            route = _search.erase_loops(patch + list(event.path[after+1:]))
            return Plan(tuple(route), effort, True, False, probes, model_calls)
    route, nodes = _search.search(grid, w, s, event.goal)
    return Plan(tuple(route), effort+nodes, local, local, probes, model_calls)


def solve(event: Alert, policy: str) -> Plan:
    """Run one built-in planner without computing comparison strategies."""
    if policy not in POLICIES:
        raise ValueError(f"Unknown policy {policy!r}")
    if policy in ("global", "local"):
        return repair(event, local=policy == "local")
    args = (event.walls, event.width, event.path, event.block, event.lead)
    probes = 0
    if policy in ("rule", "hybrid"):
        rule = _search.choose(*args)
        probes = rule["probes"]
        if policy == "rule" or rule["local"]:
            return repair(event, local=rule["local"], probes=probes)
    model = _model.read_model()
    features, checked = _model.observe(*args)
    local = _model.score(model, features) >= model["threshold"]
    return repair(event, local=local, probes=probes+len(checked), model_calls=1)


def limited(event: Alert, *, max_extra: int = 0, base: str = "hybrid",
            prune: bool = False) -> Plan:
    """Keep a repaired route only if its length meets a sufficient bound.

    The original shortest suffix lower-bounds the new optimum after adding
    one wall. No comparison route is computed unless the candidate exceeds
    this conservative limit. When prune=True, rechecks absorb on the unblocked
    original suffix and terminate early once A* lower bounds certify the
    candidate already meets max_extra.
    """
    if type(max_extra) is not int or max_extra < 0:
        raise ValueError("max_extra must be a non-negative integer")
    if type(prune) is not bool:
        raise ValueError("prune must be True or False")
    candidate = solve(event, base)
    if not candidate.local or candidate.fallback:
        return candidate
    original = len(event.path) - 1 - (event.block - event.lead)
    cand_steps = len(candidate.route) - 1
    if cand_steps <= original + max_extra:
        return candidate
    if prune:
        better, extra_nodes = _search.recheck_suffix(
            event.walls, event.width, event.start, event.path,
            event.block, cand_steps, max_extra,
        )
        if better is None and extra_nodes == 0:
            return candidate
        chosen = candidate.route if better is None else better
        return Plan(chosen, candidate.nodes + extra_nodes, local=True, fallback=True,
                    probes=candidate.probes, model_calls=candidate.model_calls, over_budget=True)
    full = repair(event, local=False)
    return Plan(full.route, candidate.nodes+full.nodes, local=True, fallback=True,
                probes=candidate.probes, model_calls=candidate.model_calls, over_budget=True)


def _check(event: Alert, answer: Plan, optimum: int | None, name: str) -> None:
    if not isinstance(answer, Plan) or not isinstance(answer.route, tuple):
        raise ValueError(f"{name} must return a Plan with a tuple route")
    if (any(type(n) is not int or n < 0 for n in (answer.nodes, answer.probes, answer.model_calls))
            or type(answer.local) is not bool or type(answer.fallback) is not bool
            or type(answer.over_budget) is not bool or (answer.over_budget and not answer.fallback)
            or (answer.fallback and not answer.local)):
        raise ValueError(f"{name} supplied invalid metrics")
    route = answer.route
    if bool(route) != (optimum is not None):
        raise ValueError(f"{name} disagrees with reference reachability")
    if not route:
        return
    if route[0] != event.start or route[-1] != event.goal or len(route)-1 < optimum:
        raise ValueError(f"{name} supplied invalid endpoints or distance")
    for i, u in enumerate(route):
        if type(u) is not int or not 0 <= u < len(event.walls) or event.walls[u]:
            raise ValueError(f"{name} crossed a wall or left the grid")
        if i:
            y, x = divmod(u, event.width)
            yy, xx = divmod(route[i-1], event.width)
            if abs(y-yy)+abs(x-xx) != 1:
                raise ValueError(f"{name} made an illegal move")


def benchmark(grid: Grid, *, leads: Iterable[int] = (1,), block: int | None = None,
              policies: Iterable[str] = POLICIES, case: str = "map",
              custom: Mapping[str, Planner] | None = None) -> list[Result]:
    """Run built-ins and named Python callbacks on identical, immutable alerts."""
    names = tuple(policies)
    plugins = dict(custom or {})
    if (not names and not plugins) or any(n not in POLICIES for n in names):
        raise ValueError(f"Select policies from {POLICIES} or provide custom planners")
    if len(set(names)) != len(names):
        raise ValueError("Repeated policy name")
    for name, fn in plugins.items():
        if not isinstance(name, str) or not name.isidentifier() or name in POLICIES or not callable(fn):
            raise ValueError("Supply a callable with a new identifier as its name")
    if not isinstance(case, str) or not case.strip():
        raise ValueError("Provide a non-empty case name")
    out = []
    for event in alerts(grid, leads=leads, block=block):
        answers = {name: solve(event, name) for name in names}
        answers.update((key, fn(event)) for key, fn in plugins.items())
        # Comparison costs are never counted against any selected strategy.
        full = answers.get("global") or solve(event, "global")
        optimum = len(full.route)-1 if full.route else None
        for name, answer in answers.items():
            _check(event, answer, optimum, name)
            steps = len(answer.route)-1 if answer.route else None
            out.append(Result(case, event.lead, event.block, name, answer.local,
                              bool(answer.route), answer.fallback, answer.nodes, steps,
                              None if steps is None else steps-optimum, answer.probes,
                              answer.model_calls, answer.route, grid.width, grid.height,
                              event.start, event.blocked_cell, event.goal, answer.over_budget))
    return out


def write_csv(results: Iterable[Result], path: str | Path, *, force: bool = False) -> None:
    """Save one line per result. Integer flags, space-delimited routes, blank missing steps."""
    names = [f.name for f in fields(Result)]
    with Path(path).open("w" if force else "x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        for result in results:
            row = {name: getattr(result, name) for name in names}
            for key in ("local", "reachable", "fallback", "over_budget"):
                row[key] = int(row[key])
            row["route"] = " ".join(map(str, result.route))
            if row["case"].lstrip().startswith(("=", "+", "-", "@")):
                row["case"] = "'" + row["case"]
            writer.writerow(row)
