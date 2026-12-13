"""Détecte des régimes à partir de renvois explicites, puis simule deux options."""
from collections import Counter, defaultdict
from datetime import date
import re

from catalogue import registry as names_for
from corpus import typed
from linter import DEFAULT_NAMES, GROUP, MEMBER, audit, normalize
from reformer import fingerprint, simulate_package

STRICT_NUM = re.compile(r"([LRD])(\d+(?:-\d+)+)")
DEF = re.compile(r"^\s*(?:pour l['’]application|au sens|on entend par)|^\s*«", re.I)
EXCLUSION = re.compile(r"^\s*ne (?:s['’]appliqu(?:e|ent) pas|sont pas applicables?)\b", re.I)
DISPOSITIONS = re.compile(r"\b(?:les dispositions|l['’]interdiction) (?:[\w °'-]+ )?(?:de l['’]|des )$", re.I)
DEROGATION = re.compile(r"(?:^|[.:;]\s*[-–]?\s*)par dérogation\s+(?:aux?\s+(?:\w+[°]?\s+){0,7}(?:de l['’]|des\s+)?|à l['’])$", re.I)
SANCTION = re.compile(r"\b(?:est puni[e]?|sont puni[e]?s|encourt|contravention\s+donne lieu)\b", re.I)
FINE = re.compile(r"\b(?:est|sont) puni[e]?s?\b.*\b(?:amende|peine)\b", re.I)
PUNISHMENT = re.compile(r"\b(?:contrevenir (?:aux dispositions|à l['’]interdiction) (?:de l['’]|des )|(?:les |l['’])infractions? (?:aux dispositions )?(?:de l['’]|des )|(?:en violation de l['’]une )?des prescriptions de l['’])$", re.I)
# Skip reproduced articles embedded in territorial or transitional tables.
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")
ROMAN_HEAD = re.compile(r"^\s*([IVX]+)\s*\.\s*[-–]")
WHOLE_EXCEPTION = re.compile(r"^(Les dispositions) de l['’](article [^,;:]+?) (ne (?:s['’]appliquent pas|sont pas applicables)\b.*)$", re.I)
QUOTED = re.compile(r"^\s*(?:[«\"]|(?:art\.?|article)\s+[LRD]\.\s*\d)", re.I)


def cites(numbers):
    labels = [STRICT_NUM.sub(r"\1. \2", n) for n in numbers]
    return (("l’article " + labels[0]) if len(labels) == 1
            else ("les articles " + ", ".join(labels[:-1]) + " et " + labels[-1]))


def classified(para, m):
    before, after = para[:m.start()], para[m.end():]
    if QUOTED.search(para) or re.search(r"\sà\s", m["refs"]):
        return None  # Les bornes d’une plage ne prouvent pas que chaque numéro est visé.
    if DEROGATION.search(before) or (DISPOSITIONS.search(before) and EXCLUSION.search(after)):
        return "Exception"
    if PUNISHMENT.search(before) and FINE.search(after):
        return "Sanction"
    return None


def number_refs(g):
    prefix = ""
    for m in MEMBER.finditer(g["refs"]):
        prefix = m["p"] or prefix
        yield normalize(prefix + m["n"])


def analyze(header, rows, *, limit=12, simulate_deletion=True):
    at = date.fromisoformat(header["snapshot"])
    whole = typed(rows)
    names = {**DEFAULT_NAMES, **names_for([header])}
    active, findings = audit(whole, at, header["code"], "", names, ())
    freq = Counter(a.num for a in active)
    by_url = {a.url: a for a in active}
    by_id = {r["id"]: r for r in rows}
    pairs, outgoing, incoming = defaultdict(list), defaultdict(list), defaultdict(set)
    for f in findings:
        pairs[f.source, f.ref].append(f)
        outgoing[f.source].append(f)
        if f.status == "résolu":
            incoming[f.targets[0]].add(f.source)

    def edge(origin, target, role, para):
        return {"source": origin.num, "url": origin.url, "cible": target.num, "role": role, "preuve": para}

    relations = defaultdict(dict)
    embedded = {}
    for a in active:
        if freq[a.num] != 1 or not STRICT_NUM.fullmatch(a.num):
            continue
        for line in a.text.splitlines():
            p = " ".join(line.split())
            if not p or QUOTED.search(p):
                continue
            if (a.url not in embedded and FINE.search(p)
                    and re.search(r"présent article|(?:cette|la présente) infraction|^le fait,? ", p, re.I)):
                embedded[a.url] = edge(a, a, "Sanction dans l’article", p)
            for g in GROUP.finditer(p):
                role = classified(p, g)
                if not role:
                    continue
                for num in number_refs(g):
                    f = pairs[a.url, num]
                    # If the source uses this same number both locally and elsewhere, abstain.
                    if not f or any(x.status != "résolu" for x in f) or len({x.targets for x in f}) != 1:
                        continue
                    target = by_url.get(f[0].targets[0])
                    if target and target != a and freq[target.num] == 1 and STRICT_NUM.fullmatch(target.num):
                        relations[target.url].setdefault((a.url, role), edge(a, target, role, p))

    candidates = []
    for key, group in relations.items():
        anchor = by_url[key]
        first = next((p for p in anchor.text.splitlines() if p.strip()), "")
        if DEF.search(first) or not re.search(r"\b(?:doit|doivent|est|sont|ne peut|ne peuvent|interdit|obligatoire|tenu)\b", first, re.I):
            continue
        # Examining an article that merely defines a term as a free-standing duty is misleading.
        if not group or len(group) > 10:
            continue
        parts = list(group.values())
        if key in embedded:
            parts.append(embedded[key])
        exist = {p["role"] for p in parts}
        score = 5 * ("Exception" in exist) + 5 * bool(exist.intersection({"Sanction", "Sanction dans l’article"}))
        candidates.append((score, len(parts), anchor, group, parts))

    def eligibility(a, p):
        source = by_url[p["url"]]
        text = source.text.strip()
        lines = [x for x in text.splitlines() if x.strip()]
        sole_target = outgoing[source.url] and all(x.status=="résolu" and x.targets == (a.url,) and
                                                   "Plage" not in x.detail for x in outgoing[source.url])
        if (source.num[0] != a.num[0] or not sole_target or
                incoming[source.url] - {source.url} or not lines):
            return None
        first = " ".join(lines[0].split())
        if p["preuve"] != first or QUOTED.search(first):
            return None
        tail = GROUP.sub("référence", first)
        if re.search(r"\.(?=\s+\S)|;|\b(?:également|en outre|sans préjudice|ainsi que)\b", tail, re.I):
            return None
        if p["role"] == "Exception":
            # Un article composé exclusivement d'une exclusion + éventuellement sa liste.
            # Refuser une autorisation, un arrêté ou une phrase indépendante additionnelle.
            ex = WHOLE_EXCEPTION.fullmatch(first)
            if not ex or re.search(r"\bprésent article\b", text, re.I):
                return None
            if len(lines) > 1:
                if not first.endswith(":") or not all(
                        re.match(rf"^\s*{i}°\s+\S", p) and
                        not re.search(r"\.(?=\s+\S)|\b(?:est|sont) puni", p, re.I)
                        for i,p in enumerate(lines[1:], 1)):
                    return None
            elif not first.endswith("."):
                return None
            return source, "Les dispositions du présent article " + ex[3] + (
                "\n"+"\n".join(lines[1:]) if len(lines) > 1 else "")
        if p["role"] == "Sanction" and len(lines) == 1 and first.endswith("."):
            return source, None
        return None

    def edition(a, new):
        return dict(id=a.id, sha256=fingerprint(a.text), numero=a.num,
                    operation="abroger" if new is None else "réécrire", texte=new)

    prepared = []
    for score, count, a, group, parts in candidates:
        eligible = [e for p in group.values() if (e := eligibility(a, p)) is not None]
        roman = [m[1] for l in a.text.splitlines() if (m := ROMAN_HEAD.match(l))]
        move = [(source, text) for source,text in eligible if text]
        if len(move) != 1 or (roman and (tuple(roman) != ROMAN[:len(roman)] or len(roman)==len(ROMAN))):
            move = []
        prepared.append((bool(move),score,count,a,group,parts,eligible,move,roman))
    prepared.sort(key=lambda t: (-t[0], -t[1], -t[2], t[3].num))
    variants, blocks = [], []

    for _, _, _, a, group, parts, eligible, move, roman in prepared[:limit]:
        enabled = [p for p in parts if p["url"] != a.url]
        moved_urls = {x.url for x, _ in move}
        exceptions = sorted({p["source"] for p in enabled if p["role"] == "Exception" and p["url"] not in moved_urls})
        sanctions = sorted({p["source"] for p in enabled if p["role"] == "Sanction"})
        links = []
        if move:
            links.append((ROMAN[len(roman)]+".-" if roman else "")+move[0][1])
        if exceptions:
            links.append("Pour les autres exceptions à l’application du présent article, voir " + cites(exceptions) + "." if move else
                         "Pour les exceptions à l’application du présent article, voir " + cites(exceptions) + ".")
        if sanctions:
            links.append("Pour les dispositions sanctionnant les manquements au présent article, voir " + cites(sanctions) + ".")
        if not links:
            continue
        selected = sorted({source for source, _ in eligible}, key=lambda x:x.num)
        points = ["Vérifier les autres textes qui citent ces dispositions, les renvois implicites, les plages non développées et l’effet sur le champ d’application."]
        variants.append({"id":"clarifier-"+a.id,
            "strategie":"Intégrer les exceptions dans l’article de départ" if move else "Rendre les renvois visibles depuis l’article de départ",
            "editions":[edition(a, a.text.rstrip()+"\n\n"+"\n".join(links)), *(edition(s, None) for s, _ in move)],
            "verifications":points})
        if simulate_deletion:
            variants.append({"id":"supprimer-"+a.id,
                "strategie":"Simuler la disparition de l’article de départ et des dispositions qui ne visent que lui",
                "editions":[edition(a, None), *(edition(s, None) for s in selected)],
                "verifications":points})
        blocks.append(dict(article=a.num, url=a.url, identifiant=a.id, section=by_id[a.id]["section"],
                           liens=sorted(parts,key=lambda p:(p["role"],p["source"])), coordination=len(incoming[a.url]-{a.url}),
                           dispositions_dediees=[x.num for x in selected]))
    data = simulate_package(header, rows, {"code":header["code"],"titre":"Règles liées","variantes":variants}, at, allow_single=True)
    by_variant = {v["id"]: v for v in data["variantes"]}
    for b in blocks:
        b["clarification"] = by_variant["clarifier-"+b["identifiant"]]
        if simulate_deletion:
            b["suppression"] = by_variant["supprimer-"+b["identifiant"]]
    return {"date":str(at),"articles_parcourus":len(active),"total":len(candidates),"blocs":blocks,
            "signaux":[{"article": a.num, "liens": parts} for _,_,a,_,parts in candidates]}
