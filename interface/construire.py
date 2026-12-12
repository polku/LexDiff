"""Construit la démo LexDiff autonome à partir des entrées versionnées."""
import argparse
from datetime import date
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from comparer import compare
from corpus import read
from couplage import analyze, observations
from echeances import load
from linter import ENERGIE, materialize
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


def data():
    docs, fixtures = ROOT / "exemples", ROOT / "donnees"
    header, rows = read(fixtures / "energie-2026-10-31.jsonl.gz")
    last = date.fromisoformat(header["snapshot"])
    variants = compare(header, rows, date(2025, 1, 1), last)
    lifecycle = compare(header, rows, date(2026, 8, 15), date(2026, 8, 19),
                        lifecycle=load(docs / "echeances-energie.json"))
    real_links = [r for r in lifecycle["renvois"] if (r["article"], r["cible"]) == ("D321-30", "L143-6-1")]
    case = lifecycle["renvois_source_a_verifier"] + real_links
    native = materialize([docs / "legi-delta-natif-extrait.tar.gz"], {ENERGIE})
    groups = analyze(observations(native))
    review = rank(header, rows, last, top=300,
                  cache=json.loads((fixtures / "candidats-2026-10-31.json").read_text(encoding="utf-8")))
    proposal = json.loads((docs / "revue-D142-10.json").read_text(encoding="utf-8"))
    outcome = simulate(header, rows, proposal, last)
    return {
        "snapshot": str(last), "source": header["source"],
        "historique": {k: variants[k] for k in ("avant", "apres", "actifs_avant", "actifs_apres", "synthese")}
        | {"articles": [link_diff(x) for x in variants["articles"]]},
        "lifecycle": {"avant": lifecycle["avant"], "apres": lifecycle["apres"], "renvois": case},
        "couplage": groups | {"versions": len(native)},
        "revue": {k: review[k] for k in ("pistes", "total", "synthese")},
        "proposition": {"motif": proposal["constat"], "retouche": proposal["modification"],
                        "article": outcome["article"], "url": outcome["url"],
                        "retire": [r["ref"] for r in outcome["renvois_retires"]],
                        "ajoute": [r["ref"] for r in outcome["renvois_ajoutes"]],
                        "a_verifier": proposal["points_a_verifier"]},
    }


def render(payload):
    embed = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = (HERE / "gabarit.html").read_text(encoding="utf-8")
    # Replace the empty slot before injecting arbitrary source strings.
    return html.replace("/* STYLES */", (HERE / "style.css").read_text(encoding="utf-8"), 1).replace(
        "/* APPLICATION */", (HERE / "app.js").read_text(encoding="utf-8"), 1).replace(
        "<!-- DONNEES -->", embed, 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-o", type=Path, default=ROOT / "LexDiff.html")
    args = p.parse_args()
    args.o.write_text(render(data()), encoding="utf-8")
    print(args.o)


if __name__ == "__main__":
    main()
