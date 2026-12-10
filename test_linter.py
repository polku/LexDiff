from datetime import date
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from xml.sax.saxutils import escape

from linter import Article, CHAUFFAGE, ENERGIE, PENAL, audit, load, normalize, parse_xml

HERE = Path(__file__).resolve().parents[1]
AT = date(2026, 12, 9)


def xml(k=1, num="R241-28", content="", code=ENERGIE, start="2016-01-01",
        end="2999-01-01", state="VIGUEUR", sec=CHAUFFAGE, sec_end="2999-01-01"):
    ident = f"LEGIARTI{k:012}"
    return ident, f"""<ARTICLE><META><META_COMMUN><ID>{ident}</ID></META_COMMUN>
    <META_SPEC><META_ARTICLE><NUM>{num}</NUM><ETAT>{state}</ETAT><DATE_DEBUT>{start}</DATE_DEBUT>
    <DATE_FIN>{end}</DATE_FIN></META_ARTICLE></META_SPEC></META>
    <CONTEXTE><TEXTE cid="{code}"><TM><TITRE_TM id="{sec}" debut="2016-01-01" fin="{sec_end}">
    Section pilote</TITRE_TM></TM></TEXTE></CONTEXTE>
    <BLOC_TEXTUEL><CONTENU><p>{escape(content)}</p></CONTENU></BLOC_TEXTUEL></ARTICLE>""".encode()


def row(*args, **kw) -> Article:
    return parse_xml(xml(*args, **kw)[1])


def tar(path, entries):
    with tarfile.open(path, "w:gz") as f:
        for name, body in entries:
            m = tarfile.TarInfo(name)
            m.size = len(body)
            f.addfile(m, io.BytesIO(body))


class Audit(unittest.TestCase):
    def findings(self, text, *rows):
        src = row(content=text)
        return audit([src, *rows], AT, ENERGIE, CHAUFFAGE)[1]

    def test_internal_plural_spaced_and_external(self):
        findings = self.findings(
            "Les articles R. 241-26 et R. 241‑27. L’article 131-13 du code pénal.",
            row(2, "R241-26"), row(3, "R241-27"), row(4, "131-13", code=PENAL))
        self.assertEqual([(a.ref, a.status) for a in findings],
                         [("R241-26", "résolu"), ("R241-27", "résolu"), ("131-13", "résolu")])

    def test_outside_not_abrogated(self):
        cases = ["L’article R. 241-99.", "L’article R. 241-26 du code de commerce.",
                 "L’article R. 241-26 de la loi de 2010."]
        for sentence in cases:
            with self.subTest(sentence=sentence):
                self.assertEqual(self.findings(sentence, row(2, "R241-26"))[0].status, "hors corpus")

    def test_abrogated_explicit_and_version_expiry_not_enough(self):
        for state, expected in [("ABROGE", "abrogé"), ("MODIFIE", "hors corpus")]:
            with self.subTest(state=state):
                old = row(2, "R241-26", end="2023-01-01", state=state)
                self.assertEqual(self.findings("L’article R. 241-26.", old)[0].status, expected)

    def test_ambiguity_and_successor(self):
        old = row(2, "R241-26", end="2026-12-09", state="ABROGE")
        new = row(3, "R241-26", start="2026-12-09")
        same = row(4, "R241-26", start="2026-12-09")
        self.assertEqual(self.findings("L’article R. 241-26.", old, new)[0].targets, (new.url,))
        self.assertEqual(self.findings("L’article R. 241-26.", old, new, same)[0].status, "ambigu")

    def test_dates_and_section_moves(self):
        a = row(1, end="2021-01-01", state="MODIFIE")
        self.assertTrue(a.active_at(date(2020, 1, 1)))
        self.assertFalse(a.active_at(date(2021, 1, 1)))
        a = row(2, sec_end="2021-01-01")
        self.assertEqual(audit([a], AT, ENERGIE, CHAUFFAGE)[0], [])
        self.assertEqual(audit([a], AT, ENERGIE, "")[0], [a])

    def test_mentions_not_legal_status_and_ranges_only_bounds(self):
        fs = self.findings("Après avis du Comité consultatif de l’utilisation de l’énergie. "
                           "Les articles R. 241-25 à R. 241-29.")
        self.assertEqual([f.ref for f in fs[:2]], ["R241-25", "R241-29"])
        self.assertTrue(all("bornes" in f.detail for f in fs[:2]))
        self.assertEqual(fs[2].status, "mention à vérifier")

    def test_entity_rejected_and_normalization(self):
        self.assertEqual(normalize("R. 241 ‑ 29 ‑ 1"), "R241-29-1")
        with self.assertRaises(ValueError):
            parse_xml(b'<!DOCTYPE x [<!ENTITY z "abc">]><x/>')

    def test_source_archive_deltas_and_cli(self):
        with tempfile.TemporaryDirectory() as td:
            stock, delta = Path(td)/"stock.tar.gz", Path(td)/"delta.tar.gz"
            one, raw = xml(1, content="L’article R. 241-26.")
            two, tgt = xml(2, num="R241-26")
            tar(stock, [(one+".xml", raw), (two+".xml", tgt)])
            tar(delta, [("liste_suppression_legi.dat", ("/path/"+two+"\n").encode())])
            self.assertEqual(len(load([stock, delta], {ENERGIE})), 1)
            cp = subprocess.run([sys.executable, str(HERE/"linter.py"), str(stock), str(delta),
                                 "--date", str(AT), "--format", "json"], check=True,
                                capture_output=True, text=True)
            out = json.loads(cp.stdout)
            self.assertEqual(out["constats"][0]["status"], "hors corpus")
            cp = subprocess.run([sys.executable, str(HERE/"linter.py"), str(stock),
                                 "--date", "1900-01-01"], capture_output=True, text=True)
            self.assertEqual(cp.returncode, 2)
            self.assertIn("aucun article", cp.stderr)

    def test_native_dila_articles(self):
        path = HERE/"exemples"/"legi-delta-natif-extrait.tar.gz"
        rows = load([path], {ENERGIE})
        self.assertEqual(len(rows), 28)
        self.assertTrue(all(a.id.startswith("LEGIARTI") and a.text for a in rows))
        pilot, findings = audit(rows, AT, ENERGIE, "")
        self.assertTrue(pilot)
        self.assertTrue(any(f.status == "hors corpus" for f in findings))

    @unittest.skipUnless((HERE/"exemples"/"legi-pilote.tar.gz").exists(), "extrait officiel non installé")
    def test_pilot_official_bundle(self):
        path = HERE/"exemples"/"legi-pilote.tar.gz"
        rows = load([path], {ENERGIE, PENAL})
        pilot, findings = audit(rows, AT, ENERGIE, CHAUFFAGE)
        self.assertEqual({a.num for a in pilot}, {"R241-25", "R241-26", "R241-27", "R241-28", "R241-29", "R241-29-1"})
        self.assertTrue(any(f.article=="R241-28" and f.status=="mention à vérifier" for f in findings))
        self.assertTrue(any(f.article=="R241-29-1" and f.ref=="131-13" and f.status=="résolu" for f in findings))


if __name__ == "__main__":
    unittest.main()
