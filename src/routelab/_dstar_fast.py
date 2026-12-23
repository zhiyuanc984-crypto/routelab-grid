"""D* Lite with inlined neighbour loops, for fairer timing comparisons.

Same algorithm and answers as DStarTrip: the optimized version of Koenig, S. &
Likhachev, M. (2002), "D* Lite", AAAI-02, 476-483. Differences are in the code
only. Neighbour loops are inlined, a queued cell is not pushed again with an
unchanged key, and the search uses the published stopping test rhs(start) >
g(start). DStarTrip is kept unchanged so that earlier results can be replayed.
"""
from __future__ import annotations

from heapq import heappop, heappush

from .bench import Plan
from .maps import Grid

INF = 10**9


class FastDStarTrip:
    """A mutable D* Lite search for one trip with permanent cell closures."""

    def __init__(self, grid: Grid) -> None:
        if not isinstance(grid, Grid):
            raise ValueError("FastDStarTrip requires a Grid instance")
        self._width = width = grid.width
        self._size = grid.width * grid.height
        self._walls = list(grid.walls)
        self._start, self._goal = grid.start, grid.goal
        self._km = 0
        self._updated = False
        self._g = [INF] * self._size
        self._rhs = [INF] * self._size
        self._rhs[self._goal] = 0
        key = abs(self._goal % width - self._start % width) + abs(self._goal // width - self._start // width)
        self._heap = [(key, 0, self._goal)]
        self._active = {self._goal: (key, 0)}
        self.init_nodes = self._compute()

    def initial_plan(self) -> Plan:
        """Extract the original path and report setup expansions before any update."""
        if self._updated:
            raise ValueError("Initial plan is only available before the first update")
        return self._route(self.init_nodes)

    def advance(self, start: int, blocked: int) -> Plan:
        """Persist one closure and return the route and this update's expansions."""
        for label, cell in (("start", start), ("blocked", blocked)):
            if type(cell) is not int or not 0 <= cell < self._size:
                raise ValueError(f"{label} must be an integer cell within the grid")
            if self._walls[cell]:
                raise ValueError(f"{label} is already blocked")
        if blocked in (start, self._goal):
            raise ValueError("A closure cannot cover the current position or goal")
        width = self._width
        self._km += abs(start % width - self._start % width) + abs(start // width - self._start // width)
        self._start = start
        self._walls[blocked] = True
        self._updated = True
        before = self._g[blocked]
        self._g[blocked] = self._rhs[blocked] = INF
        self._active.pop(blocked, None)
        for cell in self._around(blocked):
            if not self._walls[cell] and cell != self._goal and self._rhs[cell] == before + 1:
                self._rhs[cell] = self._lookahead(cell)
                self._queue(cell)
        return self._route(self._compute())

    def _around(self, cell: int) -> list[int]:
        width, col = self._width, cell % self._width
        out = []
        if col:
            out.append(cell - 1)
        if col + 1 < width:
            out.append(cell + 1)
        if cell >= width:
            out.append(cell - width)
        if cell + width < self._size:
            out.append(cell + width)
        return out

    def _lookahead(self, cell: int) -> int:
        g, walls, best = self._g, self._walls, INF
        for v in self._around(cell):
            if g[v] + 1 < best and not walls[v]:
                best = g[v] + 1
        return best

    def _queue(self, cell: int) -> None:
        """Insert, refresh or remove a cell according to its consistency."""
        g, rhs = self._g[cell], self._rhs[cell]
        if g != rhs:
            low, width = g if g < rhs else rhs, self._width
            key = (low + abs(cell % width - self._start % width)
                   + abs(cell // width - self._start // width) + self._km, low)
            if self._active.get(cell) != key:
                self._active[cell] = key
                heappush(self._heap, (key[0], key[1], cell))
        else:
            self._active.pop(cell, None)

    def _compute(self) -> int:
        width, size, start, goal, km = self._width, self._size, self._start, self._goal, self._km
        g, rhs, walls, heap, active = self._g, self._rhs, self._walls, self._heap, self._active
        sy, sx = divmod(start, width)
        expansions = 0
        while heap:
            k1, k2, cell = heap[0]
            if active.get(cell) != (k1, k2):
                heappop(heap)
                continue
            old, new = g[start], rhs[start]
            low = old if old < new else new
            limit = low + km if low < INF else INF
            if new <= old and not (k1 < limit or (k1 == limit and k2 < low)):
                break
            old, new = g[cell], rhs[cell]
            low = old if old < new else new
            y, x = divmod(cell, width)
            key = low + abs(x - sx) + abs(y - sy) + km
            heappop(heap)
            if k1 < key or (k1 == key and k2 < low):
                active[cell] = (key, low)
                heappush(heap, (key, low, cell))
                continue
            del active[cell]
            expansions += 1
            if old > new:
                g[cell] = new
                through = new + 1
                for px, py in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= px < width and py >= 0:
                        pred = py * width + px
                        if pred < size and through < rhs[pred] and not walls[pred] and pred != goal:
                            rhs[pred] = through
                            low = g[pred]
                            if low != through:
                                if through < low:
                                    low = through
                                pair = (low + abs(px - sx) + abs(py - sy) + km, low)
                                if active.get(pred) != pair:
                                    active[pred] = pair
                                    heappush(heap, (pair[0], pair[1], pred))
                            else:
                                active.pop(pred, None)
            else:
                g[cell] = INF
                for pred in self._around(cell):
                    if not walls[pred] and pred != goal and rhs[pred] == old + 1:
                        rhs[pred] = self._lookahead(pred)
                        self._queue(pred)
                self._queue(cell)
        return expansions

    def _route(self, expansions: int) -> Plan:
        g, walls, cell = self._g, self._walls, self._start
        left = self._rhs[cell]
        if left >= INF:
            return Plan((), expansions)
        route = [cell]
        while cell != self._goal:
            left -= 1
            cell = next((v for v in self._around(cell) if g[v] == left and not walls[v]), -1)
            if cell < 0:
                raise RuntimeError("D* Lite failed to extract a consistent path")
            route.append(cell)
        return Plan(tuple(route), expansions)
