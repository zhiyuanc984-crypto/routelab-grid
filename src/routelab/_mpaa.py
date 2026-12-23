"""Multipath Adaptive A* for one trip with permanent closures.

Hernandez, C., Baier, J. A. & Asin, R. (2014), "Making A* Run Faster than
D*-Lite for Path-Planning in Partially Known Terrain", ICAPS-14, 504-508.

Every search starts at the robot, stores the returned route as successor links
and raises the h-value of each closed cell to f* - g. A later search ends when it
pops a cell whose stored route still has exact h-values all the way to the goal.
Closures only lengthen routes, so the h-values stay consistent and each answer is
a current shortest route. Reopening a cell would break this and is not supported.
"""
from __future__ import annotations

from heapq import heappop, heappush

from .bench import Plan
from .maps import Grid


class MPAATrip:
    """A mutable MPAA* search with the same calls as DStarTrip."""

    def __init__(self, grid: Grid) -> None:
        if not isinstance(grid, Grid):
            raise ValueError("MPAATrip requires a Grid instance")
        self._width = grid.width
        self._size = grid.width * grid.height
        self._walls = list(grid.walls)
        self._goal = grid.goal
        self._h = [-1] * self._size     # -1 stands for the Manhattan distance
        self._next = [-1] * self._size  # successor on a route returned earlier
        self._updated = False
        self._first = self._search(grid.start)
        self.init_nodes = self._first.nodes

    def initial_plan(self) -> Plan:
        """Return the route found before any closure."""
        if self._updated:
            raise ValueError("Initial plan is only available before the first update")
        return self._first

    def advance(self, start: int, blocked: int) -> Plan:
        """Persist one closure and return a shortest route and this call's pops."""
        for label, cell in (("start", start), ("blocked", blocked)):
            if type(cell) is not int or not 0 <= cell < self._size:
                raise ValueError(f"{label} must be an integer cell within the grid")
            if self._walls[cell]:
                raise ValueError(f"{label} is already blocked")
        if blocked in (start, self._goal):
            raise ValueError("A closure cannot cover the current position or goal")
        width, links = self._width, self._next
        self._walls[blocked] = True
        self._updated = True
        links[blocked] = -1
        col = blocked % width
        for cell in (blocked - width, blocked + width,
                     blocked - 1 if col else -1, blocked + 1 if col + 1 < width else -1):
            if 0 <= cell < self._size and links[cell] == blocked:
                links[cell] = -1
        return self._search(start)

    def _search(self, start: int) -> Plan:
        width, size, goal = self._width, self._size, self._goal
        walls, h, links = self._walls, self._h, self._next
        height = size // width
        gy, gx = divmod(goal, width)
        h[goal] = 0
        if h[start] < 0:
            h[start] = abs(start % width - gx) + abs(start // width - gy)
        heap = [(h[start], h[start], start)]
        best, prev = {start: 0}, {}
        closed: dict[int, int] = {}
        while heap:
            f, estimate, cell = heappop(heap)
            if cell in closed:
                continue
            # Follow the stored route while its h-values fall by exactly one step.
            tail, following = cell, links[cell]
            while following >= 0 and h[tail] == h[following] + 1:
                tail, following = following, links[following]
            if tail == goal:
                for done, steps in closed.items():
                    h[done] = f - steps
                return Plan(self._join(start, cell, prev), len(closed) + 1)
            cost = f - estimate
            closed[cell] = cost
            cost += 1
            row, col = divmod(cell, width)
            for x, y in ((col - 1, row), (col + 1, row), (col, row - 1), (col, row + 1)):
                if 0 <= x < width and 0 <= y < height:
                    nxt = y * width + x
                    if cost < best.get(nxt, size) and not walls[nxt]:
                        best[nxt], prev[nxt] = cost, cell
                        estimate = h[nxt]
                        if estimate < 0:
                            estimate = h[nxt] = abs(x - gx) + abs(y - gy)
                        heappush(heap, (cost + estimate, estimate, nxt))
        return Plan((), len(closed))

    def _join(self, start: int, cell: int, prev: dict[int, int]) -> tuple[int, ...]:
        """Store the new links back to the robot, then read the whole route."""
        links = self._next
        while cell != start:
            links[prev[cell]] = cell
            cell = prev[cell]
        route = [start]
        while route[-1] != self._goal:
            route.append(links[route[-1]])
        return tuple(route)
