"""Construit la démo LexDiff autonome à partir des entrées versionnées."""
import argparse
import base64
from datetime import date
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from interface.carte import history
from interface.index_actes import bundle, read_index
from comparer import compare
from corpus import read
from couplage import analyze, observations
from echeances import load
from linter import ENERGIE, materialize
from reformer import simulate_package
from generer import run as generate
from regimes import analyze as detect_blocks
from atelier import atelier
from pistes_ia import charger as charger_pistes_ia
from simuler import simulate
from trier import rank


def clipped(text, at=340):
    s = " ".join(text.split())
    return s if len(s) <= at else s[:at-1] + "…"


def link_diff(x):
    return {"numero": x["numero"], "type": x["type"],
            "avant": x["avant"] and x["avant"]["url"], "apres": x["apres"] and x["apres"]["url"],
            "candidats": x["candidats_avant"] + x["candidats_apres"],
            "diff": [clipped(t) for t in x["diff"] if t[:1] in "+-" and not t.startswith(("+++", "---"))][:12]}


def native_coupling(header, archives, *, excerpt):
    native = materialize(list(archives), {header["code"]})
    observed = (r for r in observations(native)
                if not r["date_signature"] or r["date_signature"] <= header["snapshot"])
    return analyze(observed) | {"versions": len(native), "extrait": excerpt, "code": header["code"]}


def verified_bundle(header, path):
    indexed = read_index(path)
    if (indexed["code"], indexed["instantane"]) != (header["code"], header["snapshot"]):
        raise ValueError("L’index des actes et le corpus ne correspondent pas.")
    return bundle(indexed)


def history_payload(variants):
    return {k: variants[k] for k in ("avant", "apres", "actifs_avant", "actifs_apres", "synthese")} | {
        "articles": [link_diff(x) for x in variants["articles"]]
    }


def data(archives=(), corpus_file=None, reforms_file=None, *, automatic=False, acts_file=None, compare_since=None):
    docs, fixtures = ROOT / "exemples", ROOT / "donnees"
    header, rows = read(corpus_file or fixtures / "energie-2026-10-31.jsonl.gz")
    atlas = history(header, rows)
    last = date.fromisoformat(header["snapshot"])
    dossier_file = reforms_file or (None if corpus_file else docs / "refonte-chauffage.json")
    reforms = (simulate_package(header, rows, json.loads(dossier_file.read_text(encoding="utf-8")), last)
               if dossier_file else None)
    generated = generate(header, rows) if automatic else None
    blocks = detect_blocks(header, rows, simulate_deletion=False) if automatic else None
    workbench = atelier(header, rows) if automatic else None
    if blocks is not None:
        blocks.pop("signaux", None)
    if corpus_file:
        payload = {"snapshot": header["snapshot"], "source": header["source"], "carte": atlas}
        if generated is not None:
            payload["propositions_auto"] = generated
            payload["regimes"] = blocks
            payload["atelier"] = workbench
        if reforms:
            payload["reformes"] = reforms
        if acts_file:
            payload["couplage"] = verified_bundle(header, acts_file)
        elif archives:
            payload["couplage"] = native_coupling(header, archives, excerpt=False)
        if compare_since:
            payload["historique"] = history_payload(compare(header, rows, compare_since, last))
        return payload
    variants = compare(header, rows, compare_since or date(2025, 1, 1), last)
    lifecycle = compare(header, rows, date(2026, 8, 15), date(2026, 8, 19),
                        lifecycle=load(docs / "echeances-energie.json"))
    real_links = [r for r in lifecycle["renvois"] if (r["article"], r["cible"]) == ("D321-30", "L143-6-1")]
    case = lifecycle["renvois_source_a_verifier"] + real_links
    stock_index = fixtures / "energie-actes-2026-10-31.json.gz"
    if acts_file or (not archives and stock_index.exists()):
        groups = verified_bundle(header, acts_file or stock_index)
    else:
        groups = native_coupling(header, archives or [docs / "legi-delta-natif-extrait.tar.gz"], excerpt=not archives)
    review = rank(header, rows, last, top=300,
                  cache=json.loads((fixtures / "candidats-2026-10-31.json").read_text(encoding="utf-8")))
    proposal = json.loads((docs / "revue-D142-10.json").read_text(encoding="utf-8"))
    outcome = simulate(header, rows, proposal, last)
    return {
        "snapshot": str(last), "source": header["source"], "carte": atlas,
        "historique": history_payload(variants),
        "lifecycle": {"avant": lifecycle["avant"], "apres": lifecycle["apres"], "renvois": case},
        "couplage": groups,
        "reformes": reforms,
        "propositions_auto": generated,
        "regimes": blocks,
        "atelier": workbench,
        "revue": {k: review[k] for k in ("pistes", "total", "synthese")},
        "proposition": {"motif": proposal["constat"], "retouche": proposal["modification"],
                        "article": outcome["article"], "url": outcome["url"],
                        "retire": [r["ref"] for r in outcome["renvois_retires"]],
                        "ajoute": [r["ref"] for r in outcome["renvois_ajoutes"]],
                        "a_verifier": proposal["points_a_verifier"]},
    }


def render(payload, *, compact=False):
    embed = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = (HERE / "gabarit.html").read_text(encoding="utf-8")
    app = (HERE / "app.js").read_text(encoding="utf-8").replace(
        "/* CARTE */", (HERE / "carte.js").read_text(encoding="utf-8"), 1)
    app = app.replace("/* ATELIER */", "\n".join((HERE / f).read_text(encoding="utf-8")
                                                    for f in ("atelier.js", "atelier-vue.js")), 1)
    if compact:
        embed = base64.b64encode(gzip.compress(embed.encode("utf-8"), mtime=0)).decode("ascii")
        html = html.replace('id="data"', 'id="data" data-encoding="gzip-base64"', 1)
        app = """(async () => {
    const node = document.querySelector("#data");
    const zipped = Uint8Array.from(atob(node.textContent.trim()), c => c.charCodeAt(0));
    const stream = new Blob([zipped]).stream().pipeThrough(new DecompressionStream("gzip"));
    node.textContent = await new Response(stream).text();
""" + app + """
})().catch(err => {
    const panel = document.querySelector("#panel");
    panel.textContent = "Le navigateur n’a pas pu ouvrir l’archive LexDiff. Essaie un navigateur à jour.";
    console.error(err);
});
"""
    # Transform the template before injecting arbitrary source strings.
    return html.replace("/* STYLES */", (HERE / "style.css").read_text(encoding="utf-8"), 1).replace(
        "/* APPLICATION */", app, 1).replace("<!-- DONNEES -->", embed, 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-o", type=Path, default=ROOT / "LexDiff.html")
    p.add_argument("--corpus", type=Path, help="Autre export normalisé de LexDiff")
    p.add_argument("--archive-legi", type=Path, action="append", default=[], help="Stock XML, puis différentiels en ordre")
    p.add_argument("--reformes", type=Path, help="Variantes de refonte à simuler dans le corpus choisi")
    p.add_argument("--pistes-ia", type=Path, action="append", default=[], help="Pistes IA JSON à valider et embarquer")
    p.add_argument("--generer", action="store_true", help="Détecter et simuler automatiquement des propositions")
    p.add_argument("--liens-publics", action="store_true", help="Afficher la navigation entre les codes de la démo publique")
    p.add_argument("--index-actes", type=Path, help="Index LEGI avec preuves par acte du JORF")
    p.add_argument("--comparer-depuis", type=date.fromisoformat, help="Ajouter une comparaison avec l’instantané")
    p.add_argument("--compact", action="store_true", help="Compresser les données de la page autonome")
    args = p.parse_args()
    payload = data(args.archive_legi, args.corpus, args.reformes, automatic=args.generer,
                   acts_file=args.index_actes, compare_since=args.comparer_depuis)
    if args.liens_publics:
        payload["codes_publics"] = [
            ["Code de l’énergie", "https://polku.github.io/LexDiff/#actions"],
            ["Code de la route", "https://polku.github.io/LexDiff/route/#actions"],
            ["Code du travail", "https://polku.github.io/LexDiff/travail/#actions"],
        ]
    if args.pistes_ia:
        if not payload.get("atelier"):
            p.error("--pistes-ia nécessite --generer")
        payload["pistes_ia"] = charger_pistes_ia(payload["atelier"], args.pistes_ia)
    args.o.write_text(render(payload, compact=args.compact), encoding="utf-8")
    print(args.o)


if __name__ == "__main__":
    main()
