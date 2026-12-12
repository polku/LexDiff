from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from comparer import compare, html_report, report
from corpus import read
from echeances import load
from test_comparer import A, B, article, header

ROOT = Path(__file__).resolve().parents[1]
BEFORE, CUTOFF = date(2024, 12, 30), date(2025, 1, 1)


class EcheancesTests(unittest.TestCase):
    def test_exact_date_code_version_and_raw_metadata(self):
        rows = [article(1, "1", "Voir l’article 2."),
                article(2, "2", "Cible.", end="2025-01-01", state="ABROGE"),
                article(3, "3", "Toujours applicable.")]
        box = {"date": str(CUTOFF), "motif": "Disposition transitoire.", "sources": ["https://example.test/fin"]}
        notes = {(A, rows[0]["id"]): box, (B, rows[2]["id"]): box}
        base = compare(header(rows), rows, BEFORE, CUTOFF)
        self.assertNotIn("ecarts_statut_source", base)
        self.assertEqual(len(base["renvois"]), 1)
        pre = compare(header(rows), rows, BEFORE, date(2024, 12, 31), lifecycle=notes)
        self.assertEqual(pre["ecarts_statut_source"], [])
        r = compare(header(rows), rows, BEFORE, CUTOFF, lifecycle=notes)
        [e] = r["ecarts_statut_source"]
        self.assertEqual(e["dates_en_ecart"], [str(CUTOFF)])
        self.assertEqual(e["etat_corpus"], "VIGUEUR")
        self.assertIsNone(e["fin_corpus"])
        self.assertEqual(r["actifs_apres"], base["actifs_apres"])
        self.assertEqual(r["articles"], base["articles"])
        self.assertEqual(r["renvois"], [])
        self.assertEqual(r["renvois_source_a_verifier"][0]["apres"]["status"], "abrogé")
        for text in (html_report(r), report(r)):
            self.assertIn("https://example.test/fin", text)
            self.assertIn("source à vérifier", text)

    def test_no_alarm_when_corpus_has_matching_end_date(self):
        rows = [article(1, "1", "Disposition.", end=str(CUTOFF), state="ABROGE"),
                article(2, "2", "Applicabilité maintenue.")]
        notes = {(A, rows[0]["id"]): {"date": str(CUTOFF), "motif": "Fin prévue.", "sources": ["https://example.test"]}}
        r = compare(header(rows), rows, BEFORE, CUTOFF, lifecycle=notes)
        self.assertEqual(r["ecarts_statut_source"], [])

    def test_reject_duplicate_invalid_id_and_unsafe_source(self):
        good = {"code": A, "versions": [article(1, "1")["id"]], "date": str(CUTOFF),
                "motif": "Échéance.", "sources": ["https://example.test"]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.json"
            for records in ([good, good], [good | {"versions": ["123"]}],
                            [good | {"sources": ["javascript:alert(1)"]}],
                            [good | {"date": "2025-02-31"}]):
                p.write_text(json.dumps(records))
                with self.assertRaises(ValueError):
                    load(p)

    def test_real_energy_fixture_keeps_two_cases_separate(self):
        path = ROOT / "donnees" / "energie-2026-10-31.jsonl.gz"
        h, rows = read(path)
        notes = load(ROOT / "exemples" / "echeances-energie.json")
        r = compare(h, rows, date(2026, 8, 15), date(2026, 8, 19), lifecycle=notes)
        self.assertEqual(len(r["ecarts_statut_source"]), 7)
        self.assertIn(("D321-30", "L143-6-1"), [(i["article"], i["cible"]) for i in r["renvois"]])
        self.assertNotIn("R143-5", [i["article"] for i in r["renvois"]])
        [separated] = r["renvois_source_a_verifier"]
        self.assertEqual((separated["article"], separated["cible"]), ("R143-5", "L143-6-1"))
