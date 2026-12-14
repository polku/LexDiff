"""Construit le corpus actif, les preuves et les pistes d’un atelier par sujet."""
from collections import Counter
from datetime import date
import re

from catalogue import registry as names_for
from corpus import typed
from linter import DEFAULT_NAMES, audit

PATH = re.compile(r"\s+-\s+(?=(?:LIVRE|TITRE|CHAPITRE|(?:SOUS[ -])?SECTION|PARAGRAPHE|ANNEXE|PARTIE)\b)", re.I)


def paths(title):
    return [" ".join(s.split()) for s in PATH.split(title) if s.strip()]


def atelier(header, rows):
    at = date.fromisoformat(header["snapshot"])
    names = {**DEFAULT_NAMES, **names_for([header])}
    active, refs = audit(typed(rows), at, header["code"], "", names, ())
    by_id = {r["id"]: r for r in rows}
    idx = {a.url: i for i, a in enumerate(active)}
    counts = Counter(a.num for a in active)
    path_index, tree = {}, []
    articles = []
    for a in active:
        branch = tuple(paths(by_id[a.id]["section"]))
        k = path_index.setdefault(branch, len(tree))
        if k == len(tree):
            tree.append(branch)
        articles.append([a.num, a.id, k, a.text, counts[a.num] == 1])

    edges = sorted({(idx[f.source], idx[f.targets[0]], "Plage" in f.detail) for f in refs
                    if f.status == "résolu" and len(f.targets) == 1 and f.source in idx and f.targets[0] in idx
                    and f.source != f.targets[0]})

    from sujets import analyse
    return {"articles":articles,"chemins":tree,"renvois":edges,
            "sujets":analyse(articles,tree,edges)}
