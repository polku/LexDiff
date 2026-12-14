"""Reconstituer les régimes à partir du plan du code, sans comparer les textes entre eux."""
from collections import defaultdict
import hashlib
from math import log2
import re

from linter import fold

PREFIX = re.compile(r"^(?:chapitre|titre|livre|(?:sous[- ]?)?section|sous[- ]paragraphe|paragraphe)\s+[^:]+:\s*", re.I)
PARTIE = re.compile(r"^partie (?:legislative|reglementaire)(?: ancienne)?\s*(?:-\s*)?", re.I)
GENERIC = re.compile(r"^(?:chapitre unique|dispositions (?:generales|communes|diverses|particulieres)|principes(?: generaux)?|objet|champ d.application|definitions?)\.?$", re.I)
EXC = re.compile(r"derog|exception|suspension et report|exemption")
ROLES = [
    ("Exceptions et cas particuliers", re.compile(r"\b(de derogation|derog|par exception|ne s'appliqu|ne sont pas applicables|n'est pas applicable|sauf|dispens)")),
    ("Garanties et contreparties", re.compile(r"\b(contrepart|repos compensat|majorat|indemnit|volontariat|volontaires|ne peut etre sanctionne|refus de travaill)")),
    ("Procédure et décision", re.compile(r"\b(autorisation|decision|declaration|consultation|demande|avis)\b")),
    ("Sanctions et contrôle", re.compile(r"\b(amende|puni|contravention|sanction|constater les infractions)\b")),
    ("Règle générale", re.compile(r"\b(doit|doivent|est tenu|sont tenus|interdit|ne peut|ne peuvent|est donne|duree minimale|a droit|a le droit)\b")),
]
ACTORS = {
    "Préfet": r"prefet", "Ministre": r"ministre", "Maire": r"maire", "Employeur": r"employeur",
    "Inspection du travail": r"inspecteur du travail|inspection du travail",
    "Juridiction": r"tribunal|juridiction", "Commission": r"commission",
    "Autorité administrative": r"autorite administrative",
    "Accord collectif": r"accord collectif|accord d'entreprise|convention collective",
}
CONDITIONS = {
    "Délais ou durées": r"\b(?:\d+|un|une|deux|trois|quatre|cinq|dix|quinze|trente)\s+(?:heures?|jours?|semaines?|mois|ans?)\b",
    "Périmètre géographique": r"\b(?:zones? (?:touristiques?|commerciales?)|commune|outre-mer|zone frontaliere|territoire)\b",
    "Seuils chiffrés": r"\b(?:seuil|plafond|pourcentage)\b|\d\s*%",
    "Bénéficiaires distincts": r"\b(?:categorie|apprentis|mineurs|employeurs de|entreprises de)\b",
}


def clean(name):
    return PREFIX.sub("", name).strip(" .:-")


def canonical(name):
    return re.sub(r"[^a-z0-9]+", " ", fold(clean(name))).strip()


def scope(path):
    markers = [i for i,p in enumerate(path) if fold(p).startswith("chapitre")]
    # Preserve the title as a boundary when a chapter has no descriptive name.
    if markers:
        i = markers[-1]
    else:
        markers = [i for i,p in enumerate(path) if re.match(r"^(?:titre|livre)\b",fold(p))]
        if not markers:
            return None
        i = markers[-1]
    j = i
    while j>0 and GENERIC.fullmatch(fold(clean(path[j]))):
        j -= 1
    title = clean(path[j])
    # Skip shallow containers with no useful thematic title.
    if not title or re.match(r"^partie (?:legislative|reglementaire)",fold(title)):
        return None
    parts=[]
    for p in path[:j+1]:
        k=PARTIE.sub("",fold(p))
        if k:
            parts.append(canonical(k))
    # Structural numbering and L/R headers are not topic signals.
    return tuple(parts), title, i


def analyse(articles, chemins, renvois):
    by_topic = {}
    membership = {}
    for ix,a in enumerate(articles):
        path=chemins[a[2]]
        fit=scope(path)
        if not fit:
            continue
        key,title,pos=fit
        t=by_topic.setdefault(key,{"titre":title,"parent":clean(path[pos-1]) if pos else "",
                                   "chemin":list(path[:pos+1]),"indices":[],"branches":defaultdict(list)})
        t["indices"].append(ix)
        membership[ix]=key
        tail=[clean(p) for p in path[pos+1:] if clean(p)]
        # Keep distinct legal routes: e.g. legal authorization vs geographic exception.
        branch=" / ".join(tail[:3]) or "Dispositions du chapitre"
        t["branches"][branch].append(ix)

    external=defaultdict(set)
    for a,b,range_ in renvois:
        source,target=membership.get(a),membership.get(b)
        if source!=target and not range_:
            if source: external[source].add(b)
            if target: external[target].add(a)

    out=[]
    for key,t in by_topic.items():
        numbers={articles[i][0] for i in t["indices"]}
        if len(numbers)<3:
            continue
        id_ = "-".join(canonical(t["titre"]).split())[:65] + "-" + hashlib.sha256("/".join(key).encode()).hexdigest()[:8]
        roles={}
        actors=defaultdict(set)
        cond=defaultdict(set)
        per_branch={}
        for title,ids in t["branches"].items():
            branch_roles=defaultdict(set)
            branch_actors, branch_conditions = set(), set()
            texts=[]
            for ix in ids:
                for p in articles[ix][3].splitlines():
                    p=" ".join(p.split())
                    if len(p)<28:
                        continue
                    pl=fold(p)
                    for category,pattern in ROLES:
                        if not pattern.search(pl):
                            continue
                        branch_roles[category].add(articles[ix][0])
                        # Prefer general principles over special-case cutouts; keep evidence verbatim.
                        principle = category=="Règle générale" and "principes" in fold(title)
                        grade = 11*principle + 2*(len(p)<240) + int(bool(re.search(r"\b(?:doit|est donne|par derogation|contreparties)\b",pl)))
                        texts.append((grade,category,ix,p[:400]))
                    for name,pattern in ACTORS.items():
                        if re.search(rf"\b(?:{pattern})\b",pl):
                            actors[name].add(articles[ix][0])
                            branch_actors.add(name)
                    for name,pattern in CONDITIONS.items():
                        if re.search(pattern,pl):
                            cond[name].add(articles[ix][0])
                            branch_conditions.add(name)
            texts.sort(key=lambda x:(-x[0],x[2],x[1]))
            proofs={}
            for _,label,ix,p in texts:
                proofs.setdefault(label,[ix,p])
                picked=roles.setdefault(label,[])
                if not any(x[0]==ix or x[2]==title for x in picked) and len(picked)<4:
                    picked.append([ix,p,title])
            per_branch[title]=dict(titre=title,indices=ids,
                roles={k:len(v) for k,v in branch_roles.items()},preuves=list(proofs.items()),
                acteurs=sorted(branch_actors),conditions=sorted(branch_conditions),
                exception=bool(EXC.search(fold(title))))
        branches=list(per_branch.values())
        branches.sort(key=lambda b:("principes" not in fold(b["titre"]),fold(b["titre"])))
        n_ex=sum(b["exception"] for b in branches)
        n_actors=len(actors)
        # Evidence of distinct structural dimensions drives ranking, not just length.
        rank=6*log2(1+len(branches))+4*log2(1+n_ex)+2*min(n_actors,6)+2*len(roles)+1.2*log2(len(numbers))
        questions=[]
        if n_ex>=2:
            questions.append("Comparer les parcours dérogatoires : quand les conditions, l’autorité ou les garanties diffèrent-elles réellement ?")
        if "Procédure et décision" in roles and n_actors>=2:
            questions.append("Vérifier si une même demande, autorisation ou consultation passe par plusieurs circuits selon le cas.")
        if "Garanties et contreparties" in roles:
            questions.append("Repérer les garanties communes aux différents régimes avant de modifier leurs conditions d’application.")
        if not questions:
            questions.append("Vérifier ce que chaque sous-régime ajoute à la règle commune avant de proposer un regroupement.")
        t.update(id=id_,nombre=len(numbers),branches=branches,roles=roles,
                 exceptions=n_ex,acteurs=sorted([[a,len(ids)] for a,ids in actors.items()]),
                 conditions=sorted([[c,len(ids)] for c,ids in cond.items()]),
                 rattaches=sorted(external[key]),questions=questions)
        out.append((rank,t))
    return [t for _,t in sorted(out,key=lambda item:(-item[1]["nombre"],-item[0],item[1]["titre"],item[1]["id"]))]
