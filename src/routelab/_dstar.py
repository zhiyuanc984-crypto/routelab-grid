"""Pure-Python D* Lite (Koenig & Likhachev, 2002) for paired grid closures.

DStarLitePlanner snapshots the initial search for independent paired alerts.
DStarTrip carries its search and permanent closures forward within one journey.
"""
from __future__ import annotations

from heapq import heappop, heappush

from .bench import Alert, Plan
from .maps import Grid

INF = 10**9


def _neighbors(cell: int, width: int, size: int):
    x = cell % width
    if x > 0:
        yield cell - 1
    if x + 1 < width:
        yield cell + 1
    if cell >= width:
        yield cell - width
    if cell + width < size:
        yield cell + width


class _DStarCore:
    """Shared reverse search, edge repair and path extraction."""

    def __init__(self, grid: Grid) -> None:
        if not isinstance(grid, Grid):
            raise ValueError(f"{type(self).__name__} requires a Grid instance")
        self._width = grid.width
        self._size = grid.width * grid.height
        self._walls = list(grid.walls)
        self._start = grid.start
        self._goal = grid.goal

        g = [INF] * self._size
        rhs = [INF] * self._size
        rhs[self._goal] = 0
        gx, gy = self._goal % self._width, self._goal // self._width
        sx0, sy0 = self._start % self._width, self._start // self._width
        h_goal = abs(gx - sx0) + abs(gy - sy0)

        active: dict[int, tuple[int, int]] = {self._goal: (h_goal, 0)}
        heap: list[tuple[int, int, int]] = [(h_goal, 0, self._goal)]

        pops, refreshes = self._compute(
            self._walls, g, rhs, heap, active, self._start, 0
        )
        self.init_nodes = pops
        self.init_refreshes = refreshes
        self.last_refreshes = 0

        self._g = g
        self._rhs = rhs
        self._heap = heap
        self._active = active

    def _compute(
        self,
        walls: list[bool],
        g: list[int],
        rhs: list[int],
        heap: list[tuple[int, int, int]],
        active: dict[int, tuple[int, int]],
        s_start: int,
        km: int,
        changed: tuple[int, ...] = (),
    ) -> tuple[int, int]:
        w = self._width
        size = self._size
        goal = self._goal
        sx, sy = s_start % w, s_start // w

        def calc_key(u: int) -> tuple[int, int]:
            m = g[u] if g[u] <= rhs[u] else rhs[u]
            if m >= INF:
                return (INF, INF)
            h = abs(u % w - sx) + abs(u // w - sy)
            return (m + h + km, m)

        def update_vertex(u: int) -> None:
            if g[u] != rhs[u]:
                key = calc_key(u)
                active[u] = key
                heappush(heap, (key[0], key[1], u))
            elif u in active:
                del active[u]

        def min_rhs(s: int) -> int:
            best = INF
            for nxt in _neighbors(s, w, size):
                if not walls[nxt] and g[nxt] + 1 < best:
                    best = g[nxt] + 1
            return best

        def top():
            while heap:
                k1, k2, u = heap[0]
                if active.get(u) == (k1, k2):
                    return (k1, k2), u
                heappop(heap)
            return (INF, INF), -1

        affected_neighbors: set[int] = set()
        for cell in changed:
            if walls[cell]:
                g[cell] = INF
                rhs[cell] = INF
                active.pop(cell, None)
                for nb in _neighbors(cell, w, size):
                    if not walls[nb]:
                        affected_neighbors.add(nb)
            else:
                if cell != goal:
                    rhs[cell] = min_rhs(cell)
                update_vertex(cell)
                for nb in _neighbors(cell, w, size):
                    if not walls[nb]:
                        affected_neighbors.add(nb)

        for nb in affected_neighbors:
            if nb != goal:
                rhs[nb] = min_rhs(nb)
            update_vertex(nb)

        expansions = 0
        refreshes = 0

        while True:
            top_key, u = top()
            if u == -1:
                break
            start_key = calc_key(s_start)
            if not (top_key < start_key or rhs[s_start] != g[s_start]):
                break

            k_new = calc_key(u)
            if top_key < k_new:
                refreshes += 1
                active[u] = k_new
                heappush(heap, (k_new[0], k_new[1], u))
            elif g[u] > rhs[u]:
                expansions += 1
                g[u] = rhs[u]
                heappop(heap)
                active.pop(u, None)
                cand = g[u] + 1
                for pred in _neighbors(u, w, size):
                    if not walls[pred]:
                        if pred != goal and cand < rhs[pred]:
                            rhs[pred] = cand
                        update_vertex(pred)
            else:
                expansions += 1
                g_old = g[u]
                g[u] = INF
                for pred in _neighbors(u, w, size):
                    if not walls[pred]:
                        if pred != goal and rhs[pred] == g_old + 1:
                            rhs[pred] = min_rhs(pred)
                        update_vertex(pred)
                if u != goal and rhs[u] == g_old + 1:
                    rhs[u] = min_rhs(u)
                update_vertex(u)

        return expansions, refreshes

    def _route(self, walls: list[bool], g: list[int], s_curr: int, expansions: int) -> Plan:
        w, size, goal = self._width, self._size, self._goal
        if g[s_curr] >= INF:
            return Plan((), expansions)

        route = [s_curr]
        cur = s_curr
        gx, gy = goal % w, goal // w
        while cur != goal:
            best_nxt = -1
            best_val = g[cur] - 1
            best_h = INF
            for nxt in _neighbors(cur, w, size):
                if not walls[nxt] and g[nxt] <= best_val:
                    nh = abs(nxt % w - gx) + abs(nxt // w - gy)
                    if g[nxt] < best_val or nh < best_h:
                        best_val = g[nxt]
                        best_nxt = nxt
                        best_h = nh
            if best_nxt == -1:
                raise RuntimeError("D* Lite failed to extract a consistent path")
            route.append(best_nxt)
            cur = best_nxt

        return Plan(tuple(route), expansions)


class DStarLitePlanner(_DStarCore):
    """Callable planner compatible with routelab.benchmark(..., custom=...)."""

    def __init__(self, grid: Grid) -> None:
        super().__init__(grid)
        self._walls0 = grid.walls
        self._diff_cache: tuple[tuple[bool, ...], tuple[int, ...]] | None = None

    def _changed_cells(self, event: Alert) -> tuple[int, ...]:
        cache = self._diff_cache
        if cache is not None and cache[0] is event.walls:
            b = event.blocked_cell
            if len(cache[1]) == 1 and cache[1][0] == b and event.walls[b]:
                return cache[1]
        b_cell = event.blocked_cell
        w0 = self._walls0
        ew = event.walls
        if (
            0 <= b_cell < self._size
            and not w0[b_cell]
            and ew[b_cell]
            and ew[:b_cell] == w0[:b_cell]
            and ew[b_cell + 1:] == w0[b_cell + 1:]
        ):
            changed = (b_cell,)
        else:
            changed = tuple(i for i in range(self._size) if w0[i] != ew[i])
        self._diff_cache = (ew, changed)
        return changed

    def __call__(self, event: Alert) -> Plan:
        if (
            not isinstance(event, Alert)
            or event.width != self._width
            or len(event.walls) != self._size
            or event.goal != self._goal
        ):
            raise ValueError("Alert dimensions or goal do not match the D* Lite Grid")

        walls = self._walls.copy()
        g = self._g.copy()
        rhs = self._rhs.copy()
        heap = self._heap.copy()
        active = self._active.copy()

        s_curr = event.start
        w = self._width
        sx, sy = s_curr % w, s_curr // w
        km = abs(self._start % w - sx) + abs(self._start // w - sy)

        changed = self._changed_cells(event)
        for cell in changed:
            walls[cell] = event.walls[cell]

        expansions, self.last_refreshes = self._compute(
            walls, g, rhs, heap, active, s_curr, km, changed
        )
        return self._route(walls, g, s_curr, expansions)


class DStarTrip(_DStarCore):
    """A mutable D* Lite search for one trip with permanent cell closures."""

    def __init__(self, grid: Grid) -> None:
        super().__init__(grid)
        self._km = 0
        self._updated = False

    def initial_plan(self) -> Plan:
        """Extract the original path and report setup expansions before any update."""
        if self._updated:
            raise ValueError("Initial plan is only available before the first update")
        return self._route(self._walls, self._g, self._start, self.init_nodes)

    def advance(self, start: int, blocked: int) -> Plan:
        """Persist one closure and return the route and this update's expansions."""
        for label, cell in (("start", start), ("blocked", blocked)):
            if type(cell) is not int or not 0 <= cell < self._size:
                raise ValueError(f"{label} must be an integer cell within the grid")
            if self._walls[cell]:
                raise ValueError(f"{label} is already blocked")
        if blocked in (start, self._goal):
            raise ValueError("A closure cannot cover the current position or goal")

        py, px = divmod(self._start, self._width)
        y, x = divmod(start, self._width)
        self._km += abs(x - px) + abs(y - py)
        self._start = start
        self._walls[blocked] = True
        self._updated = True
        expansions, self.last_refreshes = self._compute(
            self._walls, self._g, self._rhs, self._heap, self._active,
            self._start, self._km, (blocked,),
        )
        return self._route(self._walls, self._g, self._start, expansions)


def dstar_planner(grid: Grid) -> DStarLitePlanner:
    """Construct a stateful incremental D* Lite planner for a Grid."""
    return DStarLitePlanner(grid)
