"""Exercise only the installed public CLI, local maps and the standard library."""

import csv
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest

from routelab.cli import main


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.src = self.folder / "sample map.txt"
        self.src.write_text(".........\nS.......G\n", encoding="utf-8")
        self.output = self.folder / "result.csv"

    def invoke(self, *args, code=0):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = main([str(arg) for arg in args])
        self.assertEqual(result, code, err.getvalue())
        if code:
            self.assertTrue(err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())
            return err.getvalue()
        self.assertFalse(err.getvalue())
        return out.getvalue()

    def read_results(self):
        with self.output.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_help_and_syntax(self):
        self.assertIn("demo", self.invoke("--help"))
        self.assertIn("--block", self.invoke("run", "--help"))
        for args in [(), ("run",), ("demo", "--policies", "unknown"),
                     ("demo", "--lead", "1", "1"), ("demo", "--force"),
                     ("demo", "--policies", "rule", "rule")]:
            with self.subTest(args=args):
                self.invoke(*args, code=2)

    def test_demo_runs_every_method_and_handles_stops(self):
        table = self.invoke("demo", "--csv", self.output)
        self.assertIn("stop", table)
        self.assertIn("arrive", table)
        self.assertIn("15 rows", table)
        data = self.read_results()
        self.assertEqual(len(data), 15)
        self.assertEqual({r["case"] for r in data}, {"wide", "detour", "sealed"})
        self.assertEqual({r["policy"] for r in data}, {"global", "local", "rule", "ml", "hybrid"})
        self.assertEqual({r["block"] for r in data}, {"9"})
        for r in data:
            if r["case"] == "sealed":
                self.assertEqual(r["steps"], "")
            else:
                self.assertTrue(int(r["steps"]) > 0)

    def test_user_map_selected_policies_and_alerts(self):
        self.invoke("run", self.src, "--lead", 1, 4, "--block", 6,
                    "--policies", "global", "hybrid", "--csv", self.output)
        rows = self.read_results()
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["case"] for r in rows}, {self.src.name})
        self.assertEqual({r["block"] for r in rows}, {"6"})
        self.assertEqual({(r["lead"], r["policy"]) for r in rows},
                         {(n, p) for n in ("1", "4") for p in ("global", "hybrid")})

    def test_rejects_invalid_maps_and_events_without_csv(self):
        for args in [("--block", 0), ("--block", 8), ("--lead", 0),
                     ("--lead", 5, "--block", 3), ("--lead", 1, 100)]:
            with self.subTest(args=args):
                self.invoke("run", self.src, *args, "--csv", self.output, code=2)
                self.assertFalse(self.output.exists())
        for text in ["S##G", "S.#.", "S!G"]:
            self.src.write_text(text, encoding="utf-8")
            self.invoke("run", self.src, "--csv", self.output, code=2)
            self.assertFalse(self.output.exists())
        self.invoke("run", self.folder / "missing.txt", code=2)

    def test_csv_overwrite_is_opt_in_and_input_is_protected(self):
        original = self.src.read_bytes()
        self.output.write_bytes(b"previous")
        error = self.invoke("run", self.src, "--csv", self.output, code=2)
        self.assertIn("--force", error)
        self.assertEqual(self.output.read_bytes(), b"previous")
        self.invoke("run", self.src, "--csv", self.output, "--force")
        self.assertEqual(len(self.read_results()), 5)
        self.invoke("run", self.src, "--csv", self.src, "--force", code=2)
        self.assertEqual(self.src.read_bytes(), original)

    def test_input_hard_link_is_protected(self):
        original = self.src.read_bytes()
        try:
            self.output.hardlink_to(self.src)
        except OSError as exc:
            self.skipTest(str(exc))
        self.invoke("run", self.src, "--csv", self.output, "--force", code=2)
        self.assertEqual(self.src.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
