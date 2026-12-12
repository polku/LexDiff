from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest

from corpus import read
from interface.construire import data
from reformer import simulate_package

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "donnees/energie-2026-10-31.jsonl.gz"
DOSSIER = ROOT / "exemples/refonte-chauffage.json"


class ReformerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h, cls.rows = read(CORPUS)
        cls.at = date.fromisoformat(cls.h["snapshot"])
        cls.dossier = json.loads(DOSSIER.read_text(encoding="utf-8"))

    def run_dossier(self, dossier):
        return simulate_package(self.h, self.rows, dossier, self.at)["variantes"]

    def test_scans_full_corpus_each_time_and_variants_do_not_stack(self):
        a, b, _ = self.run_dossier(self.dossier)
        self.assertEqual(len(a["editions"]), 4)
        self.assertEqual(len(b["editions"]), 2)
        self.assertFalse(a["bilan"]["alertes"])
        self.assertTrue(any(x["article"] == "R241-31" for x in b["bilan"]["entrants"]))
        a28 = next(e for e in a["editions"] if e["numero"] == "R241-28")
        self.assertEqual(a28["avant"], b["editions"][0]["avant"])
        self.assertIn("R. 241-27", b["editions"][0]["apres"])

    def test_partial_refonte_catches_now_abrogated_target(self):
        d = deepcopy(self.dossier)
        v = d["variantes"][0]
        v["editions"] = v["editions"][:2]
        result = self.run_dossier(d)[0]["bilan"]
        self.assertTrue(any(a["article"] == "R241-28" and a["renvoi"] == "R241-27"
                            and a["statut"] == "abrogé" for a in result["alertes"]))
        self.assertTrue(any(a["article"] == "R241-28" for a in result["entrants"]))

    def test_version_drift_and_duplicate_edits_are_rejected(self):
        for drift in ("sha256", "duplicate"):
            with self.subTest(drift=drift):
                d = deepcopy(self.dossier)
                edits = d["variantes"][0]["editions"]
                if drift == "sha256":
                    edits[0]["sha256"] = "0"*64
                else:
                    edits.append(edits[0])
                with self.assertRaises(ValueError):
                    self.run_dossier(d)

    def test_repeal_preserves_cooling_exemption_and_leaves_no_dangling_ref(self):
        full = self.run_dossier(self.dossier)[2]
        self.assertEqual(full["niveau"], 3)
        edits = {e["numero"]: e for e in full["editions"]}
        self.assertEqual(sum(e["apres"] is None for e in edits.values()), 6)
        self.assertIn("établissements hospitaliers", edits["R241-31"]["apres"])
        self.assertNotIn("R. 241-29", edits["R241-31"]["apres"])
        self.assertIn("l'eau sanitaire", edits["L241-1"]["apres"])
        self.assertFalse(full["bilan"]["alertes"])
        missing = deepcopy(self.dossier)
        missing["variantes"][2]["editions"].pop()  # Forget the air-conditioning exception.
        broken = self.run_dossier(missing)[2]["bilan"]["alertes"]
        self.assertTrue(any(x["article"] == "R241-31" and x["renvoi"] == "R241-29"
                            and x["statut"] == "abrogé" for x in broken))

    def test_comparison_requires_every_scenario(self):
        missing = deepcopy(self.dossier)
        missing["comparaison"][0]["scenarios"].pop("abolir-plafonds")
        with self.assertRaises(ValueError):
            self.run_dossier(missing)

    def test_explicit_corpus_build_accepts_a_refonte(self):
        html_data = data(corpus_file=CORPUS, reforms_file=DOSSIER)
        self.assertEqual(len(html_data["reformes"]["variantes"]), 3)
        self.assertNotIn("historique", html_data)
