"""Generalized grid replanning for multi-cell closures and 8-connected octile motion.

Uses exact integer-scaled costs (1000 cardinal, 1414 diagonal; no corner cutting)
so A*, generalized suffix-absorbing Cap0p, D* Lite, and independent Dijkstra
avoid floating-point rounding drift and maintain strict zero-detour optimality.
"""
from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush

from .bench import Plan
from .maps import Grid

INF = 10**12
CARDINAL_4 = 1
CARDINAL_8 = 1000
DIAGONAL_8 = 1414
CLUSTER_SHAPES = ("single", "bar3", "box2x2")


def _step_scale(diagonal: bool) -> int:
    return CARDINAL_8 if diagonal else CARDINAL_4


def _heuristic(u: int, target: int, width: int, diagonal: bool) -> int:
    dx = abs(u % width - target % width)
    dy = abs(u // width - target // width)
    if not diagonal:
        return dx + dy
    if dx >= dy:
        return CARDINAL_8 * dx + (DIAGONAL_8 - CARDINAL_8) * dy
    return CARDINAL_8 * dy + (DIAGONAL_8 - CARDINAL_8) * dx


def _neighbors_weighted(cell: int, walls, width: int, height: int, diagonal: bool):
    """Yield (neighbor_index, edge_cost) obeying no-corner-cutting for diagonals."""
    y, x = divmod(cell, width)
    c_cost = CARDINAL_8 if diagonal else CARDINAL_4
    left_ok = x > 0 and not walls[cell - 1]
    right_ok = x + 1 < width and not walls[cell + 1]
    up_ok = y > 0 and not walls[cell - width]
    down_ok = y + 1 < height and not walls[cell + width]

    if left_ok:
        yield cell - 1, c_cost
    if right_ok:
        yield cell + 1, c_cost
    if up_ok:
        yield cell - width, c_cost
    if down_ok:
        yield cell + width, c_cost

    if diagonal:
        if left_ok and up_ok and not walls[cell - width - 1]:
            yield cell - width - 1, DIAGONAL_8
        if right_ok and up_ok and not walls[cell - width + 1]:
            yield cell - width + 1, DIAGONAL_8
        if left_ok and down_ok and not walls[cell + width - 1]:
            yield cell + width - 1, DIAGONAL_8
        if right_ok and down_ok and not walls[cell + width + 1]:
            yield cell + width + 1, DIAGONAL_8


def _neighbors_all_indices(cell: int, width: int, height: int, diagonal: bool):
    """Yield all in-bounds neighbor indices (4-connected or 8-connected)."""
    y, x = divmod(cell, width)
    if x > 0:
        yield cell - 1
    if x + 1 < width:
        yield cell + 1
    if y > 0:
        yield cell - width
    if y + 1 < height:
        yield cell + width
    if diagonal:
        if x > 0 and y > 0:
            yield cell - width - 1
        if x + 1 < width and y > 0:
            yield cell - width + 1
        if x > 0 and y + 1 < height:
            yield cell + width - 1
        if x + 1 < width and y + 1 < height:
            yield cell + width + 1


def route_cost(route: tuple[int, ...], walls, width: int, diagonal: bool = False) -> int:
    """Validate legality (including no corner cutting) and return exact integer cost."""
    if not route:
        raise ValueError("Route is empty")
    height = len(walls) // width
    total = 0
    for i, u in enumerate(route):
        if type(u) is not int or not 0 <= u < len(walls) or walls[u]:
            raise ValueError("Route crosses a wall or leaves the grid")
        if i:
            p = route[i - 1]
            py, px = divmod(p, width)
            y, x = divmod(u, width)
            dx, dy = abs(x - px), abs(y - py)
            if dx + dy == 1:
                total += CARDINAL_8 if diagonal else CARDINAL_4
            elif diagonal and dx == 1 and dy == 1:
                if walls[py * width + x] or walls[y * width + px]:
                    raise ValueError("Route cuts a wall corner diagonally")
                total += DIAGONAL_8
            else:
                raise ValueError("Route makes an illegal step")
    return total


def dijkstra_distance(walls, width: int, start: int, goal: int, diagonal: bool = False) -> int | None:
    """Independent exact shortest-path oracle (unit BFS-equivalent or integer octile Dijkstra)."""
    if walls[start] or walls[goal]:
        return None
    height = len(walls) // width
    dist = {start: 0}
    heap = [(0, start)]
    while heap:
        d, u = heappop(heap)
        if d > dist.get(u, INF):
            continue
        if u == goal:
            return d
        for v, w_edge in _neighbors_weighted(u, walls, width, height, diagonal):
            nd = d + w_edge
            if nd < dist.get(v, INF):
                dist[v] = nd
                heappush(heap, (nd, v))
    return None


def search_general(
    walls,
    width: int,
    start: int,
    target: int,
    *,
    diagonal: bool = False,
    box: tuple[int, int, int, int] | None = None,
) -> tuple[list[int], int]:
    """Exact A* for 4-connected or 8-connected no-corner-cutting grids."""
    height = len(walls) // width
    left, top, right, bottom = box or (0, 0, width - 1, height - 1)
    h0 = _heuristic(start, target, width, diagonal)
    heap = [(h0, h0, start)]
    best = {start: 0}
    prev: dict[int, int] = {}
    closed: set[int] = set()

    while heap:
        f, h, cell = heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        if cell == target:
            path = [cell]
            while path[-1] != start:
                path.append(prev[path[-1]])
            path.reverse()
            return path, len(closed)
        g_cur = f - h
        for nxt, w_edge in _neighbors_weighted(cell, walls, width, height, diagonal):
            ny, nx = divmod(nxt, width)
            if left <= nx <= right and top <= ny <= bottom:
                ng = g_cur + w_edge
                if ng < best.get(nxt, INF):
                    best[nxt] = ng
                    prev[nxt] = cell
                    nh = _heuristic(nxt, target, width, diagonal)
                    heappush(heap, (ng + nh, nh, nxt))
    return [], len(closed)


def _erase_loops(path: list[int]) -> list[int]:
    last = {cell: i for i, cell in enumerate(path)}
    clean = []
    i = 0
    while i < len(path):
        clean.append(path[i])
        i = last[path[i]] + 1
    return clean


def _step_valid(u: int, v: int, walls, width: int, diagonal: bool) -> bool:
    if walls[u] or walls[v]:
        return False
    uy, ux = divmod(u, width)
    vy, vx = divmod(v, width)
    dx, dy = abs(vx - ux), abs(vy - uy)
    if dx + dy == 1:
        return True
    if diagonal and dx == 1 and dy == 1:
        return not walls[uy * width + vx] and not walls[vy * width + ux]
    return False


def _suffix_remaining(path: tuple[int, ...], walls, width: int, diagonal: bool) -> tuple[int, dict[int, int], list[int]]:
    """Find the maximal unblocked optimal suffix and exact remaining costs to goal.

    Returns (first_valid_suffix_index, {cell: remaining_cost}, cumulative_rem_by_idx).
    """
    m = len(path) - 1
    rem = [0] * (m + 1)
    for i in range(m - 1, -1, -1):
        uy, ux = divmod(path[i], width)
        vy, vx = divmod(path[i + 1], width)
        step = DIAGONAL_8 if (diagonal and ux != vx and uy != vy) else _step_scale(diagonal)
        rem[i] = rem[i + 1] + step

    last_bad = -1
    for i in range(m):
        if not _step_valid(path[i], path[i + 1], walls, width, diagonal):
            last_bad = i
    if walls[path[m]]:
        return m + 1, {}, rem
    first_good = last_bad + 1
    suffix_map = {path[j]: rem[j] for j in range(first_good, m + 1)}
    return first_good, suffix_map, rem


def general_cap0p(
    walls,
    width: int,
    start: int,
    path: tuple[int, ...],
    start_idx: int,
    *,
    diagonal: bool = False,
) -> Plan:
    """Generalized zero-detour suffix-absorbing Cap0p for multi-cell closures and 8-connected grids.

    Not the same procedure as limited(event, max_extra=0, prune=True), which also
    consults the bundled selector and can answer with a plain full A* search.

    1. Attempts a bounded local patch to rejoin the first unblocked suffix cell.
    2. Certifies optimality immediately if candidate cost equals the pre-closure lower bound.
    3. Otherwise executes branch-and-bound A* absorbing on the entire unblocked suffix.
    """
    height = len(walls) // width
    goal = path[-1]
    first_good, suffix_map, rem = _suffix_remaining(path, walls, width, diagonal)

    # If the closure did not invalidate any remaining step on the current path, keep it!
    if first_good <= start_idx:
        return Plan(path[start_idx:], 0, local=True, fallback=False)

    orig_rem_cost = rem[start_idx]
    effort = 0
    candidate_route: tuple[int, ...] = ()
    candidate_cost = INF

    # 1. Try local patch to rejoin path[first_good] if it is not already the goal
    if first_good < len(path) - 1:
        join = path[first_good]
        sy, sx = divmod(start, width)
        jy, jx = divmod(join, width)
        pad = 3
        box = (
            max(0, min(sx, jx) - pad),
            max(0, min(sy, jy) - pad),
            min(width - 1, max(sx, jx) + pad),
            min(height - 1, max(sy, jy) + pad),
        )
        patch, effort = search_general(walls, width, start, join, diagonal=diagonal, box=box)
        if patch:
            stitched = _erase_loops(patch + list(path[first_good + 1:]))
            candidate_route = tuple(stitched)
            candidate_cost = route_cost(candidate_route, walls, width, diagonal)
            if candidate_cost <= orig_rem_cost:
                return Plan(candidate_route, effort, local=True, fallback=False)

    # 2. If local patch failed or did not apply, run exact suffix-absorbing search (no cap)
    #    If local patch succeeded with candidate_cost > orig_rem_cost, prune strictly below candidate_cost.
    cutoff = candidate_cost
    h0 = _heuristic(start, goal, width, diagonal)
    if h0 >= cutoff:
        return Plan(candidate_route, effort, local=True, fallback=False)

    heap = [(h0, h0, start)]
    best_g = {start: 0}
    prev: dict[int, int] = {}
    closed: set[int] = set()
    best_join = None
    best_join_parent = None
    suffix_index = {path[j]: j for j in range(first_good, len(path))}

    while heap:
        if heap[0][0] >= cutoff:
            break
        f, h, cell = heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        g_cur = f - h
        for nxt, w_edge in _neighbors_weighted(cell, walls, width, height, diagonal):
            ng = g_cur + w_edge
            rem_tail = suffix_map.get(nxt)
            if rem_tail is not None:
                total = ng + rem_tail
                if total < cutoff:
                    cutoff = total
                    best_join = nxt
                    best_join_parent = cell
                continue
            if ng < best_g.get(nxt, INF):
                nh = _heuristic(nxt, goal, width, diagonal)
                nf = ng + nh
                if nf < cutoff:
                    best_g[nxt] = ng
                    prev[nxt] = cell
                    heappush(heap, (nf, nh, nxt))

    total_nodes = effort + len(closed)
    if best_join is None:
        if candidate_route:
            return Plan(candidate_route, total_nodes, local=True, fallback=True, over_budget=True)
        return Plan((), total_nodes, local=bool(effort), fallback=bool(effort))

    prefix = [best_join_parent]
    while prefix[-1] != start:
        prefix.append(prev[prefix[-1]])
    prefix.reverse()
    join_idx = suffix_index[best_join]
    better_route = tuple(prefix) + path[join_idx:]
    return Plan(
        better_route,
        total_nodes,
        local=bool(candidate_route or effort),
        fallback=bool(candidate_route or effort),
        over_budget=bool(candidate_route),
    )


class GeneralDStarTrip:
    """Mutable D* Lite supporting 4/8-connected grids and multi-cell cluster closures."""

    def __init__(self, grid: Grid, *, diagonal: bool = False) -> None:
        if not isinstance(grid, Grid):
            raise ValueError("GeneralDStarTrip requires a Grid instance")
        self._width = grid.width
        self._height = grid.height
        self._size = grid.width * grid.height
        self._diagonal = bool(diagonal)
        self._walls = list(grid.walls)
        self._start = grid.start
        self._goal = grid.goal
        self._km = 0
        self._updated = False

        self._g = [INF] * self._size
        self._rhs = [INF] * self._size
        self._rhs[self._goal] = 0
        h_goal = _heuristic(self._goal, self._start, self._width, self._diagonal)
        self._active: dict[int, tuple[int, int]] = {self._goal: (h_goal, 0)}
        self._heap: list[tuple[int, int, int]] = [(h_goal, 0, self._goal)]

        pops, refreshes = self._compute(())
        self.init_nodes = pops
        self.init_refreshes = refreshes
        self.last_refreshes = 0

    def _compute(self, changed: tuple[int, ...]) -> tuple[int, int]:
        w, h, diag = self._width, self._height, self._diagonal
        walls = self._walls
        g, rhs = self._g, self._rhs
        heap, active = self._heap, self._active
        s_start, goal, km = self._start, self._goal, self._km

        def calc_key(u: int) -> tuple[int, int]:
            m = g[u] if g[u] <= rhs[u] else rhs[u]
            if m >= INF:
                return (INF, INF)
            return (m + _heuristic(u, s_start, w, diag) + km, m)

        def update_vertex(u: int) -> None:
            if g[u] != rhs[u]:
                key = calc_key(u)
                active[u] = key
                heappush(heap, (key[0], key[1], u))
            elif u in active:
                del active[u]

        def min_rhs(s: int) -> int:
            best = INF
            for nxt, w_edge in _neighbors_weighted(s, walls, w, h, diag):
                val = g[nxt] + w_edge
                if val < best:
                    best = val
            return best

        def top():
            while heap:
                k1, k2, u = heap[0]
                if active.get(u) == (k1, k2):
                    return (k1, k2), u
                heappop(heap)
            return (INF, INF), -1

        affected: set[int] = set()
        for cell in changed:
            if walls[cell]:
                g[cell] = INF
                rhs[cell] = INF
                active.pop(cell, None)
                # All 8 neighbors capture both direct edges to cell AND corner-cutting diagonals!
                for nb in _neighbors_all_indices(cell, w, h, diag):
                    if not walls[nb]:
                        affected.add(nb)

        for nb in affected:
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
                gu = g[u]
                for pred, w_edge in _neighbors_weighted(u, walls, w, h, diag):
                    cand = gu + w_edge
                    if pred != goal and cand < rhs[pred]:
                        rhs[pred] = cand
                    update_vertex(pred)
            else:
                expansions += 1
                g_old = g[u]
                g[u] = INF
                for pred, w_edge in _neighbors_weighted(u, walls, w, h, diag):
                    if pred != goal and rhs[pred] == g_old + w_edge:
                        rhs[pred] = min_rhs(pred)
                    update_vertex(pred)
                if u != goal:
                    rhs[u] = min_rhs(u)
                update_vertex(u)

        return expansions, refreshes

    def _extract_route(self, expansions: int) -> Plan:
        w, h, diag = self._width, self._height, self._diagonal
        walls, g, goal = self._walls, self._g, self._goal
        s_curr = self._start
        if g[s_curr] >= INF:
            return Plan((), expansions)

        route = [s_curr]
        cur = s_curr
        while cur != goal:
            best_nxt = -1
            best_total = INF
            best_h = INF
            for nxt, w_edge in _neighbors_weighted(cur, walls, w, h, diag):
                tot = g[nxt] + w_edge
                if tot < best_total:
                    best_total = tot
                    best_nxt = nxt
                    best_h = _heuristic(nxt, goal, w, diag)
                elif tot == best_total:
                    nh = _heuristic(nxt, goal, w, diag)
                    if nh < best_h:
                        best_nxt = nxt
                        best_h = nh
            if best_nxt == -1 or best_total >= INF:
                raise RuntimeError("GeneralDStarTrip failed to extract a consistent path")
            route.append(best_nxt)
            cur = best_nxt
        return Plan(tuple(route), expansions)

    def initial_plan(self) -> Plan:
        if self._updated:
            raise ValueError("Initial plan is only available before the first update")
        return self._extract_route(self.init_nodes)

    def advance(self, start: int, blocked: tuple[int, ...] | int) -> Plan:
        """Persist one or more newly blocked cells and incrementally update D* Lite."""
        cells = (blocked,) if type(blocked) is int else tuple(blocked)
        if not cells:
            raise ValueError("Provide at least one blocked cell index")
        if type(start) is not int or not 0 <= start < self._size or self._walls[start]:
            raise ValueError("start must be a free cell within the grid")
        for c in cells:
            if type(c) is not int or not 0 <= c < self._size or self._walls[c]:
                raise ValueError("Each blocked cell must be a free cell within the grid")
            if c in (start, self._goal):
                raise ValueError("Blocked cluster cannot cover start or goal")

        self._km += _heuristic(self._start, start, self._width, self._diagonal)
        self._start = start
        for c in cells:
            self._walls[c] = True
        self._updated = True
        expansions, self.last_refreshes = self._compute(cells)
        return self._extract_route(expansions)


def cluster_cells(
    walls,
    width: int,
    path: tuple[int, ...],
    block_idx: int,
    start: int,
    goal: int,
    shape: str = "single",
) -> tuple[int, ...]:
    """Build a deterministic newly-blocked obstacle cluster anchored at path[block_idx]."""
    if shape not in CLUSTER_SHAPES:
        raise ValueError(f"Unknown cluster shape {shape!r}. Choose from {CLUSTER_SHAPES}.")
    height = len(walls) // width
    center = path[block_idx]
    cy, cx = divmod(center, width)
    if shape == "single":
        candidates = [(cx, cy)]
    elif shape == "bar3":
        # Perpendicular 3-cell barrier across the direction of motion
        py, px = divmod(path[block_idx - 1], width)
        dx, dy = cx - px, cy - py
        if abs(dx) >= abs(dy):
            candidates = [(cx, cy), (cx, cy - 1), (cx, cy + 1)]
        else:
            candidates = [(cx, cy), (cx - 1, cy), (cx + 1, cy)]
    else:  # box2x2
        candidates = [(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)]

    chosen: list[int] = []
    for x, y in candidates:
        if 0 <= x < width and 0 <= y < height:
            idx = y * width + x
            if idx not in (start, goal) and not walls[idx] and idx not in chosen:
                chosen.append(idx)
    return tuple(chosen)


@dataclass(frozen=True, slots=True)
class GeneralTripStep:
    start: int
    blocked: tuple[int, ...]
    lead: int | None
    walls: tuple[bool, ...]
    prev_path: tuple[int, ...]
    prev_start_idx: int
    cap: Plan
    dstar: Plan
    optimum_cost: int | None
    refreshes: int


@dataclass(frozen=True, slots=True)
class GeneralTrip:
    grid: Grid
    mode: str
    diagonal: bool
    cluster: str
    steps: tuple[GeneralTripStep, ...]
    stop: str

    @property
    def closures(self) -> int:
        return len(self.steps) - 1


def general_paired_trip(
    grid: Grid,
    *,
    limit: int = 16,
    lead: int = 4,
    move: int = 1,
    mode: str = "direct",
    diagonal: bool = False,
    cluster: str = "single",
) -> GeneralTrip:
    """Audited repeated-closure journey supporting multi-cell clusters and 8-connected motion."""
    if mode not in ("direct", "stress"):
        raise ValueError("mode must be 'direct' or 'stress'")
    if cluster not in CLUSTER_SHAPES:
        raise ValueError(f"cluster must be one of {CLUSTER_SHAPES}")
    if any(type(v) is not int or v < 1 for v in (limit, lead, move)):
        raise ValueError("limit, lead, and move must be positive integers")

    walls = grid.walls
    best = dijkstra_distance(walls, grid.width, grid.start, grid.goal, diagonal)
    if best is None:
        raise ValueError("No initial route from S to G")

    init_path, init_pops = search_general(walls, grid.width, grid.start, grid.goal, diagonal=diagonal)
    cap = Plan(tuple(init_path), init_pops)
    ds = GeneralDStarTrip(grid, diagonal=diagonal)
    inc = ds.initial_plan()
    if route_cost(cap.route, walls, grid.width, diagonal) != best:
        raise AssertionError("Initial A* missed exact shortest cost")
    if route_cost(inc.route, walls, grid.width, diagonal) != best:
        raise AssertionError("Initial D* Lite missed exact shortest cost")

    steps = [
        GeneralTripStep(
            grid.start, (), None, walls, cap.route, 0, cap, inc, best, ds.init_refreshes
        )
    ]
    stop = "limit"

    for _ in range(limit):
        cur_path = cap.route
        maximum = len(cur_path) - move - 2
        if lead > maximum:
            stop = "too_short"
            break
        choices = [lead]
        if mode == "stress":
            choices = sorted(range(1, min(maximum, 2 * lead) + 1), key=lambda d: (abs(d - lead), d))

        chosen_data = None
        first_data = None
        start_cell = cur_path[move]
        for d in choices:
            b_idx = move + d
            b_cells = cluster_cells(walls, grid.width, cur_path, b_idx, start_cell, grid.goal, cluster)
            if not b_cells:
                continue
            updated = list(walls)
            for c in b_cells:
                updated[c] = True
            upd_tuple = tuple(updated)
            opt = dijkstra_distance(upd_tuple, grid.width, start_cell, grid.goal, diagonal)
            item = (d, b_cells, upd_tuple, opt)
            if first_data is None:
                first_data = item
            if opt is not None:
                chosen_data = item
                break

        if chosen_data is None:
            chosen_data = first_data
        if chosen_data is None:
            stop = "too_short"
            break

        chosen_lead, b_cells, upd_walls, opt = chosen_data
        walls = upd_walls
        cap = general_cap0p(walls, grid.width, start_cell, cur_path, move, diagonal=diagonal)
        inc = ds.advance(start_cell, b_cells)

        for plan in (cap, inc):
            if opt is None:
                if plan.route:
                    raise AssertionError("Planner returned a route when unreachable")
            else:
                if not plan.route or plan.route[0] != start_cell or plan.route[-1] != grid.goal:
                    raise AssertionError("Planner returned invalid endpoints")
                if route_cost(plan.route, walls, grid.width, diagonal) != opt:
                    raise AssertionError("Planner missed exact Dijkstra optimal cost")

        steps.append(
            GeneralTripStep(
                start_cell, b_cells, chosen_lead, walls, cur_path, move, cap, inc, opt, ds.last_refreshes
            )
        )
        if opt is None:
            stop = "disconnected"
            break

    return GeneralTrip(grid, mode, diagonal, cluster, tuple(steps), stop)
