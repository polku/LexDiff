"""Crée un tar.gz réduit, traçable, à partir du stock DILA et de ses différentiels."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

from linter import ENERGIE, PENAL, materialize

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources", nargs="+", type=Path)
    p.add_argument("-o", "--output", required=True, type=Path)
    args = p.parse_args()
    stock, *deltas = args.sources
    orders = [x.name for x in deltas]
    if not stock.name.startswith("Freemium_legi_global_") or orders != sorted(set(orders)):
        p.error("donner le stock Freemium, puis les différentiels dans l’ordre chronologique, sans doublons")

    def info(path):
        with path.open("rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()
        return {"source": "https://echanges.dila.gouv.fr/OPENDATA/LEGI/" + path.name, "sha256": sha}

    raw = materialize(args.sources, {ENERGIE, PENAL})
    selected = {i: (a, data) for i, (a, data) in raw.items()
                if a.code == ENERGIE or (a.code == PENAL and a.num == "131-13")}
    if not any(a.code == ENERGIE for a, _ in selected.values()):
        p.error("aucun article du Code de l’énergie trouvé")
    manifest = {
        "licence": "Licence Ouverte / Etalab 2.0",
        "producteur": "Direction de l’information légale et administrative (DILA)",
        "selection": "Code de l’énergie complet tel que fourni ; Code pénal limité à l’article 131-13, toutes versions présentes.",
        "archives_appliquees_dans_l_ordre": [info(x) for x in args.sources],
        "versions": len(selected),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as file, gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            def add(name, data):
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
            for ident, (a, data) in sorted(selected.items()):
                add(f"{a.code}/{ident}.xml", data)
            add("source.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
    print(f"{len(selected)} versions, {args.output.stat().st_size:,} octets")
if __name__ == "__main__":
    main()
