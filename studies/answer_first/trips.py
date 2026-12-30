"""Make the trips: which cells close, where the robot is, and how long the shortest route is afterwards.

A trip belongs to one planner, its home. The robot follows the routes of that planner and every closure falls on them, so
no planner is measured on routes that suit somebody else. The finished trip is a plain list of events. It is replayed later
with its home planner and with ours, on exactly the same closures.

Distances come from an independent search in this file (C if tools/oracle.c has been compiled, plain Python otherwise).
"""
from __future__ import annotations

import ctypes
from heapq import heappop, heappush
import pathlib

LEAD, LIMIT = 4, 16                # a closure appears about four cells ahead, at most 16 closures in a trip
FAR = 2_000_000_000


def _library():
    path = pathlib.Path(__file__).resolve().parent / "tools" / "liboracle.so"
    try:
        return ctypes.CDLL(str(path)) if path.exists() else None
    except OSError:
        return None


class Reference:
    """Exact distance from every cell to the goal on the current map. Shares no code with the planners."""

    library = _library()

    def __init__(self, walls, width, height, goal, diagonal):
        self.walls, self.width, self.height, self.goal, self.diagonal = bytearray(walls), width, height, goal, diagonal
        self.update()

    def update(self):
        if self.library is not None:
            if not hasattr(self, "table"):
                self.table = (ctypes.c_int32 * (self.width * self.height))()
            self.library.all_distances(bytes(self.walls), self.width, self.height, self.goal, int(self.diagonal), self.table)
        else:
            self.table = self._search()

    def _search(self):
        width, height, walls = self.width, self.height, self.walls
        straight, best, heap = 1000 if self.diagonal else 1, [FAR] * (width * height), [(0, self.goal)]
        best[self.goal] = 0
        while heap:
            d, u = heappop(heap)
            if d > best[u]:
                continue
            y, x = divmod(u, width)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if (dx == 0) == (dy == 0) and not (self.diagonal and dx):
                        continue
                    i, j = x + dx, y + dy
                    if not (0 <= i < width and 0 <= j < height) or walls[j * width + i]:
                        continue
                    if dx and dy and (walls[y * width + i] or walls[j * width + x]):
                        continue
                    e = d + (1414 if dx and dy else straight)
                    if e < best[j * width + i]:
                        best[j * width + i] = e
                        heappush(heap, (e, j * width + i))
        return best

    def length(self, cell):
        return None if self.table[cell] >= FAR else self.table[cell]


def cells_to_close(shape, before, cell, width, height):
    """One cell, a bar of three across the direction of travel, or a square of two by two."""
    x, y = cell % width, cell // width
    if shape == "cell":
        spots = [(x, y)]
    elif shape == "bar":
        along_x = abs(x - before % width) >= abs(y - before // width)
        spots = [(x, y), (x, y - 1), (x, y + 1)] if along_x else [(x, y), (x - 1, y), (x + 1, y)]
    else:
        spots = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
    return [j * width + i for i, j in spots if 0 <= i < width and 0 <= j < height]


def make_trip(planner, board, walls, start, goal, *, rhythm, shape="cell", reopen=0, limit=LIMIT):
    """`planner` is a planner class, or a planner that has found its first route and has no postponed work.

    rhythm "near": a closure after every step. "spread": closures spread evenly over the length of the first route.

    About four cells ahead of the robot the route closes: distances 4, 3, 5, 2, 6, 1, 7 and 8 are tried in this order, and the
    first closure that still leaves a way to the goal is taken. If there is none, nothing closes this time.
    reopen=3: when a fourth place is about to close, the oldest one reopens, half way between two closures (together with the
    closure if the robot only moves one step)."""
    width, height = board.width, board.height
    ref = Reference(walls, width, height, goal, board.diagonal)
    first = ref.length(start)
    if first is None:
        return None
    p = planner
    if isinstance(planner, type):
        p = planner(board, board.pad(start), board.pad(goal))
        p.first()
    route, i, moved, events, turns, shut = [board.unpad(c) for c in p.route()], 0, 0, [], 0, []
    steps = len(route) - 1
    gap = 1 if rhythm == "near" else max(1, (steps - 1) // (limit + 1))

    def react(closed, opened):
        nonlocal route, i, moved
        events.append([moved, route[i], closed, opened, ref.length(route[i])])
        p.finish()
        p.answer(board.pad(route[i]), [board.pad(c) for c in closed], [board.pad(c) for c in opened])
        route, i, moved = [board.unpad(c) for c in p.route()], 0, 0

    while turns < limit:
        opened = shut.pop(0) if reopen and len(shut) >= reopen else []
        half = gap // 2 if opened else 0
        if half:
            i, moved = i + half, moved + half
            if i >= len(route) - 2:
                break
            for c in opened:
                ref.walls[c] = 0
            ref.update()
            react([], opened)
            opened = []
        i, moved = i + gap - half, moved + gap - half
        if i >= len(route) - 2:
            break
        turns += 1
        for c in opened:
            ref.walls[c] = 0
        robot, chosen = route[i], []
        for ahead in sorted(range(1, 2 * LEAD + 1), key=lambda k: (abs(k - LEAD), k)):
            if i + ahead >= len(route) - 1:
                continue
            cell = route[i + ahead]
            cells = [c for c in cells_to_close(shape, route[i + ahead - 1], cell, width, height)
                     if not ref.walls[c] and c not in (robot, goal) and c not in opened]
            if cell not in cells:
                continue
            for c in cells:
                ref.walls[c] = 1
            ref.update()
            if ref.length(robot) is not None:
                chosen = cells
                break
            for c in cells:
                ref.walls[c] = 0
        if chosen:
            react(chosen, opened)
            shut.append(chosen)
        elif opened:
            ref.update()
            react([], opened)
    return dict(first=first, steps=steps, gap=gap, events=events)
