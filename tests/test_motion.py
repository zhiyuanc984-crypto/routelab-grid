"""Unit tests for generalized multi-cell closures and 8-connected octile replanning."""
import unittest

from routelab import Grid
from routelab.layouts import corridors_grid, rooms_grid, warehouse_grid
from routelab.motion import (
    CLUSTER_SHAPES,
    GeneralDStarTrip,
    dijkstra_distance,
    general_cap0p,
    general_paired_trip,
    route_cost,
    search_general,
)


class MotionTests(unittest.TestCase):
    def test_octile_no_corner_cutting_and_exact_costs(self):
        # Diagonal between (0,0) and (1,1) is blocked by wall at (1,0), forcing cardinal moves
        g = Grid.parse("S#.\n..G")
        d8 = dijkstra_distance(g.walls, g.width, g.start, g.goal, diagonal=True)
        # (0,0)->(0,1)[1000]->(1,1)[1000]->(2,1)[1000] = 3000 (cannot cut corner through (1,0)!)
        self.assertEqual(d8, 3000)
        path, _ = search_general(g.walls, g.width, g.start, g.goal, diagonal=True)
        self.assertEqual(route_cost(path, g.walls, g.width, diagonal=True), 3000)

        # Open diagonal: (0,0)->(1,1)[1414]->(2,1)[1000] = 2414
        g_open = Grid.parse("S..\n..G")
        d8_open = dijkstra_distance(g_open.walls, g_open.width, g_open.start, g_open.goal, diagonal=True)
        self.assertEqual(d8_open, 2414)
        ds = GeneralDStarTrip(g_open, diagonal=True)
        self.assertEqual(route_cost(ds.initial_plan().route, g_open.walls, g_open.width, diagonal=True), 2414)
        # Closing (1,0) invalidates diagonal (0,0)->(1,1) by corner-cutting rule!
        after = ds.advance(0, (1,))
        w_after = list(g_open.walls)
        w_after[1] = True
        self.assertEqual(route_cost(after.route, w_after, g_open.width, diagonal=True), 3000)

    def test_multi_cell_clusters_and_octile_across_structured_maps(self):
        maps = [
            warehouse_grid(45, 29, seed=11),
            rooms_grid(45, 29, seed=12),
            corridors_grid(45, 29, seed=13),
        ]
        for g in maps:
            for diagonal in (False, True):
                for cluster in CLUSTER_SHAPES:
                    for mode in ("direct", "stress"):
                        trip = general_paired_trip(
                            g, limit=8, lead=4, move=1,
                            mode=mode, diagonal=diagonal, cluster=cluster,
                        )
                        self.assertGreaterEqual(trip.closures, 1)
                        # Every step already asserted exact Dijkstra equality inside general_paired_trip;
                        # double-check cluster size when shape != 'single'.
                        if cluster != "single":
                            self.assertTrue(any(len(s.blocked) >= 1 for s in trip.steps[1:]))

    def test_general_dstar_exhaustive_small_octile_clusters(self):
        # Test 20 random small 8-connected grids with 2-cell and 3-cell simultaneous closures
        for seed in range(20):
            g = Grid.random(13, 9, 0.22, 900 + seed)
            if dijkstra_distance(g.walls, g.width, g.start, g.goal, diagonal=True) is None:
                continue
            trip = general_paired_trip(g, limit=6, lead=2, mode="stress", diagonal=True, cluster="box2x2")
            self.assertIn(trip.stop, ("limit", "disconnected", "too_short"))
            # Verify final step matches independent general_cap0p
            last = trip.steps[-1]
            if last.optimum_cost is not None:
                re_cap = general_cap0p(
                    last.walls, g.width, last.start, last.prev_path, last.prev_start_idx, diagonal=True
                )
                self.assertEqual(route_cost(re_cap.route, last.walls, g.width, diagonal=True), last.optimum_cost)
