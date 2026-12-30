"""Shortest-route replanning on grids whose cells close and reopen. One interface for all planners.

    AnswerFirst          keeps the exact distance to the goal for every cell. A change is answered at once from the last
                         finished table, and the table is brought up to date while the robot moves
    GoalTreeFirst        MPGAA*-back (Hernandez, Baier 2017). With closures only this is Tree-AA*-Back (2011)
    MultipathAdaptive    MPGAA* (Hernandez, Asin, Baier 2015). With closures only this is MPAA* (2014)
    DStarExtraLite       Przybylski, Putz 2017
    DStarLite            Koenig, Likhachev 2002, optimized version

and variants: RepairAlways and RepairNever of AnswerFirst, GoalTreeNearest of MPGAA*-back with another tie-breaking.

Every planner returns a shortest route on the current map. All of them share the map code, the table of moves and, except
for D* Lite, the open list. Four directions cost 1 a step. With diagonals a straight step costs 1000 and a diagonal one
1414, and a diagonal step needs both cells beside it to be free, as in routelab.motion.

    planner = AnswerFirst(board, start, goal)
    planner.first()                          find the first route. False if there is none
    planner.answer(robot, closed, opened)    find a shortest route after cells closed or reopened. False if there is none
    planner.route()                          write that route out as a list of cells
    planner.work(deadline)                   postponed work while the robot moves, until time.perf_counter() > deadline

After first() and answer() the route is decided and its next steps are known. Cells are indices of the padded board. Use
board.pad and board.unpad.
"""
from __future__ import annotations

from heapq import heappop, heappush
from time import perf_counter

INF = 1 << 60
CHUNK = 32                        # cells between two looks at the clock during postponed work


class Board:
    """The map with one ring of walls around it, and for every cell one byte that lists the steps allowed from it."""

    def __init__(self, width, height, walls, diagonal=False):
        self.width, self.height, self.diagonal = width, height, bool(diagonal)
        s = self.stride = width + 2
        self.size = s * (height + 2)
        flip = bytes([1]) + bytes(255)                                    # wall 0 becomes free 1
        rows = bytes(walls).translate(flip)
        free = bytearray(self.size)
        for y in range(height):
            free[(y + 1) * s + 1:(y + 1) * s + 1 + width] = rows[y * width:(y + 1) * width]
        self.free = bytes(free)
        unit, corner = (1000, 1414) if diagonal else (1, 0)
        self.near, self.far = (1000, 414) if diagonal else (1, 1)         # lower bound: near * longer side + far * shorter side
        steps = [(-1, unit), (1, unit), (-s, unit), (s, unit)]
        if diagonal:
            steps += [(-s - 1, corner), (-s + 1, corner), (s - 1, corner), (s + 1, corner)]
        self.cost = dict(steps)
        self.bit = {o: 1 << i for i, (o, _) in enumerate(steps)}
        self.moves = [tuple(m for i, m in enumerate(steps) if k >> i & 1) for k in range(1 << len(steps))]
        self.around = tuple(o for o, _ in steps)
        gone = {o: 0 for o in self.around}                                # steps that disappear beside a closed cell
        for o in self.around:
            for p in self.around:
                q = o + p                                                 # the step p taken from the neighbour at o
                if q == 0 or (self.cost[p] == corner and diagonal and self._cuts(o, p)):
                    gone[o] |= self.bit[p]
        self.shut = tuple((o, 255 & ~b) for o, b in gone.items())
        self.mask = self._masks()
        self.x = list(range(s)) * (height + 2)
        self.y = [y for y in range(height + 2) for _ in range(s)]

    def _cuts(self, o, p):
        """Does the diagonal step p, taken from the cell at offset o, pass the corner of the cell at offset 0?"""
        s = self.stride
        up = -s if p < 0 else s
        return o + up == 0 or o + (p - up) == 0

    def _masks(self):
        s, f = self.stride, int.from_bytes(self.free, "little")           # one byte per cell, all cells at once
        w, e, n, t = f & f << 8, f & f >> 8, f & f << 8 * s, f & f >> 8 * s
        m = w | e << 1 | n << 2 | t << 3
        if self.diagonal:
            m |= (w & n & f << 8 * (s + 1)) << 4 | (e & n & f << 8 * (s - 1)) << 5
            m |= (w & t & f >> 8 * (s - 1)) << 6 | (e & t & f >> 8 * (s + 1)) << 7
        return m.to_bytes(self.size, "little")

    def pad(self, c):
        return (c // self.width + 1) * self.stride + c % self.width + 1

    def unpad(self, c):
        return (c // self.stride - 1) * self.width + c % self.stride - 1

    def bound(self, a, b):
        i, j = abs(self.x[a] - self.x[b]), abs(self.y[a] - self.y[b])
        return self.near * i + self.far * j if i > j else self.near * j + self.far * i

    def close(self, free, mask, c):
        free[c] = mask[c] = 0
        for o, keep in self.shut:
            mask[c + o] &= keep

    def open(self, free, mask, c):
        free[c] = 1
        s = self.stride
        for v in (c, *(c + o for o in self.around)):
            if free[v]:
                w, e, n, t = free[v - 1], free[v + 1], free[v - s], free[v + s]
                m = w | e << 1 | n << 2 | t << 3
                if self.diagonal:
                    m |= (w & n & free[v - s - 1]) << 4 | (e & n & free[v - s + 1]) << 5
                    m |= (w & t & free[v + s - 1]) << 6 | (e & t & free[v + s + 1]) << 7
                mask[v] = m


class _Planner:
    """State that every planner has: its own copy of the map and the postponed work."""

    def __init__(self, board, start, goal):
        self.board, self.start, self.goal = board, start, goal
        self.moves = board.moves
        self.free, self.mask = bytearray(board.free), bytearray(board.mask)
        self.expanded = 0                                                 # cells expanded for the last answer
        self.head = []                                                    # the route up to the cell where stored steps take over
        self.later = None                                                 # generator with the postponed work

    def route(self):
        """The whole route. Stored steps lead from the end of the head to the goal."""
        cells = list(self.head)
        if cells:
            step, goal, u = self.next, self.goal, cells[-1]
            while u != goal:
                u = step[u]
                cells.append(u)
        return cells

    def _decide(self, head):
        self.head = head
        return bool(head)

    def _change(self, closed, opened):
        for c in opened:
            self.board.open(self.free, self.mask, c)
        for c in closed:
            self.board.close(self.free, self.mask, c)

    def _ring(self, cells):
        """Free cells beside the given ones, and those of the given ones that are free."""
        free, around = self.free, self.board.around
        return {v for c in cells for v in (c, *(c + o for o in around)) if free[v]}

    def work(self, deadline):
        """Do postponed work until the deadline. True if nothing is left."""
        while self.later is not None:
            if perf_counter() > deadline:
                return False
            self._slice()
        return True

    def _slice(self):
        try:
            next(self.later)
        except StopIteration:
            self.later = None

    def finish(self):
        while self.later is not None:
            self._slice()


class _FromGoal(_Planner):
    """A first search backwards from the goal. dist holds exact distances for the cells marked in known."""

    def __init__(self, board, start, goal):
        super().__init__(board, start, goal)
        self.dist, self.next, self.known = [INF] * board.size, [-1] * board.size, bytearray(board.size)
        self.first_start, self.level = start, 0
        self.complete = False

    def _backward(self, mask):
        """Yields once when the start is reached (or cannot be), then after every CHUNK cells until the whole map is done."""
        dist, nxt, known, moves = self.dist, self.next, self.known, self.moves
        x, y, near, far = self.board.x, self.board.y, self.board.near, self.board.far
        start, goal = self.first_start, self.goal
        sx, sy, n, reached = x[start], y[start], 0, False
        dist[goal] = 0
        f = self.board.bound(goal, start)
        levels, keys = {f: [goal]}, [f]
        self.waiting = levels
        while keys:
            f = self.level = keys[0]
            stack = levels[f]
            while stack:
                u = stack.pop()
                if known[u]:
                    continue
                known[u] = 1
                n += 1
                if u == start:
                    self.expanded, reached = n, True
                    yield
                d = dist[u]
                for o, c in moves[mask[u]]:
                    v, e = u + o, d + c
                    if e < dist[v]:
                        dist[v], nxt[v] = e, u
                        i, j = abs(x[v] - sx), abs(y[v] - sy)
                        k = e + (near * i + far * j if i > j else near * j + far * i)
                        if k == f:
                            stack.append(v)
                        elif k in levels:
                            levels[k].append(v)
                        else:
                            levels[k] = [v]
                            heappush(keys, k)
                if reached and not n % CHUNK:
                    yield
            heappop(keys)
            del levels[f]
        self.complete = True
        if not reached:
            self.expanded = n
            yield


class AnswerFirst(_FromGoal):
    """Answer from the last finished distance table, whatever has changed since. Repair the table while the robot moves.

    repair = "needed"   when the old table has cost more than `patience` expanded cells since the last repair
             "always"   after every change
             "never"    keep the first table"""

    repair, patience = "needed", 1000

    def __init__(self, board, start, goal):
        super().__init__(board, start, goal)
        self.table_free, self.table_mask = bytes(board.free), bytes(board.mask)   # the map that the table belongs to
        self.closed, self.opened = set(), set()                                   # changes that the table does not know yet
        self.broken = None                                                        # cells whose stored next step is gone
        self.debt = 0                                                             # cells expanded since the last repair
        self.spare = None                                                         # second copy of the table, see _write
        self.repairs = 0

    def first(self):
        search = self._backward(self.table_mask)
        next(search)
        self.later = self._background(search)
        return self._decide([self.start] if self.known[self.start] else [])

    # ---- answers -------------------------------------------------------------------------------------------------------

    def answer(self, robot, closed=(), opened=()):
        self._change(closed, opened)
        self.start = robot
        self._compare((*closed, *opened))
        head = self._search(robot)
        self.debt += self.expanded * (1 + len(self.opened))
        if self.later is None and self._due():
            self.later = self._background(None)
        return self._decide(head)

    def _compare(self, cells):
        """Sort cells by what changed between the map of the table and the map as it is now."""
        for c in cells:
            now, then = self.free[c], self.table_free[c]
            (self.closed.add if then and not now else self.closed.discard)(c)
            (self.opened.add if now and not then else self.opened.discard)(c)
            if now:
                self.broken = None                                                # stored steps beside it may work again
            elif self.broken is not None:
                self._mark((c,))

    def _due(self):
        """Is it time to repair the table?"""
        if not (self.closed or self.opened) or self.repair == "never":
            return False
        return self.repair == "always" or self.debt > self.patience

    def _search(self, robot):
        """Find a shortest route from the robot on the current map. Returns its head."""
        dist, complete = self.dist, self.complete
        self.expanded = 0
        if self.broken is None:
            self.broken = set()
            self._mark(self.closed)
        cut = set(self.broken)
        if not complete:                                                          # the table grows until the next answer
            self.broken = None
        level = min((dist[c] for c in cut), default=INF)
        if self.opened or not complete:
            return self._careful(robot, cut, level)
        if dist[robot] == INF:
            return []
        if self._intact(robot, cut, level):
            return [robot]
        return self._detour(robot, self.mask, cut, level)

    def _mark(self, cells):
        """Remember the cells whose stored next step is gone because of closures."""
        dist, nxt, known, mask, bit, complete = self.dist, self.next, self.known, self.mask, self.board.bit, self.complete
        for c in cells:
            if (complete or known[c]) and 0 < dist[c] < INF:
                self.broken.add(c)
            if self.board.diagonal:
                for o in self.board.around:
                    v = c + o
                    if (complete or known[v]) and nxt[v] >= 0 and not mask[v] & bit[nxt[v] - v]:
                        self.broken.add(v)

    def _detour(self, robot, mask, cut, level):
        """A* from the robot. The table is a lower bound, and the first cell with an intact stored route ends the search."""
        dist, nxt, moves = self.dist, self.next, self.moves
        came, stack, levels, keys, f, n = {robot: -1}, [robot], {}, [], 0, 0
        while True:
            while stack:
                u = stack.pop()
                d = dist[u]
                n += 1
                for o, c in moves[mask[u]]:
                    v = u + o
                    if v not in came:
                        k = c + dist[v] - d
                        if k:                                                     # farther than the best cells so far
                            k += f
                            if k in levels:
                                levels[k].append((v, u))
                            else:
                                levels[k] = [(v, u)]
                                heappush(keys, k)
                            continue
                        came[v], t = u, v
                        while t not in cut:
                            if dist[t] <= level:
                                self.expanded = n
                                return self._join(came, v)
                            t = nxt[t]
                        t = v
                        while t not in cut:
                            cut.add(t)
                            t = nxt[t]
                        stack.append(v)
            if not keys:
                self.expanded = n
                return []
            f = heappop(keys)
            for v, u in levels.pop(f):
                if v not in came:
                    came[v], t = u, v
                    while t not in cut:
                        if dist[t] <= level:
                            self.expanded = n
                            return self._join(came, v)
                        t = nxt[t]
                    t = v
                    while t not in cut:
                        cut.add(t)
                        t = nxt[t]
                    stack.append(v)

    def _careful(self, robot, cut, level):
        """The same search while the table alone is no lower bound for the current map.

        The first table may still be growing: a cell without an entry gets the geometric bound, raised by what the search
        behind the table has already ruled out. Cells may have reopened: a route that uses a step which was impossible on the
        map of the table has a last such step, close to a reopened cell o, and follows the old map from there on. So it is
        at least bound(v, o) + gate(o) long. The smaller of the two bounds is consistent, and the search ends at the first
        cell that needs no gate and has an intact stored route."""
        dist, known, mask, moves, bound, complete = self.dist, self.known, self.mask, self.moves, self.board.bound, self.complete
        goal, origin, best = self.goal, self.first_start, self.level

        def old(v):
            return dist[v] if complete or known[v] else max(bound(v, goal), best - bound(v, origin))

        gates = []
        for o in self.opened:
            gate = INF
            for v in self._ring((o,)):
                for q, c in moves[mask[v] & ~self.table_mask[v]]:
                    d = old(v + q)
                    if d < INF:
                        gate = min(gate, c + d - bound(v, o))
            if gate < INF:
                gates.append((gate, o))

        def low(v):
            d = old(v)
            for gate, o in gates:
                if gate < d:
                    d = min(d, gate + bound(v, o))
            return d

        def ends(v):
            return (complete or known[v]) and estimate[v] == dist[v] and self._intact(v, cut, level)

        base = low(robot)
        if base >= INF:
            return []
        came, estimate, stack, levels, keys, f, n = {robot: -1}, {robot: base}, [robot], {}, [], 0, 0
        if ends(robot):
            return [robot]
        while True:
            while stack:
                u = stack.pop()
                d = estimate[u]
                n += 1
                for o, c in moves[mask[u]]:
                    v = u + o
                    if v not in came:
                        if v not in estimate:
                            estimate[v] = low(v)
                        if estimate[v] == INF:                                    # no way to the goal from there
                            continue
                        k = c + estimate[v] - d + f
                        if k == f:
                            came[v] = u
                            if ends(v):
                                self.expanded = n
                                return self._join(came, v)
                            stack.append(v)
                        elif k in levels:
                            levels[k].append((v, u))
                        else:
                            levels[k] = [(v, u)]
                            heappush(keys, k)
            if not keys:
                self.expanded = n
                return []
            f = heappop(keys)
            for v, u in levels.pop(f):
                if v not in came:
                    came[v] = u
                    if ends(v):
                        self.expanded = n
                        return self._join(came, v)
                    stack.append(v)

    def _intact(self, v, cut, level):
        dist, nxt, t = self.dist, self.next, v
        while t not in cut:
            if dist[t] <= level:
                return True
            t = nxt[t]
        t = v
        while t not in cut:
            cut.add(t)
            t = nxt[t]
        return False

    def _join(self, came, v):
        cells = []
        while v >= 0:
            cells.append(v)
            v = came[v]
        cells.reverse()
        return cells

    # ---- work while the robot moves ------------------------------------------------------------------------------------

    def _background(self, search):
        """Finish the first table. Then, whenever a repair is due, bring the table up to date with the map."""
        if search is not None:
            yield from search
        while self._due():
            if self.spare is None:
                dist = list(self.dist)
                yield
                self.spare = dist, list(self.next)
                yield
            self.debt, self.repairs = 0, self.repairs + 1
            while self.closed or self.opened:
                if self.closed:
                    yield from self._close_cells(frozenset(self.closed))
                else:
                    yield from self._open_cells(frozenset(self.opened))

    def _close_cells(self, cells):
        """New distances after closures: first the cells that lost every shortest route, then their new routes."""
        board, dist, nxt, moves, bit, goal = self.board, self.dist, self.next, self.moves, self.board.bit, self.goal
        free, mask = bytearray(self.table_free), bytearray(self.table_mask)
        for c in cells:
            board.close(free, mask, c)
        lost, count, stack, n = set(), {}, [], 0
        for v in {c + o for c in cells for o in board.around if free[c + o]}:
            d = dist[v]
            if 0 < d < INF:
                count[v] = k = sum(dist[v + o] + c == d for o, c in moves[mask[v]])
                if not k:
                    stack.append(v)
        while stack:
            u = stack.pop()
            lost.add(u)
            d = dist[u]
            for o, c in moves[mask[u]]:
                v, e = u + o, d + c
                if dist[v] == e:                                                  # u was a shortest next step of v
                    if v in count:
                        k = count[v] - 1
                    else:
                        k = 0
                        for p, q in moves[mask[v]]:
                            if dist[v + p] + q == e and v + p not in lost:
                                k += 1
                    count[v] = k
                    if not k:
                        stack.append(v)
            n += 1
            if not n % CHUNK:
                yield
        new, link, levels, keys = {}, {}, {}, []
        for u in lost:
            best = INF
            for o, c in moves[mask[u]]:
                v = u + o
                if v not in lost and dist[v] + c < best:
                    best, new[u], link[u] = dist[v] + c, dist[v] + c, v
            if best < INF:
                if best in levels:
                    levels[best].append(u)
                else:
                    levels[best] = [u]
                    heappush(keys, best)
            n += 1
            if not n % CHUNK:
                yield
        while keys:
            d = heappop(keys)
            for u in levels.pop(d):
                if new[u] != d:
                    continue
                for o, c in moves[mask[u]]:
                    v = u + o
                    if v in lost:
                        e = d + c
                        if v not in new or e < new[v]:
                            new[v], link[v] = e, u
                            if e in levels:
                                levels[e].append(v)
                            else:
                                levels[e] = [v]
                                heappush(keys, e)
                n += 1
                if not n % CHUNK:
                    yield
        for v, k in count.items():                                                # same distance, but the next step is gone
            if k and (nxt[v] in lost or not mask[v] & bit[nxt[v] - v]):
                d = dist[v]
                for o, c in moves[mask[v]]:
                    if dist[v + o] + c == d and v + o not in lost:
                        new[v], link[v] = d, v + o
                        break
            n += 1
            if not n % CHUNK:
                yield
        for u in lost:
            if u not in new:
                new[u], link[u] = INF, -1
        for c in cells:
            new[c], link[c] = INF, -1
        yield from self._write(new, link, free, mask, cells)

    def _open_cells(self, cells):
        """New distances after cells reopened: the better values spread out from them, first towards the robot."""
        board, dist, nxt, moves = self.board, self.dist, self.next, self.moves
        x, y, near, far, rx, ry = board.x, board.y, board.near, board.far, board.x[self.start], board.y[self.start]
        free, mask = bytearray(self.table_free), bytearray(self.table_mask)
        for c in cells:
            board.open(free, mask, c)
        new, link, levels, keys, n = {}, {}, {}, [], 0

        def push(v):
            i, j = abs(x[v] - rx), abs(y[v] - ry)
            k = new[v] + (near * i + far * j if i > j else near * j + far * i)
            if k in levels:
                levels[k].append(v)
            else:
                levels[k] = [v]
                heappush(keys, k)

        for v in {c + o for c in cells for o in (0, *board.around) if free[c + o]}:
            best = dist[v]
            for o, c in moves[mask[v]]:
                if dist[v + o] + c < best:
                    best = new[v] = dist[v + o] + c
                    link[v] = v + o
            if v in new:
                push(v)
        done = set()
        while keys:
            f = keys[0]
            stack = levels[f]
            while stack:
                u = stack.pop()
                if u in done:
                    continue
                done.add(u)
                d = new[u]
                for o, c in moves[mask[u]]:
                    v, e = u + o, d + c
                    if e < (new[v] if v in new else dist[v]):
                        new[v], link[v] = e, u
                        push(v)
                n += 1
                if not n % CHUNK:
                    yield
            heappop(keys)
            del levels[f]
        yield from self._write(new, link, free, mask, cells)

    def _write(self, new, link, free, mask, cells):
        """Write the spare copy, swap the two in one step, then write the other. An answer can come at any moment."""
        n = 0
        for turn in (0, 1):
            dist, nxt = self.spare
            for v, d in new.items():
                dist[v], nxt[v] = d, link[v]
                n += 1
                if not n % (8 * CHUNK):
                    yield
            if not turn:
                self.spare = self.dist, self.next
                self.dist, self.next = dist, nxt
                self.table_free, self.table_mask = bytes(free), bytes(mask)
                self._compare(cells | self.closed | self.opened)
                self.broken = None


def _emptying(stack):
    """The entries of a list from the back, including those that are added meanwhile."""
    while stack:
        yield stack.pop()


class GoalTreeFirst(_FromGoal):
    """MPGAA*-back: first search backwards from the goal, later searches forward from the robot. Every search raises the
    estimates of the cells that it expanded, and ends at the first cell whose stored links still lead to the goal with
    exact estimates. dist holds the estimates here. Raising them is postponed until the route is out."""

    back = True
    walk = None
    nearest_first = False

    def first(self):
        if not self.back:
            return self._forward(self.start)
        next(self._backward(self.mask))
        found = self.known[self.start]
        if found:                                                         # cells waiting on the last level are exact as well
            self.later = self._keep(self.waiting[self.level])
        self.waiting = None
        self.walk = None
        return self._decide([self.start] if found else [])

    def _keep(self, cells):
        for n, v in enumerate(cells):
            self.known[v] = 1
            if not n % CHUNK:
                yield

    def answer(self, robot, closed=(), opened=()):
        self.finish()
        self._change(closed, opened)
        self.start = robot
        link, bit = self.next, self.board.bit
        for v in {c + o for c in closed for o in (0, *self.board.around)}:
            if link[v] >= 0 and not self.mask[v] & bit[link[v] - v]:
                link[v] = -1
        if opened:
            self._lower(opened)
        return self._forward(robot)

    def _estimate(self, v):
        """Lower bound for a cell that has no estimate yet. Cells left over from the first search get a better one."""
        low = self.board.bound(v, self.goal)
        if self.back:
            low = max(low, self.level - self.board.bound(v, self.first_start))
        self.dist[v], self.next[v], self.known[v] = low, -1, 1
        return low

    def _lower(self, opened):
        """After cells reopened the estimates may be too high. Lower them, smallest first, until they are consistent."""
        h, link, known, mask, moves = self.dist, self.next, self.known, self.mask, self.moves
        levels, keys = {}, []

        def push(v, k):
            if k in levels:
                levels[k].append(v)
            else:
                levels[k] = [v]
                heappush(keys, k)

        for v in self._ring(opened):
            d = h[v] if known[v] else self._estimate(v)
            for o, c in moves[mask[v]]:
                w = v + o
                e = (h[w] if known[w] else self._estimate(w)) + c
                if e < d:
                    d = h[v] = e
                    link[v] = w
            push(v, d)
        while keys:
            k = heappop(keys)
            for u in levels.pop(k):
                if h[u] == k:
                    for o, c in moves[mask[u]]:
                        v, e = u + o, k + c
                        if e < (h[v] if known[v] else self._estimate(v)):
                            h[v], link[v] = e, u
                            push(v, e)

    def _forward(self, robot):
        h, link, known, mask, moves, cost = self.dist, self.next, self.known, self.mask, self.moves, self.board.cost
        x, y, near, far, goal, estimate = self.board.x, self.board.y, self.board.near, self.board.far, self.goal, self._estimate
        if not known[goal]:
            h[goal], known[goal] = 0, 1
        if not known[robot]:
            estimate(robot)
        came, stack, levels, keys, f, n, cut, done = {robot: -1}, [], {robot: 0}, [], h[robot], 0, set(), []
        entries = ((robot, -1),)
        levels.clear()
        while True:
            for v, u in entries:
                if v not in came or u < 0:
                    came[v], t, walk = u, v, []
                    while t != goal:
                        w = link[t]
                        if w < 0 or t in cut or h[t] != h[w] + cost[w - t]:
                            break
                        walk.append(t)
                        t = w
                    else:
                        return self._found(came, v, walk, f, done, n)
                    cut.update(walk)
                    cut.add(t)
                    stack.append(v)
            cells = []
            for u in (stack if self.nearest_first and (self.back or self.walk is not None) else _emptying(stack)):
                cells.append(u)
                d = h[u]
                n += 1
                for o, c in moves[mask[u]]:
                    v = u + o
                    if v not in came:
                        k = c + (h[v] if known[v] else estimate(v)) - d
                        if k:
                            k += f
                            if k in levels:
                                levels[k].append((v, u))
                            else:
                                levels[k] = [(v, u)]
                                heappush(keys, k)
                            continue
                        came[v], t, walk = u, v, []
                        while t != goal:
                            w = link[t]
                            if w < 0 or t in cut or h[t] != h[w] + cost[w - t]:
                                break
                            walk.append(t)
                            t = w
                        else:
                            return self._found(came, v, walk, f, done, n)
                        cut.update(walk)
                        cut.add(t)
                        stack.append(v)
            done.append((f, cells))
            stack = []
            if not keys:
                self.expanded = n
                return self._decide([])
            f = heappop(keys)
            entries = levels.pop(f)

    def _found(self, came, v, walk, f, done, n):
        self.expanded, self.cost = n, f
        path, u = [], came[v]
        while u >= 0:
            path.append(u)
            u = came[u]
        self.later = self._learn(v, path, f, done)
        path.reverse()
        path.append(v)
        self.walk = walk                                                  # already read while the links were checked
        return self._decide(path)

    def route(self):
        walk = self.walk
        return super().route() if walk is None or not self.head else self.head + walk[1:] + ([self.goal] if self.head[-1] != self.goal else [])

    def _learn(self, v, path, f, done):
        h, link, n = self.dist, self.next, 0
        for level, cells in done:
            k = f - level
            for u in cells:
                h[u] += k
                n += 1
                if not n % CHUNK:
                    yield
        for u in reversed(path[:-1]):
            link[u] = v
            v = u


class MultipathAdaptive(GoalTreeFirst):
    """MPGAA*: the same, but the first search also runs forward, so there is no tree of stored routes to begin with."""

    back = False


class DStarExtraLite(_Planner):
    """Backward search that is kept between answers. A closure cuts off the branches behind it, and the search goes on from
    the cells around the cut. Its open list keeps entries from earlier searches, so an entry can be out of date."""

    def __init__(self, board, start, goal):
        super().__init__(board, start, goal)
        self.g, self.parent, self.key = [INF] * board.size, [-1] * board.size, [-1] * board.size
        self.next = self.parent
        self.seen = bytearray(board.size)
        self.levels, self.keys, self.shift = {}, [], 0
        self.reopened = False                                             # has any cell ever reopened?

    def first(self):
        self.g[self.goal], self.seen[self.goal] = 0, 1
        self._push(self.goal)
        return self._search()

    def _push(self, v):
        k = self.key[v] = self.g[v] + self.board.bound(v, self.start) + self.shift
        if k in self.levels:
            self.levels[k].append(v)
        else:
            self.levels[k] = [v]
            heappush(self.keys, k)

    def answer(self, robot, closed=(), opened=()):
        seen, parent, key, around, bit = self.seen, self.parent, self.key, self.board.around, self.board.bit
        old = bytes(self.mask) if self.board.diagonal else None
        self._change(closed, opened)
        mask, moves = self.mask, self.moves
        roots = [c for c in closed if seen[c]]
        if old is not None:                                               # diagonal steps past the corner of a closed cell
            for v in {c + o for c in closed for o in around}:
                if seen[v] and parent[v] >= 0 and not mask[v] & bit[parent[v] - v] and parent[v] not in closed:
                    roots.append(v)
        seeds, stack = set(), []
        for r in roots:
            if seen[r]:
                seen[r], key[r] = 0, -1
                stack.append(r)
        cut = len(stack)
        while stack:
            u = stack.pop()
            for o in around:
                v = u + o
                if seen[v]:
                    if parent[v] == u:
                        seen[v], key[v] = 0, -1
                        cut += 1
                        stack.append(v)
                    else:
                        seeds.add(v)
        for c in opened:
            for v in (c, *(c + o for o in around)):
                if seen[v]:
                    seeds.add(v)
        self.shift += self.board.bound(self.start, robot)
        self.start = robot
        for v in seeds:
            if seen[v] and key[v] < 0:
                self._push(v)
        self.reopened = self.reopened or bool(opened)
        if self.reopened and seen[robot] and key[robot] < 0:              # after a reopening a finished route can be too long
            self._push(robot)
        return self._search(cut)

    def _search(self, n=0):
        g, parent, key, seen, mask, moves = self.g, self.parent, self.key, self.seen, self.mask, self.moves
        x, y, near, far, levels, keys, shift = (self.board.x, self.board.y, self.board.near, self.board.far, self.levels,
                                                self.keys, self.shift)
        cur = self.start
        cx, cy = x[cur], y[cur]
        while not (seen[cur] and key[cur] < 0) and keys:
            f = keys[0]
            stack = levels[f]
            if not stack:
                heappop(keys)
                del levels[f]
                continue
            u = stack.pop()
            if key[u] != f:
                continue
            d = g[u]
            i, j = abs(x[u] - cx), abs(y[u] - cy)
            k = d + shift + (near * i + far * j if i > j else near * j + far * i)
            if k <= f:
                key[u] = -1
                if u == cur:
                    break
                n += 1
                for o, c in moves[mask[u]]:
                    v, e = u + o, d + c
                    if not seen[v] or e < g[v]:
                        g[v], parent[v], seen[v] = e, u, 1
                        i, j = abs(x[v] - cx), abs(y[v] - cy)
                        k = key[v] = e + shift + (near * i + far * j if i > j else near * j + far * i)
                        if k in levels:
                            levels[k].append(v)
                        else:
                            levels[k] = [v]
                            heappush(keys, k)
                continue
            key[u] = k
            if k in levels:
                levels[k].append(u)
            else:
                levels[k] = [u]
                heappush(keys, k)
        self.expanded = n
        if key[cur] < 0 and seen[cur]:                                    # the robot's cell was not expanded, keep it open
            self._push(cur)
        return self._decide([cur] if seen[cur] else [])


class DStarLite(_Planner):
    """The optimized version of D* Lite. Keys are packed into one integer: first key, second key, cell."""

    def __init__(self, board, start, goal):
        super().__init__(board, start, goal)
        self.g, self.rhs, self.key = [INF] * board.size, [INF] * board.size, [-1] * board.size
        self.heap, self.shift = [], 0
        self.low_bits = board.size.bit_length()
        self.key_bits = (board.size * (1414 if board.diagonal else 1)).bit_length() + 1

    def first(self):
        self.rhs[self.goal] = 0
        self._queue(self.goal)
        return self._search()

    def _queue(self, v):
        g, r = self.g[v], self.rhs[v]
        if g == r:
            self.key[v] = -1
            return
        d = g if g < r else r
        k = ((d + self.board.bound(v, self.start) + self.shift << self.key_bits) | d) << self.low_bits | v
        if self.key[v] != k:
            self.key[v] = k
            heappush(self.heap, k)

    def _look(self, v):
        g = self.g
        return min((g[v + o] + c for o, c in self.moves[self.mask[v]]), default=INF)

    def answer(self, robot, closed=(), opened=()):
        self._change(closed, opened)
        self.shift += self.board.bound(self.start, robot)
        self.start = robot
        g, rhs = self.g, self.rhs
        for c in closed:
            g[c] = rhs[c] = INF
            self.key[c] = -1
        for v in self._ring((*closed, *opened)):
            if v != self.goal:
                r = min(self._look(v), INF)
                if r != rhs[v]:
                    rhs[v] = r
                    self._queue(v)
        return self._search()

    def _search(self):
        g, rhs, key, heap, mask, moves = self.g, self.rhs, self.key, self.heap, self.mask, self.moves
        x, y, near, far, shift, goal, cur = (self.board.x, self.board.y, self.board.near, self.board.far, self.shift,
                                             self.goal, self.start)
        cx, cy, a, b, n = x[cur], y[cur], self.low_bits, self.key_bits, 0
        cell = (1 << a) - 1
        while heap:
            top = heap[0]
            u = top & cell
            if key[u] != top:
                heappop(heap)
                continue
            p, q = g[cur], rhs[cur]
            if q <= p and q < INF and top >= ((q + shift << b) | q) << a:
                break
            p, q = g[u], rhs[u]
            d = p if p < q else q
            i, j = abs(x[u] - cx), abs(y[u] - cy)
            k = ((d + shift + (near * i + far * j if i > j else near * j + far * i) << b) | d) << a | u
            heappop(heap)
            if k > top:
                key[u] = k
                heappush(heap, k)
                continue
            key[u] = -1
            n += 1
            if p > q:
                g[u] = q
                for o, c in moves[mask[u]]:
                    v, e = u + o, q + c
                    if e < rhs[v] and v != goal:
                        rhs[v] = e
                        d = g[v]
                        if d == e:
                            key[v] = -1
                            continue
                        if e < d:
                            d = e
                        i, j = abs(x[v] - cx), abs(y[v] - cy)
                        k = ((d + shift + (near * i + far * j if i > j else near * j + far * i) << b) | d) << a | v
                        if key[v] != k:
                            key[v] = k
                            heappush(heap, k)
            else:
                g[u] = INF
                for o, c in moves[mask[u]]:
                    v = u + o
                    if rhs[v] == p + c and v != goal:
                        rhs[v] = min(self._look(v), INF)
                        self._queue(v)
                self._queue(u)
        self.expanded = n
        return self._decide([cur] if rhs[cur] < INF else [])

    def route(self):
        route, g, goal, mask, moves = list(self.head), self.g, self.goal, self.mask, self.moves
        if not route:
            return route
        u = route[0]
        left = self.rhs[u]
        while u != goal:
            for o, c in moves[mask[u]]:
                if g[u + o] == left - c:
                    u, left = u + o, left - c
                    route.append(u)
                    break
            else:
                raise RuntimeError("D* Lite lost its route")
        return route


class RepairAlways(AnswerFirst):
    repair = "always"


class RepairNever(AnswerFirst):
    repair = "never"


class GoalTreeNearest(GoalTreeFirst):
    """MPGAA*-back, but cells with equal estimates are taken in the order in which they were found, not the newest first."""

    nearest_first = True


PLANNERS = {"answer_first": AnswerFirst, "repair_always": RepairAlways, "no_repair": RepairNever, "mpgaa_back": GoalTreeFirst,
            "mpgaa_back_near": GoalTreeNearest, "mpgaa": MultipathAdaptive, "dstar_extra_lite": DStarExtraLite,
            "dstar_lite": DStarLite}
OURS = ("answer_first", "repair_always", "no_repair")
RIVALS = ("mpgaa_back", "mpgaa_back_near", "mpgaa", "dstar_extra_lite", "dstar_lite")
