"""Historique par numéro et périmètre, sans assimiler date d'effet et acte."""
from collections import Counter, defaultdict
from datetime import date
import re

from corpus import typed
from linter import normalize


def outline(section):
    return [" ".join(s.split()) for s in re.split(
        r"\s+-\s+(?=(?:LIVRE|TITRE|CHAPITRE|(?:SOUS[ -])?SECTION|PARAGRAPHE|ANNEXE|PARTIE)\b)",
        section, flags=re.I) if s.strip()] or ["Section non renseignée"]


def history(header, rows):
    stamp = date.fromisoformat(header["snapshot"])
    versions = {r["id"]: r for r in rows}
    articles = defaultdict(list)
    for a in typed(rows):
        if a.num and a.start and a.start <= stamp and a.active_at(a.start):
            articles[a.num].append(a)
    out, paths, index = [], [], {}
    batches = Counter()
    for number, aa in sorted(articles.items()):
        bounds = sorted({d for a in aa for d in (a.start, a.end) if d and d <= stamp})
        active = [a for a in aa if a.active_at(stamp)]
        path = tuple(outline(versions[(active or sorted(aa, key=lambda a: (a.start, a.id)))[-1].id]["section"]))
        if len(active) > 1:
            path = ("Périmètre ambigu dans l’archive",)
        p = index.setdefault(path, len(paths))
        if p == len(paths):
            paths.append(path)
        events = []
        previous = []
        keys = {a.id: " ".join(a.text.split()) for a in aa}
        for at in bounds:
            present = sorted((a for a in aa if a.active_at(at)), key=lambda a:a.id)
            if previous != present:
                if max(len(previous), len(present)) > 1:
                    kind = "?"
                elif not previous:
                    kind = "+"
                elif not present:
                    kind = "-"
                else:
                    l, r = previous[0], present[0]
                    kind = "m" if keys[l.id] != keys[r.id] or outline(versions[l.id]["section"]) != outline(versions[r.id]["section"]) else "v"
                before = [a.id[8:] for a in previous]
                after = [a.id[8:] for a in present]
                events.append([str(at), kind, before, after])
                if kind in "+-m":
                    batches[str(at)] += 1
            previous = present
        proof = active or sorted(aa, key=lambda a: (a.start, a.id))[-1:]
        preview = " ".join(proof[0].text.split())[:300] if len(proof) == 1 else ""
        out.append([number, p, len(active), events, len(proof[0].text.split()) if len(proof)==1 else 0, preview])
    return {"debut":min(batches, default=header["snapshot"]), "chemins":paths, "articles":out,
            "jours":dict(sorted(batches.items())), "titre":header.get("titre", header["code"])}


def joint_acts(raw, snapshot, numbers):
    """Keep actual LEGI source IDs, not inferred dates; filter only at snapshot."""
    from couplage import observations
    by_act = {}
    for row in observations(raw):
        day = row["date_signature"]
        if normalize(row["numero"]) not in numbers or (day and day > snapshot):
            continue
        a = by_act.setdefault(row["acte"], [set(), set()])
        if day:
            a[0].add(day)
        a[1].add(normalize(row["numero"]))
    return [[ident, next(iter(days), ""), sorted(ns)]
            for ident, (days, ns) in sorted(by_act.items()) if len(days) <= 1]
