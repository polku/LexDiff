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

from catalogue import CID_RE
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
    code=header.get("code","")
    if not CID_RE.fullmatch(code) or not header.get("snapshot") or not header.get("sha256"):
        raise ValueError("En-tête de corpus normalisé invalide (code, instantané, SHA-256).")
    if len(raw) != header["versions"] or len({r["id"] for r in raw})!=len(raw):
        raise ValueError("Corpus incomplet ou identifiants en double")
    if any(r.get("code",code)!=code for r in raw):
        raise ValueError("Une version appartient à un autre code que celui du manifeste.")
    header.setdefault("titre","Code de l’énergie" if code==ENERGIE else code)
    return header, [r | {"code":code} for r in raw]


def section_dates(row):
    if "sections_cids" in row:
        return tuple((sid,parse_date(debut),parse_date(fin)) for sid,debut,fin in row["sections_cids"])
    if row.get("code",ENERGIE)==ENERGIE and "limitation de la température de chauffage" in row["section"]:
        return ((CHAUFFAGE,None,None),)
    return ()


def typed(rows: list[dict]) -> list[Article]:
    return [Article(r["id"], r.get("code",ENERGIE), normalize(r["numero"]), parse_date(r["debut"]),
                    parse_date(r["fin"]), r["etat"], section_dates(r),
                    "\n\n".join(r["fragments"]))
            for r in rows]

def export(src: Path, dest: Path, vectors: Path | None, *, code=ENERGIE,
           title="Code de l’énergie", source=SOURCE, source_sha=SOURCE_SHA, snapshot=SNAPSHOT) -> None:
    import duckdb
    import numpy as np

    with src.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != source_sha:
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
        normalized.append(dict(id=ident, code=code, numero=first[1], debut=first[2], fin=first[3],
                               etat=first[4], section=first[5] or "",
                               fragments=[c[7] for c in chunks]))
        if vectors:
            v = np.asarray([json.loads(r[8]) for r in chunks], dtype=np.float32).mean(axis=0)
            norm = np.linalg.norm(v)
            if not np.isfinite(norm) or norm <= 0:
                raise ValueError(f"Vecteur invalide : {ident}")
            vector_ids.append(ident)
            means.append(v/norm)
    header = dict(code=code, titre=title, source=source, sha256=actual, snapshot=str(snapshot),
                  licence="Etalab 2.0", versions=len(normalized), fragments=sum(map(len,data.values())),
                  producteur="DILA (données LEGI), traitement et embeddings BGE-M3 : AgentPublic")
    with dest.open('wb') as f, gzip.GzipFile(fileobj=f, mode='wb', filename='', mtime=0) as zz:
        for record in [header,*normalized]:
            zz.write((json.dumps(record,ensure_ascii=False,separators=(',',':'))+"\n").encode())
    if vectors:
        np.savez_compressed(vectors, ids=np.asarray(vector_ids), vectors=np.asarray(means),
                            source_sha256=actual, modele='BGE-M3')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("parquet",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--vectors",type=Path)
    p.add_argument("--code",default=ENERGIE)
    p.add_argument("--titre")
    p.add_argument("--source")
    p.add_argument("--sha256")
    p.add_argument("--instantane",type=date.fromisoformat)
    a=p.parse_args()
    if not CID_RE.fullmatch(a.code):
        p.error("--code doit être un CID LEGITEXT.")
    generic=any((a.titre,a.source,a.sha256,a.instantane)) or a.code!=ENERGIE
    if generic:
        if not (a.titre and a.source and a.source.startswith("https://") and
                a.sha256 and re.fullmatch(r"[a-f0-9]{64}",a.sha256) and a.instantane):
            p.error("Un export personnalisé exige --titre, --source HTTPS, --sha256 et --instantane.")
        export(a.parquet,a.output,a.vectors,code=a.code,title=a.titre,source=a.source,
               source_sha=a.sha256,snapshot=a.instantane)
    else:
        export(a.parquet,a.output,a.vectors)

if __name__=="__main__":
    main()
