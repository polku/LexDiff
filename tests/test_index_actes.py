from pathlib import Path
import tempfile
import unittest

from corpus import read
from interface.index_actes import bundle, index, read_index, write_index
from linter import materialize

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "exemples" / "legi-delta-natif-extrait.tar.gz"
CORPUS = ROOT / "donnees" / "energie-2026-10-31.jsonl.gz"


class IndexActsTests(unittest.TestCase):
    def test_roundtrip_keeps_native_pairs_and_marks_partial_coverage(self):
        h, rows = read(CORPUS)
        data = index(h, rows, materialize([PILOT], {h["code"]}),
                     "https://example.org/legi.tar.gz", "e" * 64)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "index.json.gz"
            write_index(out, data)
            loaded = read_index(out)
        self.assertEqual(len(loaded["observations"]), len(data["observations"]))
        b = bundle(loaded)
        self.assertTrue(b["extrait"])
        self.assertEqual(b["actifs_corpus"], 3226)
        self.assertEqual(b["versions"], 28)
        self.assertEqual(len(b["groupes"]), 1)
        pair = next(x for x in b["paires"] if {x["a"]["numero"],x["b"]["numero"]}=={"L134-26","L134-29"})
        self.assertEqual(len(pair["sources"]), 4)
        law = next(s for s in pair["sources"] if s["id"]=="JORFTEXT000027310001")
        self.assertEqual(law["nature"], "LOI")
        self.assertEqual(law["numero_texte"], "2013-312")
