from datetime import date
import unittest

from generer import propose, run

DATE = date(2026, 10, 31)
CID = "LEGITEXT000000000910"
HEAD = {"code":CID, "titre":"Code témoin", "snapshot":str(DATE)}
FINE = "Le fait de contrevenir aux dispositions du présent article est puni de l'amende prévue pour les contraventions de la deuxième classe."


def row(i, text=FINE, scope="Chapitre premier", **extra):
    return {"id":f"LEGIARTI{i:012}", "code":CID, "numero":f"R862-{i}",
            "debut":"2020-01-01", "fin":None, "etat":"VIGUEUR", "section":scope,
            "fragments":[f"Obligation distincte {i}.\n{text}"], **extra}


class GenerateTest(unittest.TestCase):
    def test_from_scratch_on_an_unknown_code(self):
        rows = [row(3), row(2), row(1), row(4, scope="Chapitre II")]
        result = run(HEAD, rows)
        self.assertEqual(result["articles_parcourus"], 4)
        self.assertEqual(len(result["variantes"]), 1)
        v = result["variantes"][0]
        self.assertFalse(v["bilan"]["alertes"])
        self.assertIn("R. 862-1, R. 862-2 ou R. 862-3", v["editions"][0]["apres"])
        self.assertNotIn(FINE, v["editions"][1]["apres"])
        self.assertIn("Obligation distincte 2.", v["editions"][1]["apres"])
        self.assertNotIn("R862-4", {e["numero"] for e in v["editions"]})

    def test_does_not_group_near_matches_and_separate_scopes(self):
        result = propose(HEAD, [row(1), row(2, FINE.replace("deuxième", "troisième")),
                                row(3, scope="Chapitre II")], DATE)
        self.assertEqual(result["variantes"], [])

    def test_does_not_move_a_clause_with_later_relative_references(self):
        rows = [row(1), row(2, FINE+"\nL’alinéa précédent s’applique sans préjudice d’autres dispositions.")]
        self.assertEqual(propose(HEAD, rows, DATE)["variantes"], [])

    def test_leaves_aggravated_offences_and_following_penalties_alone(self):
        for sequel in ("Toutefois, ce fait est puni d’une autre amende.",
                       "Cette contravention entraîne un retrait de points."):
            d = propose(HEAD, [row(1), row(2, FINE+"\n"+sequel)], DATE)
            self.assertEqual(d["variantes"], [])
            self.assertEqual(d["clauses_ecartees"], 1)


class NativeRouteTest(unittest.TestCase):
    def test_from_the_entire_snapshot_without_edit_input(self):
        from pathlib import Path
        from interface.construire import data
        root = Path(__file__).resolve().parents[1]
        p = data(corpus_file=root / "donnees/route-2026-10-31.jsonl.gz", automatic=True)
        generated = p["propositions_auto"]
        self.assertEqual(generated["articles_parcourus"], 1174)
        self.assertEqual(len(generated["variantes"]), 8)
        self.assertEqual(generated["clauses_ecartees"], 22)
        source_articles = {x["numero"] for v in generated["variantes"] for x in v["editions"]}
        self.assertIn("R414-5", source_articles)
        self.assertNotIn("R412-6-1", source_articles)  # Its supplementary penalties depend on the fine clause.
        self.assertNotIn("R412-25", source_articles)  # Its snow/ice exception depends on the preceding clause.
        self.assertNotIn("reformes", p)
