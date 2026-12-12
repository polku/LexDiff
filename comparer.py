"""Comparer deux états datés d’un même code LEGI et suivre les renvois touchés."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
from difflib import unified_diff
from html import escape
import json
from pathlib import Path
import re
import sys

from catalogue import registry as names_for
from corpus import read, typed
import echeances
from linter import Article, DEFAULT_NAMES, audit


def sections_at(article: Article, at: date) -> list[str]:
    return sorted({sid for sid, begin, end in article.sections
                   if (begin is None or begin <= at) and (end is None or at < end)})


def version(article: Article, row: dict, at: date) -> dict:
    return {"id": article.id, "url": article.url, "section": row["section"],
            "sections": sections_at(article, at), "debut": str(article.start),
            "fin": str(article.end) if article.end else None, "etat_source": article.state}


def lines(article: Article) -> list[str]:
    # Preserve paragraphs and punctuation while ignoring runs of horizontal whitespace.
    return [clean for line in article.text.splitlines() if (clean := " ".join(line.split()))]


def section_changed(before: dict, after: dict) -> bool:
    # Native data: compare only paths active at the dates. For transformed exports
    # without section IDs, fall back to their labels rather than assuming a move.
    return (before["sections"] != after["sections"] if before["sections"] or after["sections"]
            else before["section"] != after["section"])


def compare(header, rows, before: date, after: date, *, supporting=(), registry=None, lifecycle=None):
    if before >= after:
        raise ValueError("--avant doit précéder --apres.")
    extra = list(supporting)
    codes = [header, *(h for h, _ in extra)]
    if len({h["code"] for h in codes}) != len(codes):
        raise ValueError("Charger un seul corpus normalisé par code.")
    if any(after > date.fromisoformat(h["snapshot"]) for h in codes):
        raise ValueError("Date postérieure à la couverture du corpus principal ou d’un index.")
    code = header["code"]
    primary = typed(rows)
    by_id = {r["id"]: r for r in rows}
    articles = primary + [a for _, rs in extra for a in typed(rs)]
    lookup = {a.url: a for a in articles}
    if len(lookup) != len(articles):
        raise ValueError("Identifiant de version présent dans plusieurs corpus.")
    discrepancies = echeances.detect(lookup, lifecycle, before, after) if lifecycle else {}
    uncertain_refs = []
    names = {**DEFAULT_NAMES, **names_for(codes), **(registry or {})}

    def scan(at):
        incoming = []
        active = defaultdict(list)
        for h in codes:
            pilot, refs = audit(articles, at, h["code"], "", names, ())
            if h["code"] == code:
                for a in pilot:
                    active[a.num].append(a)
            incoming.extend(refs)
        return active, incoming

    old, old_refs = scan(before)
    new, new_refs = scan(after)
    if not old or not new:
        raise ValueError("Aucun article applicable à l’une des dates ; vérifier la couverture historique.")
    changes, affected = [], set()
    for num in sorted(old.keys() | new.keys()):
        left, right = old.get(num, []), new.get(num, [])
        a = version(left[0], by_id[left[0].id], before) if len(left) == 1 else None
        b = version(right[0], by_id[right[0].id], after) if len(right) == 1 else None
        flags, diff = [], []
        if max(len(left), len(right)) > 1 or not num:
            change = "appariement incertain"
        elif not left:
            change = "apparition"
        elif not right:
            change = "disparition"
        else:
            aa, bb = lines(left[0]), lines(right[0])
            if aa != bb:
                flags.append("texte")
                diff = list(unified_diff(aa, bb, fromfile=a["id"], tofile=b["id"], lineterm=""))
            if section_changed(a, b):
                flags.append("section")
            if a["id"] != b["id"]:
                flags.append("version")
            if not flags:
                continue
            change = "modification" if {"texte", "section"}.intersection(flags) else "version seule"
        changes.append({"numero": num, "type": change, "champs": flags, "avant": a, "apres": b,
                        "candidats_avant": [x.id for x in left] if len(left) > 1 else [],
                        "candidats_apres": [x.id for x in right] if len(right) > 1 else [], "diff": diff})
        if a and change != "version seule":
            affected.add(a["url"])

    # Match the same citation only in an unchanged source version. Do not equate
    # excerpts across edited editions, or infer a renumbering from equal text.
    def key(ref):
        return ref.source, ref.ref, ref.excerpt

    grouped = defaultdict(list)
    for ref in new_refs:
        grouped[key(ref)].append(ref)
    counts = Counter(map(key, old_refs))
    impact = []
    for ref in old_refs:
        if ref.status != "résolu" or counts[key(ref)] != 1 or len(grouped[key(ref)]) != 1:
            continue
        successor = grouped[key(ref)][0]
        if lookup[ref.source].code != code and not any(lookup[t].code == code for t in ref.targets):
            continue
        if successor.status == "résolu" and not affected.intersection(ref.targets):
            continue
        item = {"source_code": lookup[ref.source].code, "article": ref.article,
                       "source": ref.source, "cible": ref.ref, "extrait": ref.excerpt,
                "avant": asdict(ref), "apres": asdict(successor)}
        discrepancy = discrepancies.get(ref.source)
        if discrepancy and str(after) in discrepancy["dates_en_ecart"]:
            uncertain_refs.append(item | {"ecart_source": discrepancy})
        else:
            impact.append(item)
    impact.sort(key=lambda i: (i["apres"]["status"] == "résolu", i["source_code"], i["article"], i["cible"], i["extrait"]))
    result = {"provenance": header, "index_externes": [h for h, _ in extra],
            "avant": str(before), "apres": str(after),
            "actifs_avant": sum(map(len, old.values())), "actifs_apres": sum(map(len, new.values())),
            "synthese": dict(Counter(c["type"] for c in changes)), "articles": changes, "renvois": impact}
    if lifecycle is not None:
        result["ecarts_statut_source"] = list(discrepancies.values())
        result["renvois_source_a_verifier"] = uncertain_refs
    return result


DISCLAIMER = ("Comparaison des versions applicables aux deux dates dans les données chargées. "
              "Une disparition n’établit pas une abrogation ; aucune renumérotation n’est déduite. "
              "Les changements intermédiaires ne sont pas recensés. Les renvois comparés proviennent "
              "uniquement de versions sources identiques aux deux dates.")


def report(result):
    h = result["provenance"]
    out = [f"# Comparaison · {h['titre']}", "",
           f"**{result['avant']} → {result['apres']}** · instantané du {h['snapshot']} · "
           f"{result['actifs_avant']} → {result['actifs_apres']} articles applicables", "",
           DISCLAIMER, "", h.get("notice", ""), "",
           " · ".join(f"{n} × {label}" for label, n in sorted(result["synthese"].items())) or "Aucun écart observé.", "",
           "## Renvois à relire", ""]
    for i in result["renvois"]:
        a, b = i["avant"], i["apres"]
        old_links = ", ".join(f"[{u.rsplit('/',1)[1]}]({u})" for u in a["targets"])
        new_links = ", ".join(f"[{u.rsplit('/',1)[1]}]({u})" for u in b["targets"]) or "aucune cible"
        out.append(f"- [{i['article']}]({i['source']}) → {i['cible']} : "
                   f"{a['status']} ({old_links}) → {b['status']} ({new_links}).")
    if not result["renvois"]:
        out.append("Aucun renvoi touché identifié selon ces critères.")
    if result.get("ecarts_statut_source"):
        out += ["", "## Applicabilité des sources à vérifier", "",
                "Le corpus n’a pas été modifié. Les dates et statuts archivés restent visibles.", ""]
        for x in result["ecarts_statut_source"]:
            info = x["echeance_documentee"]
            links = ", ".join(f"[preuve {i}]({u})" for i, u in enumerate(info["sources"], 1))
            status = x["etat_corpus"]
            out.append(f"- [{x['numero']}]({x['url']}) : {status} dans le corpus ; "
                       f"fin {x['fin_corpus'] or 'non renseignée'} ; échéance {info['date']} ({links}).")
        for i in result["renvois_source_a_verifier"]:
            state = i["apres"]["status"]
            out.append(f"- [{i['article']}]({i['source']}) → {i['cible']} : cible {state} ; source à vérifier.")
    out += ["", "## Articles", ""]
    for c in result["articles"]:
        refs = " → ".join(f"[{v['id']}]({v['url']})" for v in (c["avant"], c["apres"]) if v)
        out += [f"### {c['numero'] or 'Sans numéro'} · {c['type']}", "", refs, ""]
        for label in ("avant", "apres"):
            if c[f"candidats_{label}"]:
                out += [f"Candidats {label} : " + ", ".join(c[f"candidats_{label}"]), ""]
        if c["diff"]:
            length = max((len(t) for t in re.findall(r"`+", "\n".join(c["diff"]))), default=0)
            fence = "`" * max(3, length + 1)
            out += [fence + "diff", *c["diff"], fence, ""]
    return "\n".join(out) + "\n"


def html_report(result):
    e = escape
    h = result["provenance"]
    parts = ['<!doctype html><html lang="fr"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>LexDiff · Comparaison</title><style>'
             'body{font:1rem/1.5 system-ui,sans-serif;background:#f7f6f1;color:#172222;margin:0}'
             'main{max-width:60rem;margin:auto;padding:1rem}a{color:#145658}h1{line-height:1.15}'
             'details{background:white;border:1px solid #d6d8d1;border-radius:.5rem;padding:.7rem 1rem;margin:.5rem 0}'
             'summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.88rem}'
             '.addition,.suppression{display:block}.addition{background:#e2f5e8}.suppression{background:#fde9e8}'
             'li{margin:.5rem 0}.meta{color:#414c4c}</style><main>',
             '<p class="meta">LEXDIFF / HISTORIQUE</p>',
             f"<h1>{e(h['titre'])}</h1>",
             f"<p><strong>{e(result['avant'])} → {e(result['apres'])}</strong> · "
             f"instantané du {e(h['snapshot'])} · {result['actifs_avant']} → {result['actifs_apres']} articles</p>",
             f'<p class="meta">{e(DISCLAIMER)} {e(h.get("notice", ""))}</p>',
             '<p>' + e(" · ".join(f"{n} × {s}" for s, n in sorted(result["synthese"].items()))
                       or "Aucun écart observé.") + '</p>',
             '<nav><a href="#renvois">Renvois</a> · <a href="#articles">Articles</a></nav>',
             '<h2 id="renvois">Renvois à relire</h2>']
    if result["renvois"]:
        parts.append("<ul>")
        for i in result["renvois"]:
            links = []
            for state in (i["avant"], i["apres"]):
                targets = ", ".join(f'<a href="{e(url)}">{e(url.rsplit("/", 1)[1])}</a>' for url in state["targets"])
                links.append(e(state["status"]) + (f" ({targets})" if targets else ""))
            parts.append(f'<li><a href="{e(i["source"])}">{e(i["article"])}</a> → {e(i["cible"])} : '
                         f'{links[0]} → {links[1]}<br><small>{e(i["extrait"])}</small></li>')
        parts.append("</ul>")
    else:
        parts.append("<p>Aucun renvoi touché identifié selon ces critères.</p>")
    if result.get("ecarts_statut_source"):
        parts.append('<h2>Applicabilité des sources à vérifier</h2><ul>')
        for x in result["ecarts_statut_source"]:
            info = x["echeance_documentee"]
            links = ", ".join(f'<a href="{e(u)}">preuve {i}</a>' for i, u in enumerate(info["sources"], 1))
            parts.append(f'<li><a href="{e(x["url"])}">{e(x["numero"])}</a> : {e(x["etat_corpus"])} dans le corpus ; '
                         f'fin {e(x["fin_corpus"] or "non renseignée")} ; échéance {e(info["date"])} ({links}). '
                         f'{e(info["motif"])}</li>')
        for i in result["renvois_source_a_verifier"]:
            parts.append(f'<li><a href="{e(i["source"])}">{e(i["article"])}</a> → {e(i["cible"])} : '
                         f'cible {e(i["apres"]["status"])} ; source à vérifier.</li>')
        parts.append("</ul>")
    parts.append('<h2 id="articles">Articles</h2>')
    for c in result["articles"]:
        title = f"{c['numero'] or 'Sans numéro'} · {c['type']}"
        parts.append(f"<details><summary>{e(title)}</summary>")
        for side in ("avant", "apres"):
            if v := c[side]:
                path = " · ".join(v["sections"]) or v["section"]
                parts.append(f'<p>Version {side} : <a href="{e(v["url"])}">{e(v["id"])}</a>'
                             f' · début {e(v["debut"])}{(" · " + e(path)) if path else ""}.</p>')
            if candidates := c[f"candidats_{side}"]:
                parts.append(f"<p>Candidats {side} : {e(', '.join(candidates))}.</p>")
        if c["diff"]:
            parts.append("<pre>")
            for n, line in enumerate(c["diff"]):
                cls = ("addition" if line.startswith("+") else "suppression" if line.startswith("-") else "") if n >= 2 else ""
                parts.append((f'<span class="{cls}">{e(line)}</span>' if cls else e(line) + "\n"))
            parts.append("</pre>")
        parts.append("</details>")
    parts.append("</main></html>")
    return "\n".join(parts) + "\n"


def configure(parser):
    parser.add_argument("corpus", type=Path, help="corpus JSONL.gz normalisé avec son historique")
    parser.add_argument("--avant", type=date.fromisoformat, required=True)
    parser.add_argument("--apres", type=date.fromisoformat, required=True)
    parser.add_argument("--index-corpus", action="append", type=Path, default=[])
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--echeances", type=Path, help="fichier JSON d’échéances relues et sourcées")
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--rapport", type=Path, required=True)
    parser.add_argument("--html", type=Path)


def run(args):
    header, rows = read(args.corpus)
    index = [read(p) for p in args.index_corpus]
    cats = names_for(json.loads(args.catalogue.read_text(encoding="utf-8"))) if args.catalogue else None
    outputs = [p.resolve() for p in (args.json, args.rapport, args.html) if p]
    inputs = {p.resolve() for p in [args.corpus, *args.index_corpus, args.catalogue, args.echeances] if p}
    if len(outputs) != len(set(outputs)) or set(outputs) & inputs:
        raise ValueError("Choisir des fichiers de sortie distincts des entrées et entre eux.")
    notes = echeances.load(args.echeances) if args.echeances else None
    result = compare(header, rows, args.avant, args.apres, supporting=index, registry=cats, lifecycle=notes)
    args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.rapport.write_text(report(result), encoding="utf-8")
    if args.html:
        args.html.write_text(html_report(result), encoding="utf-8")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, ValueError, TypeError, KeyError, EOFError, StopIteration) as err:
        print(f"Erreur : {err or 'corpus vide'}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
