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


def recheck_suffix(grid, width, start, path, block, candidate_steps, max_extra=0):
    """Pruned branch-and-bound A* recheck with unblocked-suffix absorption.

    Returns (better_route_or_None, extra_pops). When None is returned, no valid
    route strictly shorter than (candidate_steps - max_extra) exists, proving
    the candidate already satisfies the excess-distance bound. When a route is
    returned, it is guaranteed to have the exact post-closure shortest length.

    Stopping on the open part of the old route is the reusable path of
    Path-Adaptive A* (Hernandez, Meseguer, Sun & Koenig, 2009, ICAPS-09). This
    version adds an upper bound from a local patch. It keeps no heuristic values
    between closures, which Path-Adaptive A* and MPAA* do.
    """
    last_idx = len(path) - 1
    goal = path[last_idx]
    height = len(grid) // width
    sy, sx = divmod(start, width)
    gy, gx = divmod(goal, width)
    h0 = abs(sx - gx) + abs(sy - gy)
    threshold = candidate_steps - max_extra
    if h0 >= threshold:
        return None, 0

    orig_steps = last_idx - (block - (path.index(start) if path[0] != start and start in path else 0))
    # Exact pre-closure suffix length from start when start lies at its alert index:
    for idx in range(block - 1, -1, -1):
        if path[idx] == start:
            orig_steps = last_idx - idx
            break
    if grid[path[block]] and (sx == gx or sy == gy) and orig_steps == h0:
        # Unique straight Manhattan segment is blocked; 4-grid parity forces L* >= h0 + 2.
        if candidate_steps <= h0 + 2 + max_extra:
            return None, 0

    if any(grid[path[i]] for i in range(block + 1, last_idx + 1)):
        suffix_rem = {goal: 0}
    else:
        suffix_rem = {path[i]: last_idx - i for i in range(block + 1, last_idx + 1)}

    heap = [(h0, h0, start)]
    best_g = {start: 0}
    prev = {}
    closed = set()
    cutoff = threshold
    best_join = None
    best_join_parent = None

    while heap:
        if heap[0][0] >= cutoff:
            break
        f, h, cell = heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        row, col = divmod(cell, width)
        cost = f - h + 1
        for x, y in ((col - 1, row), (col + 1, row), (col, row - 1), (col, row + 1)):
            if 0 <= x < width and 0 <= y < height:
                nxt = y * width + x
                if grid[nxt]:
                    continue
                rem = suffix_rem.get(nxt)
                if rem is not None:
                    total = cost + rem
                    if total < cutoff:
                        cutoff = total
                        best_join = nxt
                        best_join_parent = cell
                    continue
                if cost < best_g.get(nxt, len(grid)):
                    estimate = abs(x - gx) + abs(y - gy)
                    nf = cost + estimate
                    if nf < cutoff:
                        best_g[nxt] = cost
                        prev[nxt] = cell
                        heappush(heap, (nf, estimate, nxt))

    if best_join is None:
        return None, len(closed)

    prefix = [best_join_parent]
    while prefix[-1] != start:
        prefix.append(prev[prefix[-1]])
    prefix.reverse()
    if best_join == goal and len(suffix_rem) == 1:
        return tuple(prefix) + (goal,), len(closed)
    join_idx = last_idx - suffix_rem[best_join]
    return tuple(prefix) + tuple(path[join_idx:]), len(closed)
