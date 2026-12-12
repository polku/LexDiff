"""Construit un corpus normalisé à partir d’articles XML LEGI, avec leur arborescence."""
import argparse
from datetime import date
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

from catalogue import CID_RE
from lexdiff import save_corpus
from linter import materialize, parse_date


def normalize_stock(paths, code, title, source, at, source_sha=None):
    if not CID_RE.fullmatch(code) or not source.startswith("https://"):
        raise ValueError("CID et provenance HTTPS requis.")
    native = materialize(paths, {code})
    rows = []
    for a, raw in sorted(native.values(), key=lambda item: item[0].id):
        if not a.start or a.start > at:
            continue
        ctx = ET.fromstring(raw).find("./CONTEXTE/TEXTE")

        effective = at if a.active_at(at) else a.start

        def section_paths(parent):
            paths = []
            for branch in parent.findall("./TM"):
                node = branch.find("./TITRE_TM")
                if node is None:
                    continue
                start, end = parse_date(node.get("debut")), parse_date(node.get("fin"))
                if (start and start > effective) or (end and end <= effective):
                    continue
                title = " ".join((node.text or "").split())
                prefix = (title,) if title else ()
                paths.extend(prefix + sub for sub in section_paths(branch) or [()])
            return list(dict.fromkeys(paths))

        paths_at_date = section_paths(ctx)
        section = " - ".join(paths_at_date[0]) if len(paths_at_date) == 1 else ""

        rows.append(dict(id=a.id, code=code, numero=a.num, debut=str(a.start),
                         fin=str(a.end) if a.end else None, etat=a.state,
                         section=section, fragments=[a.text],
                         sections_cids=[[sid, str(d) if d else None, str(f) if f else None]
                                        for sid, d, f in a.sections]))
    if not rows:
        raise ValueError("Aucune version dans le stock au périmètre et à la date demandés.")
    h = hashlib.sha256()
    for path in paths:
        with path.open("rb") as stream:
            h.update(hashlib.file_digest(stream, "sha256").digest())
    return dict(code=code, titre=title, source=source, snapshot=str(at),
                sha256=source_sha or h.hexdigest(), archives=[p.name for p in paths],
                versions=len(rows), fragments=len(rows), producteur="DILA (données LEGI)"), rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives", type=Path, nargs="+")
    p.add_argument("--code", required=True)
    p.add_argument("--titre", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--sha-source", help="Empreinte de l’archive source si les entrées sont un extrait")
    p.add_argument("--date", required=True, type=date.fromisoformat)
    p.add_argument("-o", type=Path, required=True)
    a = p.parse_args()
    save_corpus(a.o, *normalize_stock(a.archives, a.code, a.titre, a.source, a.date, a.sha_source))


if __name__ == "__main__":
    main()
