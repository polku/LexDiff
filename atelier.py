"""Construit le corpus actif, les preuves et les pistes d’un atelier par sujet."""
from collections import Counter, defaultdict
from datetime import date
import re

from catalogue import registry as names_for
from corpus import typed
from linter import DEFAULT_NAMES, audit, fold

PATH = re.compile(r"\s+-\s+(?=(?:LIVRE|TITRE|CHAPITRE|(?:SOUS[ -])?SECTION|PARAGRAPHE|ANNEXE|PARTIE)\b)", re.I)
NORMATIVE = re.compile(r"\b(?:doit|doivent|est tenu|sont tenus|doit être|est transmis|ne peut|ne peuvent|fixe|fixent)\b", re.I)


def paths(title):
    return [" ".join(s.split()) for s in PATH.split(title) if s.strip()]


def atelier(header, rows, regimes, generated):
    at = date.fromisoformat(header["snapshot"])
    names = {**DEFAULT_NAMES, **names_for([header])}
    active, refs = audit(typed(rows), at, header["code"], "", names, ())
    by_id = {r["id"]: r for r in rows}
    idx = {a.url: i for i, a in enumerate(active)}
    by_num = {a.num:a for a in active}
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

    # Discovery runs independently from the search. No topic seed, article whitelist
    # or user-provided keywords enter this calculation.
    suggested = {}
    def offer(a, involved, reason, proof, score):
        k = articles[idx[a.url]][2]
        group = tree[k]
        if not group or len(group) < 2:
            return
        involved = sorted(set(involved) | {a.num})
        candidate = dict(numero=a.num, titre=group[-1], chemin=group,
                         articles=involved, raison=reason, preuves=proof)
        rank = (-score, -len(involved), a.num)
        if k not in suggested or rank < suggested[k][0]:
            suggested[k] = (rank, candidate)

    for b in regimes.get("signaux", ()):
        a = by_num.get(b["article"])
        if not a:
            continue
        links = [p for p in b["liens"] if p["source"] != a.num and p["role"] in {"Exception", "Sanction"}]
        if not links:
            continue
        names_of_sources = sorted({p["source"] for p in links})
        branches = {articles[idx[by_num[n].url]][2] for n in names_of_sources if n in by_num}
        branches.add(articles[idx[a.url]][2])
        if len(names_of_sources)<2 and len(branches)<2:
            continue
        reason = "Des exceptions ou des sanctions se lisent dans plusieurs articles"
        if len(branches)>1:
            reason += ", répartis entre différentes sections"
        proof = [[p["source"], p["url"], p["preuve"]] for p in links][:5]
        offer(a, names_of_sources, reason + ".", proof, 15+4*len(branches)+len(names_of_sources))

    repeats = defaultdict(list)
    for i, a in enumerate(active):
        k = articles[i][2]
        for line in a.text.splitlines():
            p = " ".join(line.split())
            if 90 <= len(p) <= 460 and NORMATIVE.search(p) and len(tree[k]) > 1:
                repeats[k,fold(p)].append((a,p))
    for group in repeats.values():
        versions = {a.num:(a,p) for a,p in group}
        if not 2 <= len(versions) <= 12:
            continue
        a,_ = next(iter(versions.values()))
        proof = [[x.num,x.url,p] for x,p in versions.values()][:4]
        offer(a, versions, "Une même formulation d’obligation ou de procédure revient dans plusieurs articles. Comparer les périmètres avant de mutualiser.", proof, 15+len(versions))
    for v in generated.get("variantes", ()):
        e = v["editions"][0]
        if (a := by_num.get(e["numero"])) and v.get("preuve"):
            offer(a, [x["numero"] for x in v["editions"]], "Un même alinéa d’amende est répété dans les articles de cette section.",
                  [[x["numero"],x["url"],v["preuve"]] for x in v["editions"][:4]], 20+len(v["editions"]))

    featured = [v for _,v in sorted(suggested.values(), key=lambda x:x[0])[:16]]
    return {"articles":articles,"chemins":tree,"renvois":edges,"pistes":featured,"total_pistes":len(suggested)}
