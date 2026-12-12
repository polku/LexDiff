from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from couplage import analyze, group_pairs, observations
from linter import materialize

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "exemples" / "legi-delta-natif-extrait.tar.gz"
CODE = "LEGITEXT000023983208"


def change(k, num, *, code=CODE, stamp="2020-01-01", version=1):
    return {"acte": f"JORFTEXT{k:012}", "date_signature": stamp, "operation": "MODIFIE",
            "article_acte": None, "code": code, "numero": num, "version": f"LEGIARTI{version:012}"}


class CouplageTests(unittest.TestCase):
    def test_exact_act_not_date_and_no_double_count(self):
        rows = [change(1, "1"), change(1, "2"), change(2, "1"), change(2, "2"),
                change(2, "2", version=3), change(3, "3")]
        r = analyze(rows)
        [p] = r["paires"]
        self.assertEqual((p["actes_communs"], p["actes_union"]), (2, 2))
        self.assertEqual(len(p["sources"][1]["preuves"][1]["versions"]), 2)
        self.assertEqual(r, analyze(rows[::-1]))

    def test_cross_code_homonyms_are_distinct(self):
        b = "LEGITEXT000006070721"
        [p] = analyze([change(k, "1", code=c) for k in (1, 2) for c in (CODE, b)])["paires"]
        self.assertEqual(p["a"]["numero"], p["b"]["numero"])
        self.assertNotEqual(p["a"]["code"], p["b"]["code"])

    def test_large_omnibus_conflicting_dates_and_filter(self):
        rows = [change(1, str(n)) for n in range(3)] + [change(2, "1"), change(2, "2"),
                change(3, "1"), change(3, "2", stamp="2019-01-01"), change(4, "1", stamp=None)]
        r = analyze(rows, ceiling=2, since=date(2020, 1, 1))
        self.assertEqual(r["actes_retenus"], 1)
        self.assertEqual(r["actes_ecartes_taille"], ["JORFTEXT000000000001"])
        self.assertEqual(r["actes_dates_incoherentes"], ["JORFTEXT000000000003"])
        self.assertEqual(r["actes_dates_manquantes_avec_filtre"], ["JORFTEXT000000000004"])
        self.assertEqual(r["paires"], [])

    def test_groups_do_not_chain(self):
        self.assertEqual(group_pairs({("a", "b"): None, ("b", "c"): None}), [["a", "b"]])

    def test_native_fixture_links_and_cli_visual(self):
        rows = list(observations(materialize([FIXTURE], {CODE})))
        self.assertTrue(all(r["operation"] in {"MODIFIE", "CREE", "ABROGE"} for r in rows))
        with tempfile.TemporaryDirectory() as d:
            js, md, ht = [Path(d) / n for n in ("x.json", "x.md", "x.html")]
            result = subprocess.run([sys.executable, str(ROOT / "lexdiff.py"), "couplage",
                                     str(FIXTURE), "--code", CODE, "--json", str(js),
                                     "--rapport", str(md), "--html", str(ht)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = json.loads(js.read_text())
            self.assertEqual(len(actual["groupes"]), 1)
            self.assertEqual({x["numero"] for x in actual["groupes"][0]["articles"]},
                             {"L134-25", "L134-26", "L134-29"})
            self.assertIn("Liens hors groupes", md.read_text())
            self.assertIn("Part des actes communs", ht.read_text())
            self.assertIn("JORFTEXT000027310001", ht.read_text())
