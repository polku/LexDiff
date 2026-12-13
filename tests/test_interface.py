import json
import re
import unittest

from interface.construire import data, render


class InterfaceTests(unittest.TestCase):
    def test_real_demo_uses_source_backed_inputs(self):
        payload = data()
        self.assertEqual(payload["historique"]["actifs_apres"], 3226)
        acts = payload["couplage"]
        self.assertFalse(acts["extrait"])
        self.assertEqual(acts["actifs_corpus"], 3226)
        self.assertEqual(acts["actifs_retrouves"], acts["actifs_corpus"])
        self.assertGreater(acts["versions"], 6000)
        self.assertGreater(len(acts["groupes"]), 1)
        self.assertTrue(all(s["id"].startswith("JORFTEXT") for p in acts["paires"] for s in p["sources"]))
        self.assertEqual({r["article"]: bool(r.get("ecart_source")) for r in payload["lifecycle"]["renvois"]},
                         {"R143-5": True, "D321-30": False})
        self.assertEqual(payload["proposition"]["retire"], ["L631-2"])
        self.assertEqual(payload["revue"]["total"], len(payload["revue"]["pistes"]))

    def test_exploration_and_actions_have_separate_top_level_entries(self):
        html = render({"carte": {}})
        panel = html.index('id="panel"')
        self.assertLess(html.index('data-workspace="explorer"'), panel)
        self.assertLess(html.index('data-workspace="actions"'), panel)
        self.assertIn('aria-label="Vues d’exploration"', html)
        self.assertNotIn('id="analyses"', html)

    def test_visual_grouping_comes_from_observed_acts_only(self):
        html = render({"carte": {}})
        self.assertIn("Matrice des textes modificateurs communs", html)
        self.assertNotIn("atlas-clusters", html)
        self.assertNotIn("Dates d’effet communes", html)
        self.assertIn("Historique de l’article", html)

    def test_standalone_html_serializes_literal_text_safely(self):
        payload = {"texte": "</script><img src=x onerror=alert(1)> é"}
        content = render(payload)
        match = re.search(r'<script type="application/json" id="data">(.*?)</script>', content, re.S)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), payload)
        self.assertNotIn("<img src=x", content)
        self.assertNotIn("<script src=", content)
        self.assertNotIn('rel="stylesheet"', content)

    def test_compact_html_uses_a_standalone_lossless_payload(self):
        import base64
        import gzip

        payload = {"texte": "</script>é\n", "versions": list(range(500))}
        html = render(payload, compact=True)
        match = re.search(r'<script type="application/json" id="data" data-encoding="gzip-base64">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(gzip.decompress(base64.b64decode(match[1]))), payload)
        self.assertIn('new DecompressionStream("gzip")', html)
        self.assertNotIn("<script src=", html)

    def test_another_code_gets_the_same_historical_entry_point(self):
        from datetime import date
        from pathlib import Path

        file = Path(__file__).resolve().parents[1] / "donnees/route-2026-10-31.jsonl.gz"
        d = data(corpus_file=file, compare_since=date(2025, 1, 1))
        self.assertEqual(d["historique"]["actifs_apres"], 1174)
        self.assertEqual(d["historique"]["avant"], "2025-01-01")
