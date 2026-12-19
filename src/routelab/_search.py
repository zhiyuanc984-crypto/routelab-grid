"""Standalone bypass selector and A* replanner for a single new obstacle.

Inputs use a flat row-major occupancy array and an initially shortest, simple
four-neighbour path. Exactly one newly blocked path cell must be at index b.
The moved prefix is never edited. No sibling modules or benchmark data needed.
"""

from heapq import heappop, heappush


def window(width, height, start, join):
    """Inclusive bounds of the patch search."""
    y0, x0 = divmod(start, width)
    y1, x1 = divmod(join, width)
    return (max(0, min(x0, x1) - 2), max(0, min(y0, y1) - 2),
            min(width - 1, max(x0, x1) + 2), min(height - 1, max(y0, y1) + 2))


def choose(grid, width, path, b, lead):
    """Choose from geometry and at most six occupancy probes, before searching."""
    if width < 1 or not len(grid) or len(grid) % width or not 1 <= lead <= b < len(path) - 1:
        raise ValueError("Invalid grid dimensions or alert position")
    probes = 0

    def result(reason, via=None):
        return dict(local=via is not None, reason=reason, probes=probes, via=via or [])

    if b + 1 == len(path) - 1:
        return result("goal")
    start, before, middle, join = path[b - lead], path[b - 1], path[b], path[b + 1]
    left, top, right, bottom = window(width, len(grid) // width, start, join)

    def inside(x, y):
        return left <= x <= right and top <= y <= bottom

    if any(not inside(u % width, u // width) for u in path[b - lead:b]):
        return result("outside")
    ay, ax = divmod(before, width)
    by, bx = divmod(middle, width)
    cy, cx = divmod(join, width)
    if ay != cy and ax != cx:
        reason = "turn"
        choices = [[(ax + cx - bx, ay + cy - by)]]
    elif ay == cy:
        reason = "side"
        choices = [[(x, ay + offset) for x in (ax, bx, cx)] for offset in (-1, 1)]
    else:
        reason = "side"
        choices = [[(ax + offset, y) for y in (ay, by, cy)] for offset in (-1, 1)]
    for candidate in choices:
        # Reject the entire candidate on geometry before reading any cell.
        if not all(inside(x, y) for x, y in candidate):
            continue
        via = [y * width + x for x, y in candidate]
        for cell in via:
            probes += 1
            if grid[cell]:
                break
        else:
            return result(reason, via)
    return result("blocked")


def search(grid, width, start, target, box=None):
    """A* with priority (g+h, h, index). Count unique pops per invocation."""
    left, top, right, bottom = box or (0, 0, width - 1, len(grid) // width - 1)
    gy, gx = divmod(target, width)
    h0 = abs(start % width - gx) + abs(start // width - gy)
    heap = [(h0, h0, start)]
    best, prev, closed = {start: 0}, {}, set()
    while heap:
        f, h, cell = heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        if cell == target:
            path = [cell]
            while path[-1] != start:
                path.append(prev[path[-1]])
            return path[::-1], len(closed)
        row, col = divmod(cell, width)
        cost = f - h + 1
        for x, y in ((col - 1, row), (col + 1, row), (col, row - 1), (col, row + 1)):
            if left <= x <= right and top <= y <= bottom:
                nxt = y * width + x
                if cost < best.get(nxt, len(grid)) and not grid[nxt]:
                    best[nxt], prev[nxt] = cost, cell
                    estimate = abs(x - gx) + abs(y - gy)
                    heappush(heap, (cost + estimate, estimate, nxt))
    return [], len(closed)


def erase_loops(path):
    """Follow the last exit from each cell, equivalent to chronological erasure."""
    last = {cell: i for i, cell in enumerate(path)}
    clean = []
    i = 0
    while i < len(path):
        clean.append(path[i])
        i = last[path[i]] + 1
    return clean
