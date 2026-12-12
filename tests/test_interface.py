import json
import re
import unittest

from interface.construire import data, render


class InterfaceTests(unittest.TestCase):
    def test_real_demo_uses_source_backed_inputs(self):
        payload = data()
        self.assertEqual(payload["historique"]["actifs_apres"], 3226)
        self.assertEqual(payload["couplage"]["versions"], 28)
        self.assertEqual(len(payload["couplage"]["groupes"]), 1)
        self.assertEqual({r["article"]: bool(r.get("ecart_source")) for r in payload["lifecycle"]["renvois"]},
                         {"R143-5": True, "D321-30": False})
        self.assertEqual(payload["proposition"]["retire"], ["L631-2"])
        self.assertEqual(payload["revue"]["total"], len(payload["revue"]["pistes"]))

    def test_atlas_is_the_primary_view_and_extra_analyses_are_collapsed(self):
        html = render({"carte": {}})
        panel = html.index('id="panel"')
        more = html.index('<details id="analyses"')
        self.assertLess(panel, more)
        self.assertNotIn('class="tabs"', html)
        self.assertIn('Rechercher un article', html)
        self.assertIn('Voir l’exemple', html)

    def test_standalone_html_serializes_literal_text_safely(self):
        payload = {"texte": "</script><img src=x onerror=alert(1)> é"}
        content = render(payload)
        match = re.search(r'<script type="application/json" id="data">(.*?)</script>', content, re.S)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), payload)
        self.assertNotIn("<img src=x", content)
        self.assertNotIn("<script src=", content)
        self.assertNotIn('rel="stylesheet"', content)
