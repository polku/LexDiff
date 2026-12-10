import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lexdiff import save_corpus
from test_comparer import AFTER, article, header
from trier import rank, skeleton

ROOT = Path(__file__).resolve().parents[1]
RULE = "Le tarif dû pour la mise à disposition du document par le service est fixé à {}."


def entry(n, text, section="Section A", **kwargs):
    return article(n, str(n), text, section=section, **kwargs)


class TriRevueTests(unittest.TestCase):
    def rank_rows(self, rows, **kwargs):
        return rank(header(rows), rows, AFTER, **kwargs)

    def test_numeric_pair_explains_alignment_and_keeps_version_links(self):
        rows = [entry(1, RULE.format("1 000 €")), entry(2, RULE.format("1 500 euros"))]
        [piste] = self.rank_rows(rows)["pistes"]
        self.assertEqual(piste["categorie"], "écart chiffré à comparer")
        self.assertEqual(piste["priorite"], "haute")
        self.assertEqual(piste["ecarts"], [{"a": "1 000 €", "b": "1 500 euros", "unite": "€"}])
        self.assertTrue(piste["a"]["url"].endswith(rows[0]["id"]))
        self.assertIn("1 500 euros", piste["b"]["extrait"])
        self.assertEqual(self.rank_rows(rows), self.rank_rows(rows[::-1]))

    def test_same_text_other_section_is_reviewed_for_scope(self):
        text = "Le registre des décisions est conservé par le secrétariat et transmis à l’organisme de contrôle."
        rows = [entry(1, text), entry(2, text), entry(3, text, section="Section B")]
        r = self.rank_rows(rows)
        self.assertEqual(r["synthese"], {"répétition textuelle": 1, "périmètre à comparer": 2})
        self.assertEqual(r["pistes"][0]["priorite"], "haute")
        self.assertEqual(r["pistes"][1]["priorite"], "basse")
        self.assertIn("sections différentes dans le corpus", r["pistes"][1]["alertes_perimetre"])
        only = self.rank_rows(rows, top=1, categories=["périmètre à comparer"])
        self.assertEqual((only["total"], only["total_filtre"], len(only["pistes"])), (3, 2, 1))

    def test_exception_associated_with_semantic_pair_is_downgraded(self):
        rows = [entry(1, RULE.format("100 €")), entry(2, RULE.format("300 €") + " Par dérogation, ce tarif vise la Corse.")]
        h = header(rows)
        cache = dict(date=str(AFTER), sha256=h["sha256"],
                     candidats=[dict(a=rows[0]["id"], b=rows[1]["id"], score=.95, methode="test")])
        [without_model] = self.rank_rows(rows)["pistes"]
        self.assertEqual(without_model["categorie"], "périmètre à comparer")
        [piste] = self.rank_rows(rows, cache=cache)["pistes"]
        self.assertEqual((piste["categorie"], piste["priorite"]), ("périmètre à comparer", "basse"))
        self.assertIn("exception ou réserve (B)", piste["alertes_perimetre"])
        self.assertEqual(piste["ecarts"], [{"a": "100 €", "b": "300 €", "unite": "€"}])
        self.assertEqual(piste["similarite"]["score"], .95)
        with self.assertRaisesRegex(ValueError, "instantané|date différente"):
            self.rank_rows(rows, cache=cache | {"date": "2024-01-01"})

    def test_semantic_pair_keeps_unaligned_amounts_as_weak_signal(self):
        rows = [entry(1, RULE.format("100 €")),
                entry(2, "Le plafond de remboursement alloué à l’établissement est plafonné à 300 euros.")]
        h = header(rows)
        cache = dict(date=str(AFTER), sha256=h["sha256"],
                     candidats=[dict(a=rows[0]["id"], b=rows[1]["id"], score=.95, methode="test")])
        [piste] = self.rank_rows(rows, cache=cache)["pistes"]
        self.assertEqual(piste["categorie"], "périmètre à comparer")
        self.assertEqual(piste["priorite"], "basse")
        self.assertEqual(piste["ecarts"], [])
        self.assertEqual(piste["valeurs_non_alignees"], [{"a": ["100 €"], "b": ["300 euros"], "unite": "€"}])

    def test_partial_match_preserves_surrounding_scope(self):
        rows = [entry(1, RULE.format("100 €") + " Le registre est tenu sur place et envoyé au service."),
                entry(2, RULE.format("200 €") + " Le registre est tenu sur place et envoyé au secrétariat."),
                entry(3, RULE.format("300 €") + " Par dérogation, la règle vise les communes.",
                      section="Section B")]
        r = self.rank_rows(rows)
        got = {(p["a"]["numero"], p["b"]["numero"]): p for p in r["pistes"]}
        self.assertEqual(got["1", "2"]["priorite"], "moyenne")
        self.assertEqual(got["1", "3"]["categorie"], "périmètre à comparer")
        self.assertIn("le reste du texte n’est pas identique", got["1", "3"]["motifs"][0])

    def test_negation_units_and_inactive_versions_not_numeric_matches(self):
        rows = [entry(1, RULE.format("100 €")), entry(2, RULE.format("100 jours")),
                entry(3, RULE.format("200 €").replace("est fixé", "n’est pas fixé")),
                entry(4, RULE.format("300 €"), end="2025-01-01", state="ABROGE"),
                entry(5, RULE.format("100,00 euros"))]
        self.assertEqual(self.rank_rows(rows)["pistes"], [])
        for text in ("de 10 à 20 jours.", "au plus 1.500 euros.", "une puissance de 30 mW."):
            with self.subTest(text=text):
                self.assertEqual(skeleton(text)[1], [])

    def test_cap_discloses_group_without_false_flags(self):
        rows = [entry(i, RULE.format("100 €")) for i in range(1, 42)]
        r = self.rank_rows(rows)
        self.assertEqual(r["total"], 0)
        self.assertEqual(r["groupes_plafonnes"], {"texte": 1, "quantités": 0, "clauses": 0})

    def test_cli_date_provenance_json_markdown_and_overwrite_guard(self):
        rows = [entry(1, RULE.format("100 €")), entry(2, RULE.format("200 €"))]
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            p, js, md = (base / x for x in ("code.jsonl.gz", "tri.json", "tri.md"))
            save_corpus(p, header(rows), rows)
            args = [sys.executable, str(ROOT / "lexdiff.py"), "trier", str(p),
                    "--json", str(js), "--rapport", str(md)]
            r = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            actual = json.loads(js.read_text())
            self.assertEqual(actual["provenance"]["code"], header(rows)["code"])
            self.assertIn("100 € / 200 €", md.read_text())
            self.assertIn("Il ne déclare ni contradiction", md.read_text())
            self.assertEqual(subprocess.run([*args[:-1], str(p)], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
