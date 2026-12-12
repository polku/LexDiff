from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from documenter import load, match, report
from test_comparer import A, B, AFTER, article, header

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = "économiser au moins 40 % en 2030"


def note(row, role, passage="I, 4°", anchor=ANCHOR):
    return {"code": row["code"], "version": row["id"], "passage": passage, "role": role,
            "ancre": anchor, "lecture": "Lecture manuelle.", "sources": ["https://example.test/texte"]}


class DocumenterTests(unittest.TestCase):
    def test_equal_number_different_roles_and_versioned_anchors(self):
        a = article(1, "1", f"Politique publique : {ANCHOR}. Puis le ministre rend un rapport annuel.")
        b = article(2, "2", f"Les entreprises doivent {ANCHOR}.", code=B)
        notes = [note(a, "objectif"), note(a, "rapport", "II", "le ministre rend un rapport annuel"),
                 note(b, "obligation")]
        r = match([(header([a]), [a]), (header([b], code=B, title="Autre code"), [b])], notes, AFTER)
        self.assertEqual([x["role"] for x in r["passages"]], ["objectif", "rapport", "obligation"])
        self.assertEqual(r["passages"][0]["ancre"], r["passages"][2]["ancre"])
        self.assertNotEqual(r["passages"][0]["position_normalisee"], r["passages"][1]["position_normalisee"])
        self.assertEqual(r["synthese"], {"rattachée": 3})
        self.assertIn("le ministre rend un rapport annuel", report(r))

    def test_missing_ambiguous_inactive_and_no_cross_code_fallback(self):
        a = article(1, "1", ANCHOR) | {"fragments": [ANCHOR, ANCHOR]}
        b = article(2, "2", ANCHOR, end=str(AFTER), state="MODIFIE")
        c = article(3, "3", "Texte différent.")
        notes = [note(a, "objectif"), note(b, "objectif"), note(c, "objectif"),
                 note(a | {"code": B}, "obligation"),
                 note(a | {"id": "LEGIARTI000000000250"}, "obligation")]
        r = match([(header([a, b, c]), [a, b, c])], notes, AFTER)["passages"]
        self.assertEqual([x["motif"] for x in r],
                         ["ancre ambiguë", "version non applicable à cette date dans le corpus",
                          "ancre introuvable", "code non chargé", "version absente de ce corpus"])
        self.assertTrue(all("role" not in p and "lecture" not in p for p in r))

    def test_cannot_join_fragments_to_fake_an_anchor(self):
        a = article(1, "1") | {"fragments": ["économiser au moins", "40 % en 2030"]}
        [r] = match([(header([a]), [a])], [note(a, "objectif")], AFTER)["passages"]
        self.assertEqual(r["motif"], "ancre introuvable")

    def test_invalid_source_and_duplicate_rejected(self):
        a = article(1, "1", ANCHOR)
        item = note(a, "objectif")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.json"
            for notes in ([item, item], [item | {"sources": ["javascript:alert(1)"]}], [item | {"role": "inconnu"}]):
                p.write_text(json.dumps(notes))
                with self.assertRaises(ValueError):
                    load(p)

    def test_real_energy_fixture_through_cli_missing_code_not_qualified(self):
        data = ROOT / "donnees" / "energie-2026-10-31.jsonl.gz"
        with tempfile.TemporaryDirectory() as d:
            js, md = Path(d) / "r.json", Path(d) / "r.md"
            cmd = [sys.executable, str(ROOT / "lexdiff.py"), "documenter", str(data),
                   "--date", "2026-10-31", "--annotations", str(ROOT / "exemples" / "annotations-clauses.json"),
                   "--json", str(js), "--rapport", str(md)]
            run = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            r = json.loads(js.read_text())
            self.assertEqual(r["synthese"], {"rattachée": 4, "non vérifiée": 2})
            self.assertEqual([p["role"] for p in r["passages"] if p["version"] == "LEGIARTI000047717642"],
                             ["objectif", "mise en œuvre", "rapport"])
            self.assertIn("471039", md.read_text())
            other = subprocess.run([*cmd[:-1], str(data)], capture_output=True, text=True)
            self.assertEqual(other.returncode, 2)
