"""Matched replay of successive closures along one moving robot's route."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from . import _search
from ._dstar import DStarTrip
from .bench import Alert, Plan, _check, limited
from .maps import Grid


@dataclass(frozen=True, slots=True)
class TripStep:
    """The initial plans (alert=None) or one paired decision after a move."""
    alert: Alert | None
    cap: Plan
    dstar: Plan
    optimum: int | None
    refreshes: int
    dstar_hit: bool | None


@dataclass(frozen=True, slots=True)
class Trip:
    """An audited trajectory. Planner outputs exclude simulation and BFS work."""
    grid: Grid
    mode: str
    steps: tuple[TripStep, ...]
    stop: str

    @property
    def closures(self) -> int:
        return len(self.steps) - 1


def _bfs(walls, width, start, goal):
    """Independent unit-distance reference. Do not consult either planner."""
    if walls[start] or walls[goal]:
        return None
    seen = bytearray(len(walls))
    seen[start] = 1
    queue = deque([(start, 0)])
    while queue:
        u, distance = queue.popleft()
        if u == goal:
            return distance
        x = u % width
        for v in (u-width, u+width, u-1 if x else -1, u+1 if x+1 < width else -1):
            if 0 <= v < len(walls) and not walls[v] and not seen[v]:
                seen[v] = 1
                queue.append((v, distance+1))
    return None


def _initial(grid: Grid) -> Plan:
    path, pops = _search.search(grid.walls, grid.width, grid.start, grid.goal)
    return Plan(tuple(path), pops)


def _verify(walls, width, start, goal, p, best):
    check = Alert(walls, width, (start, goal), 1, 1)
    _check(check, p, best, "trip")
    if p.route and len(p.route)-1 != best:
        raise AssertionError("A planner missed the BFS minimum")


def _closure(walls, width, path, move, lead, mode):
    """Choose the hazard outside both timed planners. Keep unsalvageable stops."""
    maximum = len(path) - move - 2
    if lead > maximum:
        return None
    choices = [lead]
    if mode == "stress":
        choices = sorted(range(1, min(maximum, 2*lead)+1), key=lambda d: (abs(d-lead), d))
    first = None
    for d in choices:
        b = move + d
        updated = list(walls)
        if updated[path[b]]:
            raise AssertionError("Scheduled closure is already blocked")
        updated[path[b]] = True
        best = _bfs(updated, width, path[move], path[-1])
        if first is None or best is not None:
            answer = Alert(tuple(updated), width, path, b, d), best
            if best is not None:
                return answer
            first = answer
    return first


def paired_trip(grid: Grid, *, limit: int = 16, lead: int = 4, move: int = 1,
                mode: str = "direct") -> Trip:
    """Advance on the last cap0p shortest route to keep the two inputs matched."""
    if mode not in ("direct", "stress"):
        raise ValueError("Mode must be direct or stress")
    if any(type(v) is not int or v < 1 for v in (limit, lead, move)):
        raise ValueError("limit, lead and move must be positive integers")
    cap = _initial(grid)
    walls = grid.walls
    best = _bfs(walls, grid.width, grid.start, grid.goal)
    if best is None:
        raise ValueError("No route before the first closure")
    ds = DStarTrip(grid)
    inc = ds.initial_plan()
    for answer in (cap, inc):
        _verify(walls, grid.width, grid.start, grid.goal, answer, best)
    steps = [TripStep(None, cap, inc, best, ds.init_refreshes, None)]
    stop = "limit"
    for _ in range(limit):
        choice = _closure(walls, grid.width, cap.route, move, lead, mode)
        if choice is None:
            stop = "too_short"
            break
        event, best = choice
        hit = event.blocked_cell in inc.route
        walls = event.walls
        cap = limited(event, max_extra=0, prune=True)
        inc = ds.advance(event.start, event.blocked_cell)
        for answer in (cap, inc):
            _verify(walls, grid.width, event.start, grid.goal, answer, best)
        steps.append(TripStep(event, cap, inc, best, ds.last_refreshes, hit))
        if best is None:
            stop = "disconnected"
            break
    return Trip(grid, mode, tuple(steps), stop)
