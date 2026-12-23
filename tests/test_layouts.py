"""Unit tests for structured map layouts and Moving AI Lab .map / .scen loaders."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from routelab import Grid, paired_trip
from routelab.layouts import (
    LAYOUT_KINDS,
    corridors_grid,
    load_movingai,
    load_movingai_scen,
    make_grid,
    parse_movingai,
    rooms_grid,
    warehouse_grid,
)
from routelab.trips import _bfs


class LayoutTests(unittest.TestCase):
    def test_structured_layouts_deterministic_and_connected(self):
        for kind in LAYOUT_KINDS:
            if kind == "random":
                continue
            g1 = make_grid(kind, 61, 39, seed=101)
            g2 = make_grid(kind, 61, 39, seed=101)
            self.assertEqual(g1, g2)
            self.assertEqual((g1.width, g1.height), (61, 39))
            dist = _bfs(g1.walls, g1.width, g1.start, g1.goal)
            self.assertIsNotNone(dist, f"{kind} grid unexpectedly disconnected")
            self.assertGreater(dist, 40)
            # Round-trip ASCII serialization works with existing Grid.parse
            self.assertEqual(Grid.parse(g1.to_text()), g1)
            # Works directly with paired_trip
            trip = paired_trip(g1, limit=4, mode="stress")
            self.assertGreaterEqual(trip.closures, 1)

    def test_large_structured_maps_201x129(self):
        for fn in (warehouse_grid, rooms_grid, corridors_grid):
            g = fn(201, 129, seed=7)
            dist = _bfs(g.walls, g.width, g.start, g.goal)
            self.assertIsNotNone(dist)
            self.assertGreater(dist, 150)

    def test_movingai_map_and_scen_parsers(self):
        sample_map = (
            "type octile\n"
            "height 4\n"
            "width 6\n"
            "map\n"
            "@....@\n"
            ".TT..G\n"
            "S..W..\n"
            "@....@\n"
        )
        g = parse_movingai(sample_map)
        self.assertEqual((g.width, g.height), (6, 4))
        self.assertEqual((g.start, g.goal), (12, 17))
        self.assertTrue(g.walls[0] and g.walls[7] and g.walls[15])
        self.assertFalse(g.walls[12] or g.walls[11])

        g_custom = parse_movingai(sample_map, start=(1, 0), goal=(4, 3))
        self.assertEqual((g_custom.start, g_custom.goal), (1, 22))

        with self.assertRaises(ValueError):
            parse_movingai(sample_map, start=(0, 0))  # '@' is a wall

        with TemporaryDirectory() as tmp:
            mpath = Path(tmp) / "mini.map"
            mpath.write_text(sample_map, encoding="utf-8")
            self.assertEqual(load_movingai(mpath), g)

            spath = Path(tmp) / "mini.map.scen"
            spath.write_text(
                "version 1\n0\tmini.map\t6\t4\t1\t0\t4\t3\t6.000000\n",
                encoding="utf-8",
            )
            scens = load_movingai_scen(spath)
            self.assertEqual(len(scens), 1)
            self.assertEqual(scens[0].start, (1, 0))
            self.assertEqual(scens[0].goal, (4, 3))
            self.assertAlmostEqual(scens[0].optimal, 6.0)

    def test_layout_validation_errors(self):
        with self.assertRaises(ValueError):
            warehouse_grid(10, 10)
        with self.assertRaises(ValueError):
            rooms_grid(20, 20, room_w=2)
        with self.assertRaises(ValueError):
            make_grid("unknown_layout", 31, 19)
