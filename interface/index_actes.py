"""Construit un index reproductible des actes du JORF pour un code LEGI."""
import argparse
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from corpus import read, typed
from couplage import analyze, observations
from linter import materialize

# The order is part of the persisted format.
FIELDS = ("acte", "date_signature", "operation", "article_acte", "code", "numero", "version", "nature", "numero_texte")


def index(header, rows, native, source, digest):
    at = date.fromisoformat(header["snapshot"])
    active = {a.id: a.num for a in typed(rows) if a.active_at(at)}
    active_xml = {a.id for a, _ in native.values() if a.active_at(at)}
    # Retain earlier as well as current versions. Exclude versions wholly in the
    # future of the snapshot, even when the underlying act was signed earlier.
    within = {k: (a, raw) for k, (a, raw) in native.items() if not a.start or a.start <= at}
    rows_by_key = {
        tuple(r[k] for k in FIELDS) for r in observations(within)
        if not r["date_signature"] or r["date_signature"] <= header["snapshot"]
    }
    linked = {r[FIELDS.index("numero")] for r in rows_by_key}
    return {
        "schema": 1, "code": header["code"], "instantane": header["snapshot"],
        "source": source, "sha256_stock": digest, "versions": len(within),
        "version_ids": sorted(within),
        "actifs_corpus": len(active), "actifs_xml": len(active_xml),
        "actifs_retrouves": len(active.keys() & active_xml),
        "actifs_sans_version_xml": sorted(active.keys() - active_xml),
        "actifs_avec_acte": len({n for n in active.values() if n in linked}),
        "numeros_historiques": len({a.num for a, _ in within.values()}),
        "observations": sorted(rows_by_key, key=lambda row: tuple(v or "" for v in row)),
    }


def write_index(path, data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    path.write_bytes(gzip.compress(raw, mtime=0))


def read_index(path):
    with gzip.open(path, "rt", encoding="utf-8") as file:
        data = json.load(file)
    if (data["schema"] != 1 or len(data["version_ids"]) != data["versions"]
            or not 0 <= data["actifs_retrouves"] <= data["actifs_corpus"]
            or not 0 <= data["actifs_avec_acte"] <= data["actifs_corpus"]):
        raise ValueError("Index d’actes invalide")
    return data


def bundle(indexed):
    obs = (dict(zip(FIELDS, r, strict=True)) for r in indexed["observations"])
    result = analyze(obs)
    # Keep the complete evidence in the versioned index, but avoid duplicating
    # the proof objects twice in the browser payload (pairs + groups).
    for pair in [*result["paires"], *(p for g in result["groupes"] for p in g["paires"])]:
        for i, s in enumerate(pair["sources"]):
            pair["sources"][i] = {k: s[k] for k in ("id", "url", "date_signature", "nature", "numero_texte") if k in s}
    return result | {k: indexed[k] for k in (
        "code", "instantane", "source", "versions", "actifs_corpus", "actifs_xml", "actifs_retrouves", "actifs_avec_acte", "numeros_historiques"
    )} | {"extrait": indexed["actifs_corpus"] != indexed["actifs_retrouves"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--stock", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    header, rows = read(args.corpus)
    with args.stock.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    data = index(header, rows, materialize([args.stock], {header["code"]}), args.source, digest)
    write_index(args.o, data)
    print(json.dumps({k:v for k,v in data.items() if k not in {"observations", "version_ids"}}, ensure_ascii=False))
    result=bundle(data)
    print(json.dumps({k:len(result[k]) for k in ("groupes","paires","actes_ecartes_taille")}|{"actes_retenus":result["actes_retenus"]}))


if __name__ == "__main__":
    main()
