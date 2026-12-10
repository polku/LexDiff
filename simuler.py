"""Simuler une retouche locale et vérifier ses renvois sans modifier le corpus."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from datetime import date
import json
import re
from pathlib import Path

from catalogue import registry as names_for
from corpus import read, typed
from linter import DEFAULT_NAMES, audit
from revue import prepare_patch


def simulate(header, rows, proposal, at, *, supporting=(), registry=None):
    external = list(supporting)
    codes = [header, *(h for h, _ in external)]
    if len({h["code"] for h in codes}) != len(codes):
        raise ValueError("Charger un seul corpus normalisé par code.")
    if any(at > date.fromisoformat(h["snapshot"]) for h in codes):
        raise ValueError("Date postérieure à la couverture du corpus principal ou d’un index.")
    edited, diff = prepare_patch(proposal, rows, at)
    if edited is None:
        raise ValueError("La revue ne contient aucune modification à simuler.")
    code = header["code"]
    draft = typed([edited])[0]
    names = {**DEFAULT_NAMES, **names_for(codes), **(registry or {})}
    base = typed(rows) + [a for _, rs in external for a in typed(rs)]
    if len({a.id for a in base}) != len(base):
        raise ValueError("Identifiant de version présent dans plusieurs corpus.")

    def select(articles, source_code):
        return audit(articles, at, source_code, "", names, ())[1]

    def count(refs):
        # Excerpts differ whenever nearby prose changes; compare resolutions instead.
        out = Counter()
        examples = {}
        for ref in refs:
            if ref.source == draft.url:
                key = (ref.ref, ref.status, ref.targets, ref.detail)
                out[key] += 1
                examples.setdefault(key, ref)
        return out, examples

    refs_before = select(base, code)
    before, sample_before = count(refs_before)
    after, sample_after = count(select([draft if a.id == draft.id else a for a in base], code))

    def findings(delta, samples):
        return [asdict(samples[key]) | {"occurrences": delta[key]} for key in sorted(delta)]

    incoming = {}
    for h in codes:
        refs = refs_before if h["code"] == code else select(base, h["code"])
        for ref in refs:
            if ref.source != draft.url and ref.status == "résolu" and draft.url in ref.targets:
                incoming.setdefault(ref.source, asdict(ref) | {"code_source": h["code"]})

    return {"date": str(at), "provenance": header, "index_externes": [h for h, _ in external],
            "article": draft.num, "id": draft.id, "url": draft.url, "diff": diff,
            "renvois_ajoutes": findings(after - before, sample_after),
            "renvois_retires": findings(before - after, sample_before),
            "sources_entrantes": [incoming[u] for u in sorted(incoming)]}


def report(result):
    warning = ("Simulation textuelle, sans écriture dans le corpus. Un renvoi non résolu n’est pas "
               "nécessairement cassé. Les articles entrants sont des dépendances à relire, "
               "pas des dispositions établies comme erronées.")
    lines = [f"# Simulation · {result['article']}", "",
             f"[Version source]({result['url']}) · date d’analyse : **{result['date']}**", "", warning, ""]
    for key, title in (("renvois_ajoutes", "Renvois ajoutés ou dont la résolution a changé"),
                       ("renvois_retires", "Renvois retirés ou dont la résolution a changé")):
        lines += [f"## {title}", ""]
        lines += [f"- {r['ref']} : {r['status']} ({r['occurrences']} occurrence(s)). {r['detail']}"
                  for r in result[key]] or ["Aucun."]
        lines.append("")
    lines += ["## Articles qui pointent vers cette disposition", ""]
    lines += [f"- [{r['article']}]({r['source']}) ({r['code_source']})"
              for r in result["sources_entrantes"]] or ["Aucun dans les corpus chargés."]
    lines += ["", "## Diff de la proposition", ""]
    fence = "`" * (max(3, 1 + max(map(len, re.findall(r"`+", result["diff"])), default=0)))
    lines += [fence + "diff", result["diff"].rstrip("\n"), fence, ""]
    return "\n".join(lines)


def configure(parser):
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--proposition", type=Path, required=True, help="fichier JSON de revue")
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--index-corpus", type=Path, action="append", default=[])
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--rapport", type=Path, required=True)


def run(args):
    targets = [args.json.resolve(), args.rapport.resolve()]
    inputs = {p.resolve() for p in (args.corpus, args.proposition, args.catalogue, *args.index_corpus) if p}
    if len(set(targets)) != 2 or inputs.intersection(targets):
        raise ValueError("Choisir des fichiers de sortie distincts des entrées et entre eux.")
    h, rows = read(args.corpus)
    at = args.date or date.fromisoformat(h["snapshot"])
    extra = [read(p) for p in args.index_corpus]
    cats = names_for(json.loads(args.catalogue.read_text(encoding="utf-8"))) if args.catalogue else None
    proposal = json.loads(args.proposition.read_text(encoding="utf-8"))
    data = simulate(h, rows, proposal, at, supporting=extra, registry=cats)
    args.json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.rapport.write_text(report(data), encoding="utf-8")
    return 0
