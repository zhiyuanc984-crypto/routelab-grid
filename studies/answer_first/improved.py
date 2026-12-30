"""The improved MPGAA* of Hernandez and Baier (ICAPS 2017, Algorithm 2), as a stronger rival for the formal experiment.

When cells reopen, the estimates of other cells may become too high. The rivals in planners.py lower all of them before they
search. The improved version only puts the cells beside the change into a queue. It takes cells from the queue during the
search, and only as long as the smallest estimate in it is below the estimate of the cell that the search wants to use.
What is left stays in the queue for later answers.

Why every answer is still shortest: if the estimate of a cell were too high, some cell on its shortest way to the goal with a
smaller estimate would still be in the queue (Theorem 1 of the paper).

Without a reopened cell the queue is empty and these classes run exactly the code of planners.py. As there, a lowered cell
keeps a link to the neighbour that lowered it. The paper deletes the link, which can only make later searches longer."""
from __future__ import annotations

from heapq import heappop, heappush

from planners import INF, GoalTreeFirst, GoalTreeNearest, MultipathAdaptive, _emptying


class _LowersLate:
    """Goes in front of a class derived from GoalTreeFirst."""

    def __init__(self, board, start, goal):
        super().__init__(board, start, goal)
        self.queue, self.queue_keys = {}, []                              # estimate -> cells, and a heap of the estimates

    def _enqueue(self, v, k):
        if k in self.queue:
            self.queue[k].append(v)
        else:
            self.queue[k] = [v]
            heappush(self.queue_keys, k)

    def _lower(self, opened):
        """Only the cells beside the change. The others wait until a search needs them."""
        h, link, known, mask, moves = self.dist, self.next, self.known, self.mask, self.moves
        for v in self._ring(opened):
            old = d = h[v] if known[v] else self._estimate(v)
            for o, c in moves[mask[v]]:
                w = v + o
                e = (h[w] if known[w] else self._estimate(w)) + c
                if e < d:
                    d, link[v] = e, w
            if d < old:
                h[v] = d
                self._enqueue(v, d)

    def _settle(self, v):
        """Lower estimates, smallest first, until the one of v is certain. Returns the smallest estimate still in the queue."""
        h, link, known, mask, moves = self.dist, self.next, self.known, self.mask, self.moves
        queue, keys = self.queue, self.queue_keys
        while keys and keys[0] < h[v]:
            k = heappop(keys)
            for u in queue.pop(k):
                d = h[u]
                if d == k:
                    for o, c in moves[mask[u]]:
                        w, e = u + o, k + c
                        if e < (h[w] if known[w] else self._estimate(w)):
                            h[w], link[w] = e, u
                            self._enqueue(w, e)
                elif d > k:                                               # a search has raised it while it was waiting
                    self._enqueue(u, d)
        return keys[0] if keys else INF

    def _forward(self, robot):
        """The search of GoalTreeFirst, but an estimate is settled before the search uses it. Later it cannot change any more."""
        if not self.queue_keys:
            return super()._forward(robot)
        h, link, known, mask, moves, cost = self.dist, self.next, self.known, self.mask, self.moves, self.board.cost
        goal, estimate, settle = self.goal, self._estimate, self._settle
        if not known[goal]:
            h[goal], known[goal] = 0, 1
        if not known[robot]:
            estimate(robot)
        low = settle(robot)
        came, stack, levels, keys, f, n, cut, done = {robot: -1}, [], {}, [], h[robot], 0, set(), []
        entries = ((robot, -1),)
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
                        e = h[v] if known[v] else estimate(v)
                        if low < e:
                            low = settle(v)
                            e = h[v]
                        k = c + e - d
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


class ImprovedGoalTreeFirst(_LowersLate, GoalTreeFirst):
    """iMPGAA*-B."""


class ImprovedGoalTreeNearest(_LowersLate, GoalTreeNearest):
    """iMPGAA*-B, equal estimates in the order in which they were found."""


class ImprovedMultipathAdaptive(_LowersLate, MultipathAdaptive):
    """iMPGAA*."""


IMPROVED = {"impgaa_back": ImprovedGoalTreeFirst, "impgaa_back_near": ImprovedGoalTreeNearest, "impgaa": ImprovedMultipathAdaptive}
ORIGINAL = {"impgaa_back": "mpgaa_back", "impgaa_back_near": "mpgaa_back_near", "impgaa": "mpgaa"}
