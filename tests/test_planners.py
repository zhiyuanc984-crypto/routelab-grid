"""Every answer of routelab.planners against an independent search, on small random maps whose cells close and reopen."""
from heapq import heappop, heappush
from random import Random
from time import perf_counter
import unittest

from routelab import make_grid
from routelab.planners import INF, OURS, PLANNERS, AnswerFirst, Board


class Impatient(AnswerFirst):
    """Repairs its table after a few expanded cells, so that small maps test repairs too."""

    patience = 5


ALL = dict(PLANNERS, impatient=Impatient)


def distances(walls, width, goal, diagonal):
    """Exact distance to the goal from every cell that can reach it. Shares no code with the planners."""
    height, found, heap = len(walls) // width, {}, [(0, goal)]
    while heap:
        d, u = heappop(heap)
        if u in found:
            continue
        found[u] = d
        y, x = divmod(u, width)
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = x + i, y + j
            if not (0 <= a < width and 0 <= b < height) or walls[b * width + a]:
                continue
            if i and j and (not diagonal or walls[y * width + a] or walls[b * width + x]):
                continue
            heappush(heap, (d + (1414 if i and j else 1000 if diagonal else 1), b * width + a))
    return found


class PlannerTests(unittest.TestCase):
    def check(self, route, walls, width, robot, goal, diagonal, where):
        """The route has to be legal and exactly as long as the reference says. Empty if there is no way."""
        steps = distances(walls, width, goal, diagonal)
        if robot not in steps:
            self.assertEqual(route, [], where)
            return
        self.assertEqual((route[0], route[-1]), (robot, goal), where)
        length = 0
        for a, b in zip(route, route[1:]):
            dx, dy = abs(a % width - b % width), abs(a // width - b // width)
            self.assertEqual(max(dx, dy), 1, where)
            self.assertFalse(walls[b], where)
            if dx and dy:
                self.assertTrue(diagonal, where)
                self.assertFalse(walls[a // width * width + b % width] or walls[b // width * width + a % width], where)
            length += 1414 if dx and dy else 1000 if diagonal else 1
        self.assertEqual(length, steps[robot], where)

    def random_map(self, seed):
        """One trip with up to 14 changes. All planners get the same ones, and their postponed work stops at random moments."""
        r = Random(seed)
        width, height, diagonal = r.randint(4, 18), r.randint(4, 18), r.random() < 0.5
        share = r.choice((0.05, 0.15, 0.25, 0.35))
        walls = bytearray(r.random() < share for _ in range(width * height))
        free = [c for c, w in enumerate(walls) if not w]
        if len(free) < 4:
            return 0
        robot, goal = r.sample(free, 2)
        board, answers, route = Board(width, height, walls, diagonal), 0, []
        planners = {n: p(board, board.pad(robot), board.pad(goal)) for n, p in ALL.items()}

        def compare(found, turn):
            for n, p in planners.items():
                path = [board.unpad(c) for c in p.route()]
                self.assertEqual(found[n], bool(path), (seed, n, turn))
                self.check(path, walls, width, robot, goal, diagonal, (seed, n, turn))

        compare({n: p.first() for n, p in planners.items()}, "first")
        for turn in range(r.randint(1, 14)):
            for p in planners.values():
                for _ in range(r.choice((0, 0, 1, 2, 5, 10_000))):
                    if p.later is None:
                        break
                    p._slice()
            near = [c for c, w in enumerate(walls) if not w and c not in (robot, goal)]
            shut, closed, opened, kind = [c for c, w in enumerate(walls) if w], [], [], r.random()
            if near and (kind < 0.7 or not shut):
                c = r.choice(route[1:-1]) if len(route) > 3 and r.random() < 0.7 else r.choice(near)
                block = [c] if r.random() < 0.6 else [c, c + 1, c + width, c + width + 1]
                closed = [v for v in block if v in near and v % width >= c % width]
            if shut and kind > 0.55:
                opened = r.sample(shut, r.randint(1, min(3, len(shut))))
            if not closed and not opened:
                continue
            for c in closed:
                walls[c] = 1
            for c in opened:
                walls[c] = 0
            event = board.pad(robot), [board.pad(c) for c in closed], [board.pad(c) for c in opened]
            compare({n: p.answer(*event) for n, p in planners.items()}, turn)
            answers += len(planners)
            route = [board.unpad(c) for c in planners[r.choice(list(planners))].route()]
            if len(route) > 2:
                route = route[min(r.choice((0, 1, 1, 2, 5)), len(route) - 2):]
                robot = route[0]
        exact = distances(walls, width, goal, diagonal)
        for n in (*OURS, "impatient"):
            p = planners[n]
            p.finish()
            if p.closed or p.opened:                              # a repair that is not due yet leaves the table as it is
                self.assertNotEqual(n, "repair_always", seed)
                continue
            for c in range(width * height):
                self.assertEqual(p.dist[board.pad(c)], INF if walls[c] else exact.get(c, INF), (seed, n, c))
        return answers

    def test_closures_and_reopenings_on_random_maps(self):
        seeds = (*range(300), 1113)                               # 1113: a D* Lite that keeps distances of closed cells fails here
        self.assertGreater(sum(map(self.random_map, seeds)), 10_000)

    def test_goal_cut_off_and_reopened(self):
        walls = bytearray(b"\0\0\0\0\0\0\1\0\0\1\0\0")               # one opening, at cell 2
        for name, planner in ALL.items():
            board = Board(4, 3, walls)
            p = planner(board, board.pad(0), board.pad(7))
            self.assertTrue(p.first(), name)
            self.assertFalse(p.answer(board.pad(0), [board.pad(3), board.pad(11)]), name)
            self.assertEqual(p.route(), [], name)
            self.assertTrue(p.answer(board.pad(0), [], [board.pad(3)]), name)
            self.assertEqual([board.unpad(c) for c in p.route()], [0, 1, 2, 3, 7], name)

    def test_postponed_work_stops_at_the_deadline(self):
        grid = make_grid("rooms", 61, 39, seed=3)
        board = Board(grid.width, grid.height, grid.walls)
        planner = AnswerFirst(board, board.pad(grid.start), board.pad(grid.goal))
        planner.first()
        self.assertFalse(planner.complete)
        self.assertFalse(planner.work(perf_counter() - 1))
        self.assertFalse(planner.complete)
        self.assertTrue(planner.work(perf_counter() + 60))
        self.assertTrue(planner.complete)
        exact = distances(grid.walls, grid.width, grid.goal, False)
        self.assertEqual({c: planner.dist[board.pad(c)] for c in exact}, exact)


if __name__ == "__main__":
    unittest.main()
