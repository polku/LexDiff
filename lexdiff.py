"""Audit natif multi-code : sélectionner les codes et leur périmètre, pas le moteur."""
from __future__ import annotations

import argparse
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tarfile

from analyse_code import analyze, view
from catalogue import catalogue, identifier, registry
import comparer
import couplage
import export_git
import documenter
import simuler
import trier
from linter import DILA, DEFAULT_NAMES, load


def rows_for(articles, code):
    return [dict(id=a.id,code=a.code,numero=a.num,debut=str(a.start) if a.start else None,
                 fin=str(a.end) if a.end else None,etat=a.state,
                 sections_cids=[[sid,str(d) if d else None,str(f) if f else None] for sid,d,f in a.sections],
                 section=" / ".join(sorted({sid for sid,_,_ in a.sections})),fragments=[a.text])
            for a in articles if a.code==code]


def payload_header(rows, code, entries, snapshot, paths):
    title=next((x["titre"] for x in entries if x["code"]==code),
               next((k for k,v in DEFAULT_NAMES.items() if v==code),code))
    sha=hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(code=code,titre=title,source=DILA,sha256=sha,snapshot=str(snapshot),
                archives=[p.name for p in paths],versions=len(rows),fragments=len(rows),
                notice="XML natif LEGI : la couverture dépend des archives fournies. "
                       "Un différentiel seul n’est pas un code complet et ne suffit pas à vérifier un renvoi absent.")


def select_archives(paths, entries, value, extras, snapshot):
    code=identifier(value,entries)
    external=list(dict.fromkeys(c for x in extras if x for c in [identifier(x,entries)] if c!=code))
    articles=load(paths,{code,*external})
    primary=rows_for(articles,code)
    if not primary:
        raise ValueError(f"Aucun article du code {code} dans les fichiers fournis.")
    others=[]
    for c in external:
        index=rows_for(articles,c)
        if not index:
            raise ValueError(f"Code d’indexation {c} absent des fichiers fournis.")
        others.append((payload_header(index,c,entries,snapshot,paths),index))
    return payload_header(primary,code,entries,snapshot,paths),primary,others


def save_corpus(dest, header, rows):
    with dest.open("wb") as file, gzip.GzipFile(filename="",fileobj=file,mode="wb",mtime=0) as g:
        for record in [header,*rows]:
            g.write((json.dumps(record,ensure_ascii=False,separators=(",",":"))+"\n").encode())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("audit","normaliser"):
        sp=sub.add_parser(name)
        sp.add_argument("sources",nargs="+",type=Path,help="stock puis différentiels, dans l’ordre")
        sp.add_argument("--code",required=True,help="titre du code ou identifiant LEGITEXT")
        sp.add_argument("--catalogue",type=Path,help="catalogue généré au préalable par catalogue.py")
        sp.add_argument("--instantane",required=True,type=date.fromisoformat,
                        help="date de couverture du dernier fichier inclus, vérifiée par l’opérateur")
        if name=="audit":
            sp.add_argument("--date",type=date.fromisoformat)
            sp.add_argument("--section",default="")
            sp.add_argument("--indexer",action="append",default=[])
            sp.add_argument("--mention",action="append",default=[],
                            help="intitulé à signaler sans lui attribuer un statut ; désactivé par défaut")
            sp.add_argument("--json",type=Path,required=True)
            sp.add_argument("--rapport",type=Path,required=True)
        else:
            sp.add_argument("-o","--output",type=Path,required=True)
    comparer.configure(sub.add_parser("comparer", help="comparer deux dates d’un corpus normalisé"))
    simuler.configure(sub.add_parser("simuler", help="mesurer l’effet d’une retouche sur ses renvois"))
    trier.configure(sub.add_parser("trier", help="prioriser les répétitions et écarts à relire"))
    documenter.configure(sub.add_parser("documenter", help="rattacher des annotations de revue aux passages"))
    couplage.configure(sub.add_parser("couplage", help="regrouper les articles touchés par les mêmes actes"))
    export_git.configure(sub.add_parser("export-git", help="rejouer les états applicables dans un dépôt Git neuf"))
    a=p.parse_args()
    try:
        if a.command=="comparer":
            return comparer.run(a)
        if a.command=="simuler":
            return simuler.run(a)
        if a.command=="trier":
            return trier.run(a)
        if a.command=="documenter":
            return documenter.run(a)
        if a.command=="couplage":
            return couplage.run(a)
        if a.command=="export-git":
            return export_git.run(a)
        # Si fourni, le catalogue évite de relire le stock pour ses seules notices.
        entries=json.loads(a.catalogue.read_text()) if a.catalogue else catalogue(a.sources,a.instantane)
        header,rows,others=select_archives(a.sources,entries,a.code,getattr(a,"indexer",[]),a.instantane)
        if a.command=="normaliser":
            save_corpus(a.output,header,rows)
            return 0
        at=a.date or a.instantane
        result=analyze(header,rows,at,supporting=others,registry=registry(entries),
                       section=a.section,mentions=tuple(a.mention))
        a.json.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        a.rapport.write_text(view(result,{r["id"]:r for r in rows}))
    except (OSError,ValueError,TypeError,KeyError,EOFError,StopIteration,tarfile.TarError) as err:
        print(f"Erreur : {err or 'corpus vide'}",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
