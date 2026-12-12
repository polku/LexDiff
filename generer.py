"""Détecte et simule des factorisations de clauses standardisées sur un corpus entier."""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import re

from corpus import typed
from reformer import fingerprint, simulate_package

# Vocabulaire volontairement étroit : ne pas généraliser à partir d'une simple similitude.
# Une seule phrase, disposant explicitement d'une amende pour les manquements à SON article.
PENALTY = re.compile(
    r"(?P<head>Le fait(?:, pour (?:tout|le) conducteur,)? de contrevenir aux dispositions)"
    r" du présent article (?P<tail>est puni de l['’]amende prévue pour les contraventions "
    r"de la (?:première|deuxième|troisième|quatrième|cinquième) classe\.)"
)
NUMBER = re.compile(r"(?P<level>[LRD])(?P<number>\d+(?:-\d+)+)")


def citation(a):
    m = NUMBER.fullmatch(a.num)
    return f"{m['level']}. {m['number']}"


def list_fr(xs):
    return ", ".join(xs[:-1]) + " et " + xs[-1] if len(xs) > 1 else xs[0]


def propose(header, rows, at, *, limit=12):
    active = [a for a in typed(rows) if a.active_at(at)]
    counts = Counter(a.num for a in active)
    indexed = {r["id"]: r for r in rows}
    groups = defaultdict(list)
    restricted = 0
    for a in active:
        m = NUMBER.fullmatch(a.num)
        row = indexed[a.id]
        path = row["section"]
        if not m or not path or counts[a.num] != 1 or len(row["fragments"]) != 1:
            continue
        # Compare uniquement le même niveau normatif, la même section et le même chapitre
        # numérique. Une proximité de mots n'autorise jamais à fusionner deux périmètres.
        paragraphs = a.text.splitlines()
        hits = [(i, s, PENALTY.fullmatch(s)) for i, s in enumerate(paragraphs)]
        hits = [(i, s, match) for i, s, match in hits if match]
        if len(hits) != 1 or len([p for p in paragraphs if p.strip()]) < 2:
            continue
        i, s, match = hits[0]
        # Une suite peut renvoyer à « cette infraction », instituer une majoration
        # ou définir une peine complémentaire. Ne pas déplacer son antécédent.
        if (any(p.strip() for p in paragraphs[i+1:])
                or any(re.search(r"\b(?:dernier\s+alinéa|alinéa\s+suivant)\b", p, re.I)
                       for p in paragraphs[:i])):
            restricted += 1
            continue
        groups[path, m["level"], m["number"].split("-")[0], s].append((a, i, match))
    ranked = sorted((g for g in groups.values() if 2 <= len(g) <= 16),
                    key=lambda g: (-(len(g)-1)*len(g[0][2][0]), tuple(sorted(a.num for a, _, _ in g))))
    results = []
    for group in ranked[:limit]:
        group = sorted(group, key=lambda x: tuple(int(n) for n in NUMBER.fullmatch(x[0].num)["number"].split("-")))
        labels = [citation(a) for a, _, _ in group]
        anchor = labels[0]
        # Employer « ou » : la règle reste applicable à la violation de CHAQUE article,
        # et non au seul cas où plusieurs articles sont enfreints simultanément.
        listed = ", ".join(labels[:-1]) + " ou " + labels[-1]
        edits = []
        removed = 0
        for j, (a, i, match) in enumerate(group):
            lines = a.text.splitlines(keepends=True)
            out = match["head"] + " de l’un des articles " + listed + " " + match["tail"] if j == 0 else None
            if out is None:
                del lines[i]
            else:
                lines[i] = out + ("\n" if lines[i].endswith("\n") else "")
            new = "".join(lines).strip()
            removed += len(a.text.split()) - len(new.split())
            edits.append(dict(id=a.id, numero=a.num, sha256=fingerprint(a.text),
                              operation="réécrire", texte=new))
        if removed <= 0:
            continue
        case_id = hashlib.sha256("|".join(e["id"] for e in edits).encode()).hexdigest()[:14]
        results.append(dict(id="auto-"+case_id, type="Regrouper une règle répétée",
             titre=f"Écrire une seule fois l’amende commune à {len(labels)} articles",
             idee=f"LexDiff a trouvé le même alinéa d’amende dans {list_fr(labels)}.",
             preuve=group[0][2][0], section=indexed[group[0][0].id]["section"],
             change=f"Définir l’amende dans {anchor} en nommant chaque article concerné, et retirer les copies. Le projet retire {removed} mots nets.",
             garde="Le projet maintient la classe de l’amende et laisse les obligations en place. Il ne fusionne ni n’abroge les articles concernés.",
             editions=edits, cas=[], sources=[], mots_retires=removed,
             verifications=["Valider la portée des infractions et des peines complémentaires, la lisibilité de l’article qui accueille la clause commune et les renvois éventuels à un alinéa précis.",
                            "Vérifier si d’autres codes, des textes d’application ou des instructions de contrôle s’appuient sur les anciens alinéas."]))
    return {"code": header["code"], "titre":"Propositions générées sur le code entier",
            "variantes": results, "articles_parcourus":len(active),
            "groupes_detectes":len(ranked), "clauses_ecartees": restricted}


def run(header, rows, *, limit=12):
    at = date.fromisoformat(header["snapshot"])
    model = propose(header, rows, at, limit=limit)
    simulated = simulate_package(header, rows, model, at)
    # Ne pas publier un projet que notre propre contrôle ne sait pas résoudre.
    rejected = sum(bool(v["bilan"]["alertes"]) for v in simulated["variantes"])
    simulated["variantes"] = [v for v in simulated["variantes"] if not v["bilan"]["alertes"]]
    return simulated | {k:model[k] for k in ("articles_parcourus","groupes_detectes","clauses_ecartees")} | {"rejetes": rejected}


def main():
    import argparse
    import json
    from pathlib import Path
    from corpus import read

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("--max-projets", type=int, default=12)
    p.add_argument("-o", type=Path)
    a = p.parse_args()
    if not 1 <= a.max_projets <= 40:
        p.error("--max-projets doit être compris entre 1 et 40")
    if a.o and a.o.resolve() == a.corpus.resolve():
        p.error("Le rapport ne peut pas écraser le corpus.")
    text = json.dumps(run(*read(a.corpus), limit=a.max_projets), ensure_ascii=False, indent=2)
    if a.o:
        a.o.write_text(text+"\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
