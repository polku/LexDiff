import unittest

from interface.carte import history, outline


class CarteTests(unittest.TestCase):
    def test_outline_preserves_dash_inside_a_label(self):
        self.assertEqual(outline("Partie législative - LIVRE Ier : Transport - distribution - Chapitre 1"),
                         ["Partie législative", "LIVRE Ier : Transport - distribution", "Chapitre 1"])

    def test_counts_only_real_change_boundaries(self):
        def row(i, text, start, end, state="MODIFIE"):
            return dict(id=f"LEGIARTI{i:012}", numero="L100-1", debut=start, fin=end, etat=state,
                        section="Partie législative", fragments=[text])
        d = history({"snapshot":"2025-01-01", "code":"LEGITEXT000023983208"},[
            row(1,"A B","2020-01-01","2021-01-01"),
            row(2,"A  B","2021-01-01","2022-01-01"),
            row(3,"B","2022-01-01","2023-01-01","ABROGE"),
            row(4,"C","2026-01-01","2999-01-01","VIGUEUR"),
        ])
        self.assertEqual(d["jours"], {"2020-01-01":1,"2022-01-01":1,"2023-01-01":1})
        self.assertEqual(d["articles"][0][2],0)
        self.assertEqual([e[1] for e in d["articles"][0][3]],["+","v","m","-"])
        self.assertEqual(d["articles"][0][3][2][3],["000000000003"])
