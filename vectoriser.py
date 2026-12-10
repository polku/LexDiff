"""Vectorise un corpus normalisé à l’aide d’un modèle d’embeddings LM Studio local."""
from __future__ import annotations

import argparse
from datetime import date
import json
import math
from pathlib import Path
import sys
import textwrap
from urllib.request import build_opener, ProxyHandler, Request

from corpus import read, typed
from revue import NoRedirect


def local_embeddings(chunks, model, port, client):
    payload=dict(model=model,input=chunks)
    req=Request(f"http://127.0.0.1:{port}/v1/embeddings",data=json.dumps(payload).encode(),
                headers={"Content-Type":"application/json"})
    with client.open(req,timeout=120) as res:
        raw=res.read(16_000_001)
    if len(raw)>16_000_000:
        raise ValueError("Réponse locale trop volumineuse.")
    try:
        records=json.loads(raw)["data"]
        items=sorted(records,key=lambda item:item["index"])
        if [item["index"] for item in items]!=list(range(len(chunks))):
            raise ValueError("Embeddings manquants ou indices en double.")
        values=[item["embedding"] for item in items]
        if (not values or not isinstance(values[0],list) or not values[0] or
            any(not isinstance(vec,list) or len(vec)!=len(values[0]) or
                any(type(x) not in {int,float} or not math.isfinite(x) for x in vec)
                for vec in values)):
            raise ValueError("Vecteurs d’embedding invalides.")
        return values
    except (KeyError,TypeError) as err:
        raise ValueError("Réponse d’embedding non conforme.") from err


def chunks_for(row, width):
    head=f"{row['numero']}\n"
    if not any(t.strip() for t in row["fragments"]):
        return []
    size=width-len(head)
    return [head+part for fragment in row["fragments"] for part in textwrap.wrap(fragment,size)]


def vectorise(rows, at, model, port=1234, batch=16, width=2600, *, client=None):
    import numpy as np
    if not isinstance(model,str) or not model.strip() or not (1<=port<=65535 and 1<=batch<=64 and 300<=width<=8000):
        raise ValueError("Vérifier le modèle, le port, la taille du lot et des fragments.")
    if client is None:
        client=build_opener(ProxyHandler({}),NoRedirect())
    ids={a.id for a in typed(rows) if a.active_at(at)}
    work=[(r["id"], text) for r in rows if r["id"] in ids for text in chunks_for(r,width)]
    if not work:
        raise ValueError("Aucun article applicable avec du texte à vectoriser.")
    sums,counts={},{}
    dimension=None
    for i in range(0,len(work),batch):
        subset=work[i:i+batch]
        values=local_embeddings([t for _,t in subset],model,port,client)
        for (ident,_),vector in zip(subset,values):
            if dimension is not None and dimension!=len(vector):
                raise ValueError("Dimension du modèle variable d’un lot à l’autre.")
            dimension=len(vector)
            v=np.asarray(vector,dtype=np.float32)
            if not np.isfinite(v).all():
                raise ValueError("Valeur hors limites du format des vecteurs.")
            if ident in sums:
                sums[ident]+=v
                counts[ident]+=1
            else:
                sums[ident]=v
                counts[ident]=1
    keys=sorted(sums)
    matrix=np.asarray([sums[k]/counts[k] for k in keys],dtype=np.float32)
    norm=np.linalg.norm(matrix,axis=1)
    if np.any(~np.isfinite(norm)) or np.any(norm<=0):
        raise ValueError("Vecteur local vide ou non fini.")
    return np.asarray(keys),matrix/norm[:,None]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus",type=Path)
    p.add_argument("-o","--output",required=True,type=Path)
    p.add_argument("--model",required=True)
    p.add_argument("--port",default=1234,type=int)
    p.add_argument("--date",type=date.fromisoformat)
    p.add_argument("--lot",default=16,type=int)
    p.add_argument("--taille",default=2600,type=int)
    a=p.parse_args()
    try:
        import numpy as np
        m,r=read(a.corpus)
        at=a.date or date.fromisoformat(m["snapshot"])
        if at>date.fromisoformat(m["snapshot"]):
            raise ValueError("Date postérieure à l’instantané.")
        if a.output.suffix!=".npz":
            raise ValueError("Le fichier de sortie doit finir par .npz.")
        ids,v=vectorise(r,at,a.model,a.port,a.lot,a.taille)
        np.savez_compressed(a.output,ids=ids,vectors=v,modele=a.model,
                            source_sha256=m["sha256"],date_audit=str(at))
    except (ImportError,OSError,ValueError) as err:
        print(f"Erreur : {err}",file=sys.stderr)
        return 2
    print(f"{len(ids)} articles vectorisés à la date {at}.")
    return 0

if __name__=="__main__":
    sys.exit(main())
