from pathlib import Path
import unittest

from corpus import read
from regimes import analyze


HEADER = {"code":"LEGITEXT000000000910","titre":"Code fictif","snapshot":"2026-10-31"}


def row(i, text):
    return {"id":f"LEGIARTI{i:012}","code":HEADER["code"],"numero":f"R862-{i}",
            "debut":"2020-01-01","fin":None,"etat":"VIGUEUR","section":"Chapitre témoin",
            "fragments":[text]}


def obligation(i):
    return row(i, "I.-Tout opérateur doit tenir un registre.\nII.-Tout manquement aux dispositions du présent article est puni de l’amende prévue pour les contraventions de la deuxième classe.")


class RegimeTests(unittest.TestCase):
    def test_detects_and_moves_standalone_exception_in_other_code(self):
        rows = [obligation(1), row(2, "Les dispositions de l’article R. 862-1 ne sont pas applicables :\n1° Aux associations ;\n2° Aux bibliothèques.")]
        result = analyze(HEADER,rows)
        a = result["blocs"][0]
        self.assertEqual(a["article"], "R862-1")
        self.assertEqual({p["role"] for p in a["liens"]}, {"Exception","Sanction dans l’article"})
        self.assertEqual([x["numero"] for x in a["clarification"]["editions"]], ["R862-1","R862-2"])
        self.assertIn("III.-Les dispositions du présent article", a["clarification"]["editions"][0]["apres"])
        self.assertIsNone(a["clarification"]["editions"][1]["apres"])
        self.assertFalse(a["suppression"]["bilan"]["alertes"])
        self.assertEqual([x["numero"] for x in a["suppression"]["editions"]], ["R862-1","R862-2"])

    def test_shared_exception_stays_and_surfaces_as_unresolved(self):
        rows = [obligation(1), row(2, "Les dispositions des articles R. 862-1 et R. 862-3 ne sont pas applicables aux associations."), obligation(3)]
        a = next(b for b in analyze(HEADER, rows)["blocs"] if b["article"]=="R862-1")
        self.assertEqual([x["numero"] for x in a["suppression"]["editions"]], ["R862-1"])
        self.assertEqual(a["suppression"]["bilan"]["alertes"][0]["article"], "R862-2")

    def test_number_used_by_another_article_blocks_relocation(self):
        rows = [obligation(1), row(2, "Les dispositions de l’article R. 862-1 ne sont pas applicables aux associations."),
                row(3, "L’exemption est précisée à l’article R. 862-2.")]
        a=analyze(HEADER, rows)["blocs"][0]
        self.assertEqual(len(a["clarification"]["editions"]), 1)
        self.assertIn("voir l’article R. 862-2", a["clarification"]["editions"][0]["apres"])

    def test_no_guessing_from_range_or_external_code(self):
        rows = [obligation(1), obligation(2),
                row(3, "Les dispositions des articles R. 862-1 à R. 862-2 ne sont pas applicables aux associations."),
                row(4, "Les dispositions de l’article R. 862-1 du code des transports ne sont pas applicables aux associations.")]
        self.assertFalse(analyze(HEADER,rows)["blocs"])

    def test_real_route_snapshot_with_no_selected_chapter(self):
        root=Path(__file__).resolve().parents[1]
        d=analyze(*read(root/"donnees/route-2026-10-31.jsonl.gz"))
        self.assertEqual(d["articles_parcourus"],1174)
        top=d["blocs"][0]
        self.assertEqual(top["article"],"R413-5")
        self.assertEqual([x["numero"] for x in top["clarification"]["editions"]], ["R413-5","R413-6"])
        mixed=next(b for b in d["blocs"] if b["article"]=="R412-6-1")
        self.assertIn("R412-6-3", {x["article"] for x in mixed["suppression"]["bilan"]["alertes"]})
        self.assertNotIn("R412-6-3", {x["numero"] for x in mixed["suppression"]["editions"]})
