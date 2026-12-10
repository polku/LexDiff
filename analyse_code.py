"""Audit statique, graphe et recherche de candidats pour le Code de l’énergie."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import difflib
import json
from pathlib import Path
import re
import sys

from corpus import read, typed
from catalogue import registry as names_for
from linter import DEFAULT_NAMES
from linter import ENERGIE, audit, fold

WORD = re.compile(r"[a-z0-9]+")
LABELS = {"résolu":"résolus", "abrogé":"vers une cible marquée abrogée", "hors corpus":"non résolus dans le corpus",
          "ambigu":"ambigus", "mention à vérifier":"mentions à vérifier"}

def tokens(s):
    return set(WORD.findall(fold(s)))

def same_section(a,b):
    return a["section"] == b["section"] and bool(a["section"])

def jaccard(a,b):
    return len(a&b)/len(a|b) if a|b else 0.0

def make_pair(a,b, score, dialect):
    ta,tb = tokens(" ".join(a["fragments"])),tokens(" ".join(b["fragments"]))
    signal="formulation très proche" if jaccard(ta,tb) >= .78 else "proximité thématique"
    return dict(a=a["id"], b=b["id"], numero_a=a["numero"], numero_b=b["numero"],
                score=round(float(score),5), methode=dialect,
                jaccard=round(jaccard(ta,tb),5), meme_section=same_section(a,b),
                signal=signal, statut="à relire")

def section_signals(ids, arr, by_id):
    """Points éloignés de leur section : liste de lecture, pas jugement."""
    import numpy as np
    groups=defaultdict(list)
    for i,ident in enumerate(ids):
        sec=by_id[str(ident)]["section"].strip()
        if sec:
            groups[sec].append(i)
    entries=[]
    for group in groups.values():
        if len(group)<8:
            continue
        vectors=arr[group]
        total=vectors.sum(axis=0)
        # Centroid leave-one-out afin qu’un article ne se rapproche pas de lui-même.
        other=total-vectors
        similarities=(vectors*other).sum(axis=1)/np.maximum(np.linalg.norm(other,axis=1),1e-8)
        median=float(np.median(similarities))
        for i,v in zip(group,similarities):
            a=by_id[str(ids[i])]
            if median-float(v) >= .12 and sum(map(len, a["fragments"])) >= 120:
                entries.append(dict(id=a["id"], numero=a["numero"], section=a["section"],
                                    delta=round(median-float(v),5), statut="placement à vérifier"))
    return sorted(entries,key=lambda x:(-x["delta"],x["id"]))[:20]

def numeric_differences(a,b):
    # Relever les quantités munies d'une unité et ignorer la numérotation des articles.
    units=r"(?:%|€|euros?|heures?|jours?|mois|ans?|kW|MW|GW|kWh|MWh|GWh)"
    expr=re.compile(rf"(?<![\w.-])\d+(?:[.,]\d+)?\s*{units}(?=\W|$)",re.I)
    norm=lambda row: {" ".join(x.lower().split()) for x in expr.findall(" ".join(row["fragments"]))}
    left,right=norm(a),norm(b)
    return dict(a=sorted(left-right),b=sorted(right-left)) if left and right and left!=right else None

def semantic(active, by_id, path:Path, limit:int, source_sha:str, at:date):
    import numpy as np
    pairs={}
    with np.load(path,allow_pickle=False) as vectors:
        if "source_sha256" in vectors and vectors["source_sha256"].item()!=source_sha:
            raise ValueError("Vecteurs issus d’une autre version du corpus.")
        if "date_audit" in vectors and vectors["date_audit"].item()!=str(at):
            raise ValueError("Date différente de celle des vecteurs.")
        model=str(vectors["modele"].item()) if "modele" in vectors else "BGE-M3"
        ids = vectors["ids"]
        arr = vectors["vectors"]
        if arr.ndim != 2 or len(arr)!=len(ids) or len(set(ids))!=len(ids) or not np.isfinite(arr).all():
            raise ValueError("Format des vecteurs incorrect")
        ix=[i for i,v in enumerate(ids) if v in active]
        ids=ids[ix]
        arr=arr[ix]
        if len(ix)<2:
            return [], []
        outliers=section_signals(ids,arr,by_id)
        for batch in range(0,len(ids),128):
            sim=arr[batch:batch+128] @ arr.T
            for offset, row in enumerate(sim):
                i=batch+offset
                row[i]=-2
                for j in np.argsort(-row,kind="stable")[:3]:
                    pair=tuple(sorted((str(ids[i]),str(ids[j]))))
                    pairs[pair]=max(float(row[j]), pairs.get(pair, -2))
    raw=[]
    for (a,b),score in sorted(pairs.items(),key=lambda x:(-x[1],x[0]))[:limit]:
        raw.append(make_pair(by_id[a],by_id[b],score,model+" / cosinus"))
        contrast=numeric_differences(by_id[a],by_id[b])
        if contrast:
            raw[-1]["écarts_chiffrés_à_vérifier"]=contrast
    return raw,outliers

def synonyms_level(s):
    # Seul le texte est comparé ; aucun numéro, délai, négation ou ponctuation
    # n’est retiré. La normalisation ne concerne que les espaces.
    return " ".join(s.split())

def exact_matches(active, by_id):
    texts=defaultdict(list)
    for i in sorted(active):
        a=by_id[i]
        if len(a["fragments"]) != 1:
            continue
        text=synonyms_level(a["fragments"][0])
        if len(text)>=60:
            texts[text].append(a)
    out=[]
    for same in texts.values():
        for i,a in enumerate(same):
            for b in same[i+1:]:
                out.append(make_pair(a,b,1.0,"égalité textuelle"))
    return out

def analyze(header, rows, at, vectors=None, n=30, cache=None, *,
            supporting=(), registry=None, section="", mentions=None):

    if at > date.fromisoformat(header["snapshot"]):
        raise ValueError("Date postérieure à l’instantané : fournir une source plus récente.")
    extra=list(supporting)
    codes_loaded=[header["code"],*(h["code"] for h,_ in extra)]
    if len(codes_loaded)!=len(set(codes_loaded)):
        raise ValueError("Un seul instantané par code : ne pas charger deux corpus du même code.")
    if any(at > date.fromisoformat(h["snapshot"]) for h,_ in extra):
        raise ValueError("Un corpus d’indexation est trop ancien pour la date d’analyse.")
    title=header.get("titre","Code de l’énergie" if header["code"]==ENERGIE else header["code"])
    codes=[{"code":h["code"],"titre":h.get("titre",h["code"])} for h,_ in extra]
    codes.append({"code":header["code"],"titre":title})
    names=dict(DEFAULT_NAMES)
    for k,v in names_for(codes).items():
        names[k]=v
    if registry:
        for k,v in registry.items():
            names[k]=v
    typed_rows=typed(rows)+[a for _,rs in extra for a in typed(rs)]
    pilot, findings=audit(typed_rows,at,header["code"],section,names,mentions)
    by_id={r["id"]:r for r in rows}
    active={a.id for a in pilot}
    if not active:
        raise ValueError("Aucun article applicable dans ce corpus à la date choisie.")
    if vectors:
        nearby,outliers=semantic(active,by_id,vectors,n,header["sha256"],at)
    elif cache:
        if cache["date"]!=str(at) or cache["sha256"]!=header["sha256"]:
            raise ValueError("Cache sémantique d’un corpus ou d’une date différente.")
        nearby,outliers=cache["candidats"][:n],cache.get("placements",[])
    else:
        nearby,outliers=[],[]
    edges={(f.source.rsplit("/",1)[1],u.rsplit("/",1)[1])
           for f in findings if f.status=="résolu" for u in f.targets
           if u.rsplit("/",1)[1] in active}
    code_for_id={a.id:a.code for a in typed_rows}
    cross={(f.source.rsplit("/",1)[1],u.rsplit("/",1)[1])
           for f in findings if f.status=="résolu" for u in f.targets
           if code_for_id.get(u.rsplit("/",1)[1]) != header["code"]}
    outside_section={(f.source.rsplit("/",1)[1],u.rsplit("/",1)[1])
                     for f in findings if f.status=="résolu" for u in f.targets
                     if code_for_id.get(u.rsplit("/",1)[1]) == header["code"] and u.rsplit("/",1)[1] not in active}
    reciprocals=sorted({tuple(sorted((a,b))) for a,b in edges if a!=b and (b,a) in edges})
    return dict(date=str(at), provenance=header, index_externes=[h for h,_ in extra], actifs=len(pilot), constats=dict(Counter(f.status for f in findings)),
                ids_actifs=sorted(active),
                renvois=[dict(article=f.article,source=f.source,cible=f.ref,statut=f.status,
                              extrait=f.excerpt,liens=f.targets,precision=f.detail) for f in findings],
                graphe={"aretes":sorted(edges),"renvois_reciproques":reciprocals,"aretes_intercodes":sorted(cross),"aretes_hors_section":sorted(outside_section)},
                repetitions=exact_matches(active,by_id), candidats_semantiques=nearby,
                candidats_placement=outliers)

def link(a, label=None):
    return f"[{label or a}](https://www.legifrance.gouv.fr/codes/article_lc/{a})"

def view(result, by_id):
    n=result["constats"]
    src=result["provenance"]
    out=[f"# Audit · {src.get('titre','Code de l’énergie')}", "",
         f"**Instantané du {src['snapshot']} · Date d’analyse : {result['date']}**", "",
         f"Corpus : {result['actifs']:,} articles applicables parmi {src['versions']:,} versions du [jeu de données]({src['source']})."
         .replace(",","\u202f"), "",
         src.get("notice","Texte DILA retravaillé par AgentPublic. Les fragments restent séparés et peuvent se chevaucher. "
                 "Ce n’est pas une validation juridique."), "",
         "## Contrôles déterministes", ""]
    if result["index_externes"]:
        out += ["Codes indexés en plus : " + ", ".join(h.get("titre",h["code"]) for h in result["index_externes"]) + ".", ""]
    out += [f"- {count} {LABELS.get(status,status)}" for status,count in sorted(n.items(),key=lambda x:-x[1])]
    out += [f"- {len(result['graphe']['aretes'])} liens uniques dans le graphe ; "
            f"{len(result['graphe']['renvois_reciproques'])} paires de renvois réciproques ; "
            f"{len(result['graphe']['aretes_intercodes'])} liens résolus vers d’autres codes.",
            "- Un renvoi non résolu n’est pas présumé cassé. Un renvoi réciproque peut être intentionnel.", ""]
    out += ["### Exemples à vérifier",""]
    show=[f for f in result["renvois"] if f["statut"] in {"abrogé","ambigu","mention à vérifier"}][:15]
    for f in show:
        out.append(f"- [{f['article']}]({f['source']}) → {f['cible']} : **{f['statut']}**. {f['extrait']}")
    out += ["","## Répétitions textuelles et candidats sémantiques","",
            "Même formulation ≠ même périmètre. Une similarité élevée n’établit ni contradiction, ni redondance. "
            "Comparer acteurs, champ, dates, conditions, exceptions et sanctions avant de proposer un diff.","",
            f"Répétitions exactes : {len(result['repetitions'])} paires (articles à un seul fragment, texte ≥ 60 caractères).",""]
    for p in (result["repetitions"][:12]+result["candidats_semantiques"][:15]):
        out.append(f"- {link(p['a'],p['numero_a'])} ↔ {link(p['b'],p['numero_b'])} · {p['methode']} "
                   f"{p['score']:.3f} · {p['signal']}."
                   + (" Seuils ou délais différents : à comparer." if p.get("écarts_chiffrés_à_vérifier") else ""))
    out += ["","## Placement dans le code : pistes de relecture","",
            "Distance relative aux autres articles du même groupe. Un sujet rare, une définition ou une exception "
            "peut être parfaitement à sa place.",""]
    out += [f"- {link(s['id'],s['numero'])} · écart au voisinage de section : {s['delta']:.3f}"
            for s in result["candidats_placement"][:8]]
    out += ["","Le JSON contient les alertes, le graphe et les candidats complets pour cette exécution."]
    return "\n".join(out)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus",type=Path)
    p.add_argument("--date",type=date.fromisoformat)
    p.add_argument("--index-corpus",type=Path,action="append",default=[],
                   help="Corpus normalisé supplémentaire pour résoudre les renvois externes")
    p.add_argument("--catalogue",type=Path,help="Catalogue LEGI des titres et identifiants")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--vectors",type=Path)
    g.add_argument("--cache",type=Path)
    p.add_argument("--top",type=int,default=30)
    p.add_argument("--json",type=Path,required=True)
    p.add_argument("--rapport",type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.top<=300:
        p.error("--top doit être entre 1 et 300")
    try:
        h,r=read(a.corpus)
        at=a.date or date.fromisoformat(h["snapshot"])
        cache=json.loads(a.cache.read_text()) if a.cache else None
        index=[read(p) for p in a.index_corpus]
        cats=names_for(json.loads(a.catalogue.read_text())) if a.catalogue else None
        result=analyze(h,r,at,a.vectors,a.top,cache,supporting=index,registry=cats)
        a.json.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        a.rapport.write_text(view(result,{x["id"]:x for x in r}))
    except (OSError,ValueError,KeyError) as e:
        print(f"Erreur : {e}",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
