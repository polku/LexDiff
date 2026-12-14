import unittest

from atelier import atelier
from sujets import analyse

H = {"code":"LEGITEXT000000000910","titre":"Code fictif","snapshot":"2026-10-31"}


def row(i,num,text,part,section):
    return {"id":f"LEGIARTI{i:012}","code":H["code"],"numero":num,
            "debut":"2020-01-01","fin":None,"etat":"VIGUEUR","section":
            f"Partie {part} - Livre I : Services - Titre II : Surveillance - Chapitre III : Registres - {section}",
            "fragments":[text]}


class AtelierTest(unittest.TestCase):
    def test_discovers_a_whole_subject_without_similar_texts(self):
        rows=[
            row(1,"L862-1","Tout opérateur doit tenir un registre nominatif.","législative","Section 1 : Principes"),
            row(2,"L862-2","Les associations sont dispensées de cette formalité.","législative","Section 2 : Dérogations"),
            row(3,"R862-1","Le préfet accorde l’autorisation administrative après la demande.","réglementaire","Section 3 : Procédure"),
            row(4,"R862-2","Le manquement est puni d’une amende.","réglementaire","Section 4 : Contrôle"),
        ]
        out=atelier(H,rows)
        t=out["sujets"][0]
        self.assertEqual(t["titre"],"Registres")
        self.assertEqual(t["nombre"],4)
        self.assertEqual(len(t["branches"]),4)
        self.assertEqual(out["renvois"],[])
        self.assertIn("Règle générale",t["roles"])
        self.assertIn("Exceptions et cas particuliers",t["roles"])
        self.assertIn("Sanctions et contrôle",t["roles"])

    def test_hors_sujet_references_are_not_added_to_the_core_count(self):
        paths=[["Partie législative","Titre I : Service","Chapitre II : Registres"],
               ["Partie législative","Titre I : Service","Chapitre IV : Sanctions"]]
        articles=[[str(i),str(i),0 if i<3 else 1,"Le manquement est puni d’une amende.",True] for i in range(4)]
        t=analyse(articles,paths,[(3,0,False)])[0]
        self.assertEqual(t["nombre"],3)
        self.assertEqual(t["rattaches"],[3])

    def test_sujets_tries_par_taille_avant_la_diversite_des_regimes(self):
        chemins=[
            ["Partie législative","Titre I : Service","Chapitre II : Grand périmètre"],
            *[["Partie législative","Titre I : Service","Chapitre IV : Petit périmètre",
               f"Section {i} : Dérogation {i}"] for i in range(1,4)],
        ]
        articles=[[str(i),str(i),0 if i<4 else i-3,
                   "Le préfet délivre une autorisation après la demande." if i>=4 else "Un registre est ouvert.",
                   True] for i in range(7)]
        sujets=analyse(articles,chemins,[(i,4,False) for i in range(4)])
        self.assertEqual([(t["titre"],t["nombre"]) for t in sujets],
                         [("Grand périmètre",4),("Petit périmètre",3)])
        self.assertEqual(len(sujets[1]["rattaches"]),4)
