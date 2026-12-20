"""Independent checks of a persistent D* Lite search across closures."""
from collections import deque
from random import Random
import unittest

from routelab import Grid, alerts, dstar_planner
from routelab._dstar import DStarTrip


def distance(walls, width, start, goal):
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        u, steps = queue.popleft()
        if u == goal:
            return steps
        y, x = divmod(u, width)
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= a < width and 0 <= b < len(walls) // width:
                v = b * width + a
                if not walls[v] and v not in seen:
                    seen.add(v)
                    queue.append((v, steps + 1))
    return None


class DStarTripTests(unittest.TestCase):
    def check_plan(self, plan, walls, width, start, goal):
        steps = distance(walls, width, start, goal)
        self.assertGreaterEqual(plan.nodes, 0)
        if steps is None:
            self.assertEqual(plan.route, ())
            return
        self.assertEqual(len(plan.route), steps + 1)
        self.assertEqual((plan.route[0], plan.route[-1]), (start, goal))
        for i, cell in enumerate(plan.route):
            self.assertTrue(0 <= cell < len(walls) and not walls[cell])
            if i:
                y, x = divmod(cell, width)
                py, px = divmod(plan.route[i-1], width)
                self.assertEqual(abs(x-px) + abs(y-py), 1)

    def test_cumulative_walls_and_isolated_journeys(self):
        grid = Grid.parse("S....G\n......\n......")
        a, b = DStarTrip(grid), DStarTrip(grid)
        initial = a.initial_plan()
        self.assertEqual(initial.nodes, a.init_nodes)
        self.assertEqual(initial.route, (0, 1, 2, 3, 4, 5))
        event, = alerts(grid, block=2)
        snapshot = dstar_planner(grid)
        first = a.advance(1, 2)
        self.assertEqual(first, snapshot(event))
        self.assertEqual(len(first.route)-1, 6)
        self.assertEqual(len(a.advance(7, 8).route)-1, 7)
        self.assertEqual(a.advance(13, 14).route, ())
        self.assertEqual(b.initial_plan(), initial)
        self.assertEqual(b.advance(1, 2), first)
        self.assertEqual(snapshot(event), first)
        self.assertFalse(any(grid.walls))
        with self.assertRaises(ValueError):
            a.initial_plan()

    def test_invalid_event_does_not_advance_search(self):
        grid = Grid.parse("S....G\n#.....")
        with self.assertRaises(ValueError):
            DStarTrip(None)
        trip = DStarTrip(grid)
        before = trip.initial_plan()
        for start, blocked in [(0, 0), (0, 5), (0, 6), (6, 1), (1, -1), (-1, 1),
                               (12, 1), (1, 12), (True, 2), (0, False), (0, 1.0)]:
            with self.subTest(start=start, blocked=blocked):
                with self.assertRaises(ValueError):
                    trip.advance(start, blocked)
                self.assertEqual(trip.initial_plan(), before)
        trip.advance(1, 2)
        with self.assertRaises(ValueError):
            trip.advance(1, 2)
        with self.assertRaises(ValueError):
            trip.advance(2, 3)
        other = DStarTrip(grid)
        other.advance(1, 2)
        self.assertEqual(trip.advance(7, 8), other.advance(7, 8))

    def test_reuses_state_and_tracks_changes_in_direction(self):
        grid = Grid.parse("S....G\n......\n......")
        trip = DStarTrip(grid)
        state = (trip._g, trip._rhs, trip._heap, trip._active, trip._walls)
        first = trip.advance(2, 12)
        self.assertEqual(first.nodes, 0)
        self.assertEqual(trip._km, 2)
        trip.advance(1, 13)
        self.assertEqual(trip._km, 3)
        for original, current in zip(state, (trip._g, trip._rhs, trip._heap, trip._active, trip._walls)):
            self.assertIs(original, current)

    def test_multiple_updates_agree_with_bfs(self):
        rng = Random(4242)
        for seed in range(40):
            grid = Grid.random(13, 9, (seed % 5)/10, seed)
            trip = DStarTrip(grid)
            walls = list(grid.walls)
            self.check_plan(trip.initial_plan(), walls, grid.width, grid.start, grid.goal)
            free = [i for i, b in enumerate(walls) if not b and i != grid.goal]
            rng.shuffle(free)
            for _ in range(min(24, len(free)-1)):
                blocked = free.pop()
                start = rng.choice(free)
                walls[blocked] = True
                self.check_plan(trip.advance(start, blocked), walls, grid.width, start, grid.goal)
                self.assertGreaterEqual(trip.last_refreshes, 0)

    def test_moving_along_updated_routes(self):
        for seed in range(20):
            grid = Grid.random(31, 19, .16, 400 + seed)
            trip = DStarTrip(grid)
            walls = list(grid.walls)
            plan = trip.initial_plan()
            for i in range(12):
                if len(plan.route) < 4:
                    break
                start = plan.route[1]
                blocked = plan.route[min(2 + i % 5, len(plan.route) - 2)]
                walls[blocked] = True
                plan = trip.advance(start, blocked)
                self.check_plan(plan, walls, grid.width, start, grid.goal)
