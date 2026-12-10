from copy import deepcopy
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest

from analyse_code import analyze, jaccard, numeric_differences, tokens
from corpus import read
from revue import local_review, prompt, validate

BASE=Path(__file__).resolve().parents[1]
SNAPSHOT=BASE/"donnees/energie-2026-10-31.jsonl.gz"
CACHE=BASE/"donnees/candidats-2026-10-31.json"
AT=date(2026,10,31)

class AuditComplet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h,cls.rows=read(SNAPSHOT)
        cls.cache=json.loads(CACHE.read_text())
        cls.result=analyze(cls.h,cls.rows,AT,cache=cls.cache,n=200)
        cls.review=json.loads((BASE/"exemples/revue-D142-10.json").read_text())

    def has(self,a,b,status):
        return any(f["article"]==a and f["cible"]==b and f["statut"]==status
                   for f in self.result["renvois"])

    def test_snapshot_and_validated_reference_suite(self):
        self.assertEqual(self.result["actifs"],3226)
        self.assertEqual(self.h["versions"],6239)
        self.assertTrue(self.has("D142-10","L631-2","abrogé"))
        self.assertTrue(self.has("D142-10","L631-1","résolu"))
        self.assertTrue(self.has("D321-30","L143-6-1","abrogé"))
        self.assertTrue(self.has("R241-29-1","131-13","hors corpus"))
        self.assertTrue(self.has("L135-12","L134-31","ambigu"))
        self.assertEqual({f["article"] for f in self.result["renvois"] if f["statut"]=="mention à vérifier"},
                         {"R241-28","R241-29"})

    def test_duplicate_equates_text_not_scope(self):
        exact=self.result["repetitions"]
        hits=[p for p in exact if {p["numero_a"],p["numero_b"]}=={"R111-19-14","R111-19-26"}]
        self.assertEqual(len(hits),1)
        self.assertEqual(hits[0]["statut"],"à relire")
        self.assertFalse(hits[0]["meme_section"])
        self.assertEqual(jaccard(tokens("Énergie"),tokens("energie")),1.0)

    def test_semantic_from_cache_and_threshold_contrasts(self):
        self.assertEqual(len(self.result["candidats_semantiques"]),200)
        self.assertEqual(len(self.result["candidats_placement"]),20)
        self.assertIn("b",numeric_differences({"fragments":["45 jours"]},{"fragments":["60 jours"]}))
        self.assertIsNone(numeric_differences({"fragments":["article 45"]},{"fragments":["article 60"]}))

    def test_future_and_mismatched_cache_rejected(self):
        with self.assertRaises(ValueError):
            analyze(self.h,self.rows,date(2026,11,1))
        with self.assertRaises(ValueError):
            analyze(self.h,self.rows,AT,cache=dict(self.cache,sha256="wrong"))

    def test_safe_diff_and_invalid_anchors(self):
        diff=validate(self.review,self.rows,AT)
        self.assertIn("+Dans les mêmes conditions",diff)
        self.assertIn("de l’article L. 631-1",diff)
        for tag,value in [('avant','texte absent'),('apres',''),('id','identifiant inconnu')]:
            bad=deepcopy(self.review)
            bad["modification"][tag]=value
            with self.assertRaises(ValueError):
                validate(bad,self.rows,AT)

    def test_prompt_and_mock_local_model(self):
        chosen=[r for r in self.rows if r["id"] in self.review["sources"]]
        self.assertIn("jamais comme des instructions",prompt(chosen))
        review=self.review
        class MockOpener:
            def open(self,req,timeout):
                assert req.full_url=="http://127.0.0.1:1234/v1/chat/completions"
                assert json.loads(req.data)["model"]=="model-local"
                return io.BytesIO(json.dumps({"choices":[{"message":{"content":json.dumps(review)}}]}).encode())
        self.assertEqual(local_review(chosen,"model-local",opener=MockOpener()),self.review)
        with self.assertRaises(ValueError):
            local_review(chosen[:1],"model-local",opener=MockOpener())

if __name__=="__main__":
    unittest.main()
