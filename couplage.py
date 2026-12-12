"""Cartographier les articles touchés ensemble par des textes publiés."""
from collections import defaultdict
from datetime import date
from fractions import Fraction
from html import escape
from itertools import combinations
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from catalogue import CID_RE
from linter import materialize

TYPES = {"CREE", "MODIFIE", "ABROGE"}
JORF = re.compile(r"JORFTEXT\d{12}")
ARTICLE_ID = re.compile(r"(?:LEGIARTI|JORFARTI)\d{12}")


def observations(data):
    """Use source-identified acts, never version dates as surrogate act IDs."""
    for article, raw in data.values():
        for link in ET.fromstring(raw).findall("./LIENS/LIEN"):
            act = link.get("cidtexte", "")
            origin = link.get("id", "")
            if link.get("sens") != "cible" or link.get("typelien") not in TYPES or not JORF.fullmatch(act):
                continue
            stamp = link.get("datesignatexte", "")
            try:
                at = None if stamp=="2999-01-01" else date.fromisoformat(stamp)
            except ValueError:
                at = None
            yield {"acte": act, "date_signature": str(at) if at else None,
                   "operation": link.get("typelien"), "article_acte": origin if ARTICLE_ID.fullmatch(origin) else None,
                   "code": article.code, "numero": article.num, "version": article.id,
                   "nature": link.get("naturetexte") or None, "numero_texte": link.get("numtexte") or None}


def group_pairs(pairs):
    """Complete linkage: A-B + B-C alone may not put A, B and C together."""
    owner, members = {}, {}
    for a, b in pairs:
        for i in (a, b):
            owner.setdefault(i, i)
            members.setdefault(i, {i})
    for a, b in pairs:
        one, two = owner[a], owner[b]
        if one == two or not all(tuple(sorted((i, j))) in pairs for i in members[one] for j in members[two]):
            continue
        moved = members.pop(two)
        members[one].update(moved)
        for i in moved:
            owner[i] = one
    return sorted((sorted(g) for g in members.values() if len(g) > 1), key=lambda g: (-len(g), g))


def analyze(rows, *, minimum=2, ceiling=30, threshold=Fraction(3, 10), since=None, until=None):
    if minimum < 2 or not 2 <= ceiling <= 200 or not 0 < threshold <= 1:
        raise ValueError("Seuils invalides : minimum ≥ 2, plafond entre 2 et 200, similarité > 0 et ≤ 1.")
    if since and until and since > until:
        raise ValueError("--depuis doit précéder --jusqua.")
    acts, meta, evidence = defaultdict(set), defaultdict(set), defaultdict(set)
    undated = set()
    details = defaultdict(lambda: (set(),set()))
    for r in rows:
        act = r["acte"]
        article = r["code"], r["numero"]
        acts[act].add(article)
        meta[act].add(r["date_signature"])
        for i,k in enumerate(("nature","numero_texte")):
            if r.get(k):
                details[act][i].add(r[k])
        evidence[act, article].add((r["version"], r["operation"], r["article_acte"] or ""))
    dates_conflicted = {a for a, labels in meta.items() if len(labels - {None}) > 1}
    eligible = {}
    for a, ids in acts.items():
        if a in dates_conflicted:
            continue
        stamp = next(iter(meta[a] - {None}), None)
        day = date.fromisoformat(stamp) if stamp else None
        if day is None and (since or until):
            undated.add(a)
            continue
        if (since and day < since) or (until and day > until):
            continue
        eligible[a] = ids
    oversized = {a for a, articles in eligible.items() if len(articles) > ceiling}
    kept = {a: ids for a, ids in eligible.items() if a not in oversized}
    article_acts, both = defaultdict(set), defaultdict(set)
    for act, articles in sorted(kept.items()):
        for i in articles:
            article_acts[i].add(act)
        for pair in combinations(sorted(articles), 2):
            both[pair].add(act)
    scored = {}
    for (a, b), joint in both.items():
        union = len(article_acts[a] | article_acts[b])
        if len(joint) >= minimum and Fraction(len(joint), union) >= threshold:
            scored[a, b] = joint, union
    pairs = dict(sorted(scored.items(), key=lambda p: (-len(p[1][0]), -Fraction(len(p[1][0]), p[1][1]), p[0])))

    def desc(i):
        return {"code": i[0], "numero": i[1], "actes": len(article_acts[i])}

    def sources(pair, joint):
        return [{"id": a, "url": f"https://www.legifrance.gouv.fr/jorf/id/{a}",
                 "date_signature": next(iter(meta[a] - {None}), None),
                 **{k: next(iter(details[a][i])) for i,k in enumerate(("nature","numero_texte"))
                    if len(details[a][i])==1},
                 "preuves": [{"article": desc(i), "versions": [
                     {"id": v, "operation": op, "article_acte": m or None}
                     for v, op, m in sorted(evidence[a, i])]} for i in pair]}
                for a in sorted(joint)]

    def describe(pair):
        a, b = pair
        joint, union = pairs[pair]
        return {"a": desc(a), "b": desc(b), "actes_communs": len(joint), "actes_union": union,
                "jaccard": round(len(joint) / union, 4), "sources": sources(pair, joint)}

    return {"depuis": str(since) if since else None, "jusqua": str(until) if until else None,
            "minimum": minimum, "plafond": ceiling, "jaccard_min": float(threshold),
            "actes_retenus": len(kept), "actes_ecartes_taille": sorted(oversized),
            "actes_dates_incoherentes": sorted(dates_conflicted),
            "actes_dates_manquantes_avec_filtre": sorted(undated),
            "groupes": [{"articles": [desc(i) for i in g],
                         "paires": [describe(p) for p in combinations(g, 2)]}
                        for g in group_pairs(pairs)],
            "paires": [describe(p) for p in pairs]}


NOTICE = ("Un lien indique que des actes publiés ont touché les deux numéros dans les archives chargées. "
          "Ce signal suggère une lecture commune ; il ne prouve ni dépendance juridique, "
          "ni besoin de déplacer ou de fusionner des dispositions.")


def outside_groups(result):
    def pair_key(p):
        return tuple((p[k]["code"], p[k]["numero"]) for k in ("a", "b"))
    in_groups = {pair_key(p) for g in result["groupes"] for p in g["paires"]}
    return [p for p in result["paires"] if pair_key(p) not in in_groups]


def report(result):
    out = ["# Articles qui évoluent ensemble", "", NOTICE, "",
           f"{result['actes_retenus']} actes retenus · {len(result['paires'])} paires · "
           f"{len(result['groupes'])} groupes.", "",
           f"Minimum {result['minimum']} actes communs, Jaccard ≥ {result['jaccard_min']:.0%}. "
           f"Actes écartés au-dessus de {result['plafond']} articles observés : "
           f"{len(result['actes_ecartes_taille'])}.", ""]
    for i, g in enumerate(result["groupes"], 1):
        ids = " · ".join(f"{r['numero']} ({r['code']})" for r in g["articles"])
        out += [f"## Groupe {i} : {ids}", ""]
        for p in g["paires"]:
            links = ", ".join(f"[{s['date_signature'] or s['id']}]({s['url']})" for s in p["sources"])
            out.append(f"- {p['a']['numero']} / {p['b']['numero']} : "
                       f"{p['actes_communs']}/{p['actes_union']} actes communs. {links}.")
        out.append("")
    extra = outside_groups(result)
    if extra:
        out += ["## Liens hors groupes", ""]
        for p in extra:
            links = ", ".join(f"[{s['date_signature'] or s['id']}]({s['url']})" for s in p["sources"])
            out.append(f"- {p['a']['numero']} ({p['a']['code']}) / {p['b']['numero']} ({p['b']['code']}) : "
                       f"{p['actes_communs']}/{p['actes_union']} actes communs. {links}.")
    return "\n".join(out) + "\n"


def html_report(r):
    e = escape
    parts = ['<!doctype html><html lang="fr"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>LexDiff · Co-évolution</title><style>'
             'body{font:1rem/1.5 system-ui;max-width:64rem;margin:auto;padding:1rem;color:#172222;background:#faf9f4}'
             'table{border-collapse:collapse;min-width:100%}td,th{padding:.45rem;border:1px solid #d5dad5;text-align:center}'
             'section{overflow:auto}a{color:#145658}summary{cursor:pointer;margin:.45rem 0}</style>',
             '<h1>Articles qui évoluent ensemble</h1>', f"<p>{e(NOTICE)}</p>",
             f"<p>{r['actes_retenus']} actes retenus · {len(r['paires'])} paires · {len(r['groupes'])} groupes.</p>"]
    for ix, g in enumerate(r["groupes"], 1):
        labels = [f"{i['numero']} ({i['code']})" for i in g["articles"]]
        index = {(f"{p['a']['numero']} ({p['a']['code']})", f"{p['b']['numero']} ({p['b']['code']})"): p for p in g["paires"]}
        symmetric = index | {(b, a): p for (a, b), p in index.items()}
        parts.append(f'<h2>Groupe {ix}</h2><section><table><caption>Part des actes communs</caption><thead><tr><th>Article</th>')
        parts.extend(f'<th scope="col">{e(label)}</th>' for label in labels)
        parts.append("</tr></thead><tbody>")
        for a in labels:
            parts.append(f'<tr><th scope="row">{e(a)}</th>')
            for b in labels:
                p = symmetric.get((a, b))
                if p:
                    strength = int(10 + 48 * p["jaccard"])
                    parts.append(f'<td style="background:hsl(152 40% {100-strength/2}%)">'
                                 f'{p["actes_communs"]}/{p["actes_union"]}</td>')
                else:
                    parts.append("<td>—</td>")
            parts.append("</tr>")
        parts.append("</tbody></table></section>")
        for (a, b), p in index.items():
            parts.append(f"<details><summary>{e(a)} / {e(b)} : textes sources</summary><ul>")
            parts.extend(f'<li><a href="{e(s["url"])}">{e(s["date_signature"] or s["id"])}</a></li>' for s in p["sources"])
            parts.append("</ul></details>")
    extra = outside_groups(r)
    if extra:
        parts.append("<h2>Liens hors groupes</h2><ul>")
        for p in extra:
            a, b = p["a"], p["b"]
            links = ", ".join(f'<a href="{e(s["url"])}">{e(s["date_signature"] or s["id"])}</a>' for s in p["sources"])
            parts.append(f'<li>{e(a["numero"])} ({e(a["code"])}) / {e(b["numero"])} ({e(b["code"])}): '
                         f'{p["actes_communs"]}/{p["actes_union"]} actes communs. {links}.</li>')
        parts.append("</ul>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


def configure(p):
    p.add_argument("sources", nargs="+", type=Path)
    p.add_argument("--code", action="append", required=True, help="CID LEGITEXT ; répétable")
    p.add_argument("--depuis", type=date.fromisoformat)
    p.add_argument("--jusqua", type=date.fromisoformat)
    p.add_argument("--min-actes", type=int, default=2)
    p.add_argument("--max-articles", type=int, default=30)
    p.add_argument("--jaccard-min", type=Fraction, default=Fraction(3, 10))
    p.add_argument("--json", type=Path, required=True)
    p.add_argument("--rapport", type=Path, required=True)
    p.add_argument("--html", type=Path)


def run(a):
    codes = set(a.code)
    if any(not CID_RE.fullmatch(c) for c in codes):
        raise ValueError("--code attend des identifiants LEGITEXT.")
    inp = {p.resolve() for p in a.sources}
    out = [p.resolve() for p in (a.json, a.rapport, a.html) if p]
    if len(set(out)) != len(out) or inp.intersection(out):
        raise ValueError("Les sorties ne doivent pas écraser les sources ni se recouvrir.")
    data = materialize(a.sources, codes)
    missing = codes - {article.code for article, _ in data.values()}
    if missing:
        raise ValueError("Codes absents des archives : " + ", ".join(sorted(missing)))
    r = analyze(observations(data), minimum=a.min_actes, ceiling=a.max_articles,
                threshold=a.jaccard_min, since=a.depuis, until=a.jusqua)
    r["codes"] = sorted(codes)
    r["archives"] = [p.name for p in a.sources]
    r["versions_chargees"] = len(data)
    a.json.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    a.rapport.write_text(report(r), encoding="utf-8")
    if a.html:
        a.html.write_text(html_report(r), encoding="utf-8")
    return 0
