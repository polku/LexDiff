from datetime import date
import unittest

from atelier import atelier
from regimes import analyze


H = {"code":"LEGITEXT000000000910","titre":"Code fictif","snapshot":"2026-10-31"}


def row(i,text,section):
    return {"id":f"LEGIARTI{i:012}","code":H["code"],"numero":f"R862-{i}",
            "debut":"2020-01-01","fin":None,"etat":"VIGUEUR","section":"Livre premier - "+section,"fragments":[text]}


class AtelierTest(unittest.TestCase):
    def test_graph_discovery_needs_no_query_and_no_repeal_scenario(self):
        rows = [row(1,"Tout opérateur doit tenir un registre.","Section 1 : Registre"),
                row(2,"Les dispositions de l’article R. 862-1 ne sont pas applicables aux associations.","Section 2 : Exceptions")]
        blocks = analyze(H, rows, simulate_deletion=False)
        self.assertNotIn("suppression", blocks["blocs"][0])
        self.assertEqual(blocks["blocs"][0]["dispositions_dediees"], ["R862-2"])
        out=atelier(H,rows,blocks,{})
        self.assertEqual(len(out["articles"]),2)
        self.assertEqual(out["renvois"], [(1,0,False)])
        self.assertEqual(out["pistes"][0]["numero"],"R862-1")
        self.assertTrue(out["pistes"][0]["preuves"][0][2].startswith("Les dispositions"))

    def test_similar_words_alone_do_not_create_a_discovery_card(self):
        rows=[row(1,"Un registre est ouvert au public.","Section 1 : Registre"),
              row(2,"Un registre est tenu sur place.","Section 1 : Registre")]
        self.assertEqual(atelier(H,rows,{}, {})["pistes"], [])
