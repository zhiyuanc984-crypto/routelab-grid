"""Exercise the offline renderer with a small fixture, including an empty subgroup."""
from contextlib import redirect_stderr, redirect_stdout
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest


MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1]/"examples"/"render_trips.py"))
render, main = MODULE["render"], MODULE["main"]


class TripReportTests(unittest.TestCase):
    def setUp(self):
        sample = dict(maps=3, fixed=2, stopped=1, direct_stopped=2, direct_complete=1,
                      fixed_events=6, extra=0)
        times = dict(n=2, cap0p=[2, 4, 6, 8], dstar=[4, 5, 5.5, 7], wins=[0, 1, 4, 6],
                     first=2, sustained=2, direct_cap_us=3.5, direct_dstar_us=4.2,
                     map_wins=[0, 0, 1, 2], before_cap_us=2.4, before_dstar_us=2.1)
        self.summary = dict(limit=3, groups={"all": sample})
        self.timing = dict(rounds=6, groups={"all": times})

    def test_bilingual_inline_data(self):
        text = render(self.summary, self.timing)
        HTMLParser().feed(text)
        self.assertNotIn(" src=", text)
        self.assertNotIn("__JSON__", text)
        self.assertIn("D* Lite", text)
        self.assertIn("保通压力测试", text)
        data = json.loads(text.split('id="dataset">')[1].split("</script>")[0])
        self.assertEqual(data["groups"][0]["a"], [2, 4, 6, 8])
        self.assertEqual(data["groups"][0]["directB"], 4.2)
        self.assertEqual(data["groups"][0]["stable"], 2)

    def test_no_eligible_trips(self):
        self.summary["groups"]["all"].update(fixed=0, stopped=3, fixed_events=0)
        self.timing["groups"]["all"].update(n=0, cap0p=[], dstar=[], wins=[], map_wins=[], first=None, sustained=None)
        self.assertIn('"fixed":0', render(self.summary, self.timing))

    def test_malformed_groups(self):
        for bad in [dict(n=1), dict(cap0p=[1]), dict(first=0), dict(wins=[0, 0, 0, 7]), dict(map_wins=[0,0,1,3]),
                    dict(dstar=[1, float("inf"), 2, 3]), dict(dstar=[1, 3, 2, 4])]:
            with self.subTest(bad=bad):
                timing = dict(rounds=6, groups={"all": dict(self.timing["groups"]["all"], **bad)})
                with self.assertRaises(ValueError):
                    render(self.summary, timing)

    def test_output_creation_and_protection(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            src = Path(tmp)
            output = src/"trips.html"
            self.assertEqual(main([tmp, str(output)]), 2)
            self.assertFalse(output.exists())
            for name, data in (("summary", self.summary), ("timing", self.timing)):
                (src/(name+".json")).write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(main([tmp, str(output)]), 0)
            output.write_text("original", encoding="utf-8")
            self.assertEqual(main([tmp, str(output)]), 2)
            self.assertEqual(output.read_text(encoding="utf-8"), "original")
