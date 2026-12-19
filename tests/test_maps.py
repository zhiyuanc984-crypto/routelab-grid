"""Exercise the installed grid API without reading the development checkout."""

from dataclasses import FrozenInstanceError
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from routelab.maps import Grid


class MapTests(unittest.TestCase):
    def test_parse_round_trip(self):
        text = ".S#.\n#..G\n"
        grid = Grid.parse(text)
        self.assertEqual((grid.width, grid.height, grid.start, grid.goal), (4, 2, 1, 7))
        self.assertEqual(grid.walls, (False, False, True, False, True, False, False, False))
        self.assertEqual(grid.to_text(), text)
        for version in [text.rstrip("\n"), "\ufeff" + text.replace("\n", "\r\n")]:
            self.assertEqual(Grid.parse(version), grid)
        self.assertEqual(Grid.parse("G\n.\nS").to_text(), "G\n.\nS\n")
        self.assertEqual(Grid.parse("S#G").to_text(), "S#G\n")

    def test_load_encoding(self):
        with patch.object(Path, "read_bytes", return_value=b"\xef\xbb\xbfSG\r\n"):
            self.assertEqual(Grid.load(Path("map.txt")), Grid.parse("SG"))
        with patch.object(Path, "read_bytes", return_value=b"S\xffG"):
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                Grid.load("map.txt")

    def test_reject_malformed_maps(self):
        for invalid in [None, b"SG", "", "\ufeff", "\n", "\nSG", "SG\n\n", "SG\n.",
                        "..", "S", "G", "SGS", "SGG", "S G", "S\tG", "S?G", "S\rG"]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Grid.parse(invalid)
        with self.assertRaisesRegex(ValueError, "row 2, column 3"):
            Grid.parse("S..\n.GX")

    def test_immutable_and_hashable(self):
        grid = Grid.parse("SG")
        self.assertEqual({grid, Grid.parse("SG")}, {grid})
        with self.assertRaises(FrozenInstanceError):
            grid.goal = 0
        with self.assertRaises(TypeError):
            grid.walls[0] = True

    def test_constructor_validation(self):
        valid = dict(width=2, height=1, walls=(False, False), start=0, goal=1)
        for change in [
            dict(width=0), dict(height=0), dict(height=True), dict(width=2.0),
            dict(walls=[False, False]), dict(walls=(False,)), dict(walls=(0, 0)),
            dict(walls=(True, False)), dict(walls=(False, True)),
            dict(start=-1), dict(start=False), dict(goal=2), dict(goal=1.0), dict(goal=0),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                Grid(**(valid | change))

    def test_random_input_validation(self):
        for args in [(3, 1, .1, 0), (4, 0, .1, 0), (5, 1, .5, True), (4, 2, .3, 1.5)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                Grid.random(*args)
        for bad in [True, "0.15", float("nan"), float("inf"), -.01, 1.01]:
            with self.subTest(density=bad), self.assertRaises(ValueError):
                Grid.random(5, 2, bad, 1)

    def test_random_endpoints_and_no_resampling(self):
        self.assertEqual(Grid.random(4, 1, 0, 9).to_text(), ".SG.\n")
        self.assertEqual(Grid.random(5, 2, 1, 5).to_text(), "#####\n#S#G#\n")

    def test_reference_grid_fingerprints(self):
        # SHA-256 of row-major wall bytes from the original verify.py generator.
        fixtures = (
            (.16, 700022, "f47cd0386eca031b6e28daab8c4e4233e189974f210587ecc09ee8683abed805"),
            (.26, 800072, "697439b5800b7a8535bc142a2d7d1279713c1787f90aac4fcc62a333916462f9"),
            (.36, 900001, "7255c611fbf3cb054a635ced86f0b2c6a5198b80e06012a1075cf4af6456314b"),
        )
        for density, seed, expected in fixtures:
            with self.subTest(seed=seed):
                grid = Grid.random(31, 19, density, seed)
                self.assertEqual((grid.start, grid.goal), (280, 308))
                self.assertEqual(sha256(bytes(grid.walls)).hexdigest(), expected)
                self.assertEqual(Grid.parse(grid.to_text()), grid)


if __name__ == "__main__":
    unittest.main()
