"""Normalise un export AgentPublic du Code de l'énergie sans masquer son périmètre."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import re

from linter import Article, CHAUFFAGE, ENERGIE, normalize, parse_date

SOURCE = ("https://huggingface.co/datasets/AgentPublic/legi/resolve/"
          "459f3ac771d168feb48ef6a3e329fb284475d147/"
          "data/legi-latest/legi_code_de_l_energie/legi_code_de_l_energie_part_0.parquet")
SOURCE_SHA = "983fd9f5050a63e22dd7aee0c945efdad7650d3860e4c7dd6094e185556e8d10"
SNAPSHOT = date(2026, 10, 31)


def read(path: Path):
    with gzip.open(path, 'rt', encoding='utf8') as f:
        header = json.loads(next(f))
        raw = [json.loads(x) for x in f]
    if header["code"] != ENERGIE:
        raise ValueError("Format attendu : corpus normalisé du Code de l’énergie")
    if len(raw) != header["versions"]:
        raise ValueError("Corpus incomplet")
    return header, raw


def typed(rows: list[dict]) -> list[Article]:
    return [Article(r["id"], ENERGIE, normalize(r["numero"]), parse_date(r["debut"]),
                    parse_date(r["fin"]), r["etat"],
                    ((CHAUFFAGE, None, None),) if "limitation de la température de chauffage" in r["section"] else (),
                    "\n\n".join(r["fragments"]))
            for r in rows]


def export(src: Path, dest: Path, vectors: Path | None) -> None:
    import duckdb
    import numpy as np

    with src.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != SOURCE_SHA:
        raise ValueError("Le SHA-256 ne correspond pas à l’export épinglé.")

    data = defaultdict(list)
    with duckdb.connect() as db:
        cursor = db.execute("""
            SELECT doc_id, number, start_date, end_date, status, subtitles,
                   chunk_index, text, "embeddings_bge-m3"
            FROM read_parquet(?) ORDER BY doc_id, chunk_index
        """, [str(src)])
        for row in cursor.fetchall():
            data[row[0]].append(row)
    normalized, vector_ids, means = [], [], []
    for ident, chunks in data.items():
        first = chunks[0]
        if not re.fullmatch(r"LEGIARTI\d{12}", ident) or any(row[1:6] != first[1:6] for row in chunks):
            raise ValueError(f"Métadonnées incohérentes : {ident}")
        if [r[6] for r in chunks] != list(range(1, len(chunks) + 1)):
            raise ValueError(f"Fragments manquants ou non uniques : {ident}")
        normalized.append(dict(id=ident, numero=first[1], debut=first[2], fin=first[3],
                               etat=first[4], section=first[5] or "",
                               fragments=[c[7] for c in chunks]))
        if vectors:
            v = np.asarray([json.loads(r[8]) for r in chunks], dtype=np.float32).mean(axis=0)
            norm = np.linalg.norm(v)
            if not np.isfinite(norm) or norm <= 0:
                raise ValueError(f"Vecteur invalide : {ident}")
            vector_ids.append(ident)
            means.append(v/norm)
    header = dict(code=ENERGIE, source=SOURCE, sha256=actual, snapshot=str(SNAPSHOT),
                  licence="Etalab 2.0", versions=len(normalized), fragments=sum(map(len,data.values())),
                  producteur="DILA (données LEGI), traitement et embeddings BGE-M3 : AgentPublic")
    with dest.open('wb') as f, gzip.GzipFile(fileobj=f, mode='wb', filename='', mtime=0) as zz:
        for record in [header,*normalized]:
            zz.write((json.dumps(record,ensure_ascii=False,separators=(',',':'))+"\n").encode())
    if vectors:
        np.savez_compressed(vectors, ids=np.asarray(vector_ids), vectors=np.asarray(means))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("parquet",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--vectors",type=Path)
    a=p.parse_args()
    export(a.parquet,a.output,a.vectors)

if __name__=="__main__":
    main()
