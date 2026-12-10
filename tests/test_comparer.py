from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from comparer import compare, html_report
from lexdiff import save_corpus

A = "LEGITEXT000006070721"
B = "LEGITEXT000006074228"
BEFORE, AFTER = date(2024, 1, 1), date(2025, 1, 1)


def article(n, num, text="", *, code=A, start="2020-01-01", end=None,
            state="VIGUEUR", section="", paths=()):
    return dict(id=f"LEGIARTI{n:012}", code=code, numero=num, debut=start, fin=end,
                etat=state, section=section, sections_cids=paths, fragments=[text])


def header(rows, *, code=A, title="Code civil"):
    return dict(code=code, titre=title, source="https://example.test/legi",
                sha256="0" * 64, snapshot="2025-01-01", versions=len(rows))


class ComparerTests(unittest.TestCase):
    def compare_rows(self, rows, **kwargs):
        return compare(header(rows), rows, BEFORE, AFTER, **kwargs)

    def test_compare_additions_removals_revisions_and_metadata(self):
        rows = [article(1, "1er", "Seuil de 10 €.", end="2025-01-01", state="MODIFIE"),
                article(2, "1", "Seuil de 15 €.", start="2025-01-01"),
                article(3, "2", "Texte sortant.", end="2025-01-01", state="TRANSFERE"),
                article(4, "3", "Texte entrant.", start="2025-01-01"),
                article(5, "4", "Texte identique.", end="2025-01-01", state="MODIFIE"),
                article(6, "4", "Texte    identique.", start="2025-01-01"),
                article(7, "5", "Texte fixe.", paths=[
                    ("ancienne", None, "2025-01-01"), ("nouvelle", "2025-01-01", None)])]
        result = self.compare_rows(rows)
        got = {c["numero"]: c for c in result["articles"]}
        self.assertEqual(got["1"]["champs"], ["texte", "version"])
        self.assertIn("-Seuil de 10 €.", got["1"]["diff"])
        self.assertEqual(got["2"]["type"], "disparition")
        self.assertEqual(got["3"]["type"], "apparition")
        self.assertEqual(got["4"]["type"], "version seule")
        self.assertEqual(got["5"]["champs"], ["section"])

    def test_no_guess_when_number_ambiguous(self):
        rows = [article(1, "1"), article(2, "2", end="2025-01-01", state="MODIFIE"),
                article(3, "2", start="2025-01-01"), article(4, "2", start="2025-01-01")]
        [change] = self.compare_rows(rows)["articles"]
        self.assertEqual(change["type"], "appariement incertain")
        self.assertIsNone(change["apres"])
        self.assertEqual(len(change["candidats_apres"]), 2)

    def test_local_and_incoming_cross_code_citations(self):
        rows = [article(1, "1", "Selon l’article 2."),
                article(2, "2", "Fin de la disposition.", end="2025-01-01", state="ABROGE"),
                article(3, "3", "Renvoi à l’article 4."),
                article(4, "4", "Ancienne disposition.", end="2025-01-01", state="MODIFIE"),
                article(5, "4", "Nouvelle disposition.", start="2025-01-01")]
        ext = [article(11, "L1", "Voir l’article 2 du Code civil.", code=B),
               article(12, "L2", "Voir l’article 2.", code=B),
               article(13, "2", "Homonyme toujours actif.", code=B)]
        r = self.compare_rows(rows, supporting=[(header(ext, code=B, title="Code tiers"), ext)])
        self.assertEqual([(i["article"], i["apres"]["status"]) for i in r["renvois"]],
                         [("1", "abrogé"), ("L1", "abrogé"), ("3", "résolu")])
        self.assertEqual(r["renvois"][1]["source_code"], B)
        self.assertEqual(r["renvois"][2]["apres"]["targets"][0].split("/")[-1], rows[4]["id"])

    def test_not_assuming_abrogation_or_comparing_edited_source(self):
        rows = [article(1, "1", "Voir l’article 2."),
                article(2, "2", end="2025-01-01", state="MODIFIE"),
                article(3, "3", "Voir l’article 2.", end="2025-01-01", state="MODIFIE"),
                article(4, "3", "Voir l’article 2.", start="2025-01-01")]
        [ref] = self.compare_rows(rows)["renvois"]
        self.assertEqual(ref["article"], "1")
        self.assertEqual(ref["apres"]["status"], "hors corpus")

    def test_guards(self):
        rows = [article(1, "1")]
        h = header(rows)
        for args in [(AFTER, BEFORE), (BEFORE, date(2025, 1, 2)), (date(1910, 1, 1), AFTER)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                compare(h, rows, *args)
        with self.assertRaises(ValueError):
            self.compare_rows(rows, supporting=[(h, rows)])

    def test_cli_writes_three_formats_and_escapes_text(self):
        rows = [article(1, "1", "Avant.", end="2025-01-01", state="MODIFIE"),
                article(2, "1", "<script>exemple</script>", start="2025-01-01")]
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            p, js, md, html = [base / x for x in ("code.jsonl.gz", "out.json", "out.md", "out.html")]
            save_corpus(p, header(rows), rows)
            command = [sys.executable, str(Path(__file__).resolve().parents[1] / "lexdiff.py"),
                       "comparer", str(p), "--avant", str(BEFORE), "--apres", str(AFTER),
                       "--json", str(js), "--rapport", str(md), "--html"]
            r = subprocess.run([*command, str(html)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(js.read_text())["synthese"], {"modification": 1})
            self.assertIn("+<script>exemple</script>", md.read_text())
            self.assertIn("&lt;script&gt;exemple&lt;/script&gt;", html.read_text())
            self.assertNotIn("<script>", html.read_text())
            reject = subprocess.run([*command, str(p)], capture_output=True, text=True)
            self.assertEqual(reject.returncode, 2)
            self.assertEqual(p.read_bytes()[:2], b"\x1f\x8b")


if __name__ == "__main__":
    unittest.main()
