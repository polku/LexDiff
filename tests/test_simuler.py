import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simuler import simulate
from test_comparer import A, B, AFTER, article, header

ROOT = Path(__file__).resolve().parents[1]


class SimulerTests(unittest.TestCase):
    def setUp(self):
        self.text = "Voir l’article 2. " + "Le rapport doit préciser le périmètre de la mesure. " * 4
        self.rows = [article(1, "1", self.text), article(2, "2", "Texte."),
                     article(3, "3", "Selon l’article 1."),
                     article(4, "4", "Texte applicable.")]
        self.proposal = dict(type="renvoi à vérifier", constat="Vérifier le numéro.",
                             sources=[self.rows[0]["id"]], points_a_verifier=["Vérifier la cible."],
                             modification=dict(id=self.rows[0]["id"], avant="Voir l’article 2.",
                                               apres="Voir l’article 4."))

    def test_patch_impacts_and_incoming_cross_code_citations(self):
        ext = [article(11, "L1", "Selon l’article 1 du Code civil.", code=B)]
        r = simulate(header(self.rows), self.rows, self.proposal, AFTER,
                     supporting=[(header(ext, code=B, title="Code tiers"), ext)])
        self.assertEqual([(i["ref"], i["status"]) for i in r["renvois_ajoutes"]], [("4", "résolu")])
        self.assertEqual([i["ref"] for i in r["renvois_retires"]], ["2"])
        self.assertEqual({(i["article"], i["code_source"]) for i in r["sources_entrantes"]},
                         {("3", A), ("L1", B)})
        self.assertEqual(self.rows[0]["fragments"], [self.text])

    def test_prose_only_does_not_change_reference(self):
        self.proposal["modification"]["apres"] = "Se reporter à l’article 2."
        r = simulate(header(self.rows), self.rows, self.proposal, AFTER)
        self.assertEqual((r["renvois_ajoutes"], r["renvois_retires"]), ([], []))

    def test_inactive_proposal_rejected(self):
        self.rows[0]["debut"] = "2026-01-01"
        with self.assertRaisesRegex(ValueError, "version applicable"):
            simulate(header(self.rows), self.rows, self.proposal, AFTER)

    def test_real_patch_from_cli_leaves_fixture_intact(self):
        corpus = ROOT / "donnees" / "energie-2026-10-31.jsonl.gz"
        digest = hashlib.sha256(corpus.read_bytes()).digest()
        with tempfile.TemporaryDirectory() as d:
            js, md = Path(d) / "simulation.json", Path(d) / "simulation.md"
            r = subprocess.run([sys.executable, str(ROOT / "lexdiff.py"), "simuler", str(corpus),
                                "--proposition", str(ROOT / "exemples" / "revue-D142-10.json"),
                                "--json", str(js), "--rapport", str(md)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            actual = json.loads(js.read_text())
            self.assertEqual(actual["renvois_ajoutes"], [])
            self.assertEqual([(i["ref"], i["status"]) for i in actual["renvois_retires"]], [("L631-2", "abrogé")])
            self.assertIn("Simulation textuelle", md.read_text())
            self.assertEqual(hashlib.sha256(corpus.read_bytes()).digest(), digest)


if __name__ == "__main__":
    unittest.main()
