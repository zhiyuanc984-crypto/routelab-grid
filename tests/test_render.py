"""Offline SVG and CLI checks. No browser is required."""
import contextlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from xml.etree import ElementTree

from routelab import Grid


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
MODULE = runpy.run_path(str(EXAMPLES / "render_map.py"))
render = MODULE["render"]
main = MODULE["main"]


class RenderTests(unittest.TestCase):
    def test_aisle_svg(self):
        page = render(Grid.load(EXAMPLES / "aisle.txt"), lead=4)
        svg = ElementTree.fromstring(page[page.index("<svg"):page.index("</svg>") + 6])
        self.assertEqual(svg.get("viewBox"), "0 0 756 396")
        self.assertEqual(page.count('type="radio"'), 7)
        self.assertIn('id="hybrid" checked', page)
        self.assertIn("跳过模型", page)
        self.assertIn("Matches the shortest distance", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("href=", page)

    def test_cap_example(self):
        page = render(Grid.random(31, 19, 0.16, 2000004), 4, 12)
        self.assertIn("34 步缩短至 30 步", page)
        self.assertIn("with 4 moves of advance notice", page)
        self.assertIn('class="route cap0"', page)
        self.assertIn('class="route cap2"', page)
        single = render(Grid.load(EXAMPLES / "aisle.txt"), lead=1)
        self.assertIn("with 1 move of advance notice", single)
        self.assertNotIn("1 moves", single)

    def test_disconnected_after_alert(self):
        page = render(Grid.parse("S...G"), block=1)
        self.assertIn("停车", page)
        self.assertIn("Goal unreachable after closure", page)
        self.assertNotIn('<polyline class="route ', page)

    def test_reject_oversized_map(self):
        with self.assertRaisesRegex(ValueError, "40,000"):
            render(Grid.random(200, 201, 0, 0))

    def test_never_replace_occupied_output_path(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "report.html"
            dest.write_bytes(b"existing report")
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                status = main([str(EXAMPLES / "aisle.txt"), str(dest)])
            self.assertEqual(dest.read_bytes(), b"existing report")
        self.assertEqual(status, 2)
        self.assertIn("already exists", errors.getvalue())
