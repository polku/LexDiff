from datetime import date
from pathlib import Path
import shutil
import tempfile
import unittest

from export_git import export, invoke
from test_comparer import A, AFTER, article, header


@unittest.skipUnless(shutil.which("git"), "Git indisponible")
class ExportTests(unittest.TestCase):
    def test_new_reproducible_history_preserves_versions_and_deletion(self):
        before = date(2024, 12, 31)
        rows = [article(1, "1", "Avant.", end="2025-01-01", state="MODIFIE"),
                article(2, "1", "Après.", start="2025-01-01"),
                article(3, "2", "Supprimé.", end="2025-01-01", state="ABROGE"),
                article(4, "3", "Version A."),
                article(5, "3", "Version B.")]
        with tempfile.TemporaryDirectory() as td:
            a, b = [Path(td) / k for k in ("a", "b")]
            for d in (a, b):
                self.assertEqual(export([(header(rows), rows)], d, before, AFTER), 2)
                self.assertEqual(invoke(d, "status", "--porcelain"), "")
            self.assertEqual(invoke(a, "rev-parse", "HEAD"), invoke(b, "rev-parse", "HEAD"))
            file = f"{A}/article-1.md"
            self.assertIn("Avant.", invoke(a, "show", f"HEAD^:{file}"))
            self.assertIn("Après.", invoke(a, "show", f"HEAD:{file}"))
            self.assertFalse((a / A / "article-2.md").exists())
            group = (a / A / "article-3.md").read_text()
            self.assertIn("Plusieurs versions", group)
            self.assertIn("Version B.", group)
            with self.assertRaises(FileExistsError):
                export([(header(rows), rows)], a, before, AFTER)
