import copy
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import unittest

from pistes_ia import contexte, generer, verifier


def fixture():
    atelier = {"articles": [["L1", "LEGI1", 0, "Premier texte.", True],
                            ["L2", "LEGI2", 0, "Second texte.", True],
                            ["L3", "LEGI3", 0, "Disposition ambiguë.", False]],
               "sujets": [{"id": "test", "titre": "Titre", "indices": [0], "rattaches": [1, 2]}],
               "chemins": [["Titre"]]}
    piste = {k: "Proposition à vérifier" for k in (
        "titre", "type", "probleme", "changement", "preserver", "effet", "vigilance")}
    piste["sources"] = ["L1", "L2"]
    return atelier, {"sujet": "test", "focus": "Focus", "pistes": [piste]}


class TestPistesIA(unittest.TestCase):
    def test_piste_validated_and_sources_remain_distinct(self):
        atelier, result = fixture()
        self.assertEqual(verifier(atelier, result), result)
        context = contexte(atelier, "test", "Focus")
        self.assertEqual([(a["numero"], a["hors_sujet"]) for a in context["articles"]],
                         [("L1", False), ("L2", True)])

    def test_rejects_missing_or_ambiguous_citation(self):
        atelier, result = fixture()
        for source in ("L3", "L4"):
            other = copy.deepcopy(result)
            other["pistes"][0]["sources"] = ["L1", source]
            with self.assertRaises(ValueError):
                verifier(atelier, other)

    def test_rejects_external_endpoint(self):
        atelier, _ = fixture()
        with self.assertRaises(ValueError):
            generer(atelier, "test", "Focus", "model", "https://example.com/v1")

    def test_rejects_unmodified_draft(self):
        atelier, result = fixture()
        result["pistes"][0]["brouillon"] = {"article": "L1", "texte": "Premier texte."}
        with self.assertRaises(ValueError):
            verifier(atelier, result)


    def test_round_trip_with_compatible_local_server(self):
        atelier, result = fixture()
        observed = []

        class FakeModel(BaseHTTPRequestHandler):
            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                observed.append(json.loads(request["messages"][1]["content"]))
                response = {"choices": [{"message": {"content": json.dumps(result)}}]}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(response).encode())

            def log_message(self, *_):
                pass

        with HTTPServer(("127.0.0.1", 0), FakeModel) as server:
            thread = Thread(target=server.handle_request)
            thread.start()
            try:
                self.assertEqual(generer(atelier, "test", "Focus", "fake",
                                 f"http://127.0.0.1:{server.server_port}/v1/chat/completions"), result)
            finally:
                thread.join(timeout=3)
        self.assertEqual([a["numero"] for a in observed[0]["articles"]], ["L1", "L2"])
