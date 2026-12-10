"""Prioriser des pistes de revue : répétitions, écarts chiffrés et périmètres."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from itertools import combinations
import json
from pathlib import Path
import re

from analyse_code import jaccard, semantic, tokens
from corpus import read, typed
from linter import fold

UNITS = (
    (r"%|pour cent", "%"), (r"€|euros?", "€"), (r"heures?", "heures"), (r"jours?", "jours"),
    (r"mois", "mois"), (r"ans?|années?", "ans"), (r"(?-i:kWh)", "kWh"), (r"(?-i:MWh)", "MWh"),
    (r"(?-i:GWh)", "GWh"), (r"(?-i:kW)", "kW"), (r"(?-i:MW)", "MW"), (r"(?-i:GW)", "GW"),
)
QUANTITY = re.compile(
    r"(?<![\w.,+−-])(?P<n>(?:[0-9]{1,3}(?: [0-9]{3})+|[0-9]+)(?:[.,][0-9]+)?)\s*"
    r"(?P<u>" + "|".join(f"(?:{pattern})" for pattern, _ in UNITS) + r")(?!\w)", re.I)
SCOPE = {
    "exception ou réserve": re.compile(r"\b(?:sauf|par derogation|sous reserve|nonobstant|a l.exception de)\b"),
    "indice territorial ou institutionnel": re.compile(r"\b(?:territoire|communes?|departements?|collectivites?|corse|outre.mer|metropole|territorial)\b"),
    "condition ou limitation": re.compile(r"\b(?:uniquement|seulement|lorsque|a condition que|ne s.applique pas|dans la limite)\b"),
    "période ou transition": re.compile(r"\b(?:a compter du|jusqu.au|a titre transitoire|entre en vigueur|avant le)\b"),
}
CATEGORIES = ("écart chiffré à comparer", "répétition textuelle", "périmètre à comparer", "proximité à relire")
PRIORITIES = ("haute", "moyenne", "basse")
GROUP_LIMIT = 40
SEMANTIC_LIMIT = 300
MIN_TEXT = 60


def clean(text):
    return " ".join(text.split())


def skeleton(text):
    """Aligner des quantités par contexte ET unité, sans identifier des règles."""
    key, matches = [], []
    start = 0
    for m in QUANTITY.finditer(text):
        # Un intervalle « 10 à 20 jours » ou une liste de valeurs sans unité
        # répétée n’est jamais interprété comme un seul nombre comparable.
        prefix = text[max(0, m.start() - 40):m.start()]
        if (re.search(r"\d\s*(?:[àa]|et|ou|[-–—])\s*$", prefix, re.I)
                or re.search(r"\.[0-9]{3}$", m["n"])):
            return (), []
        unit = next(label for pattern, label in UNITS if re.fullmatch(pattern, m["u"], re.I))
        value = Decimal(m["n"].replace(" ", "").replace(",", "."))
        key.append((text[start:m.start()], unit))
        matches.append((value, m.group(), m.start(), m.end()))
        start = m.end()
    key.append((text[start:], ""))
    return tuple(key), matches



def unmatched_amounts(left, right):
    """Signaux faibles d’un modèle : même unité, sans aligner les passages."""
    def grouped(entry):
        key, matches = entry
        result = defaultdict(dict)
        for (_, unit), (value, label, *_rest) in zip(key, matches):
            result[unit].setdefault(value, label)
        return result

    a, b = grouped(left), grouped(right)
    return [{"unite": unit, "a": [a[unit][n] for n in sorted(a[unit].keys() - b[unit].keys())],
             "b": [b[unit][n] for n in sorted(b[unit].keys() - a[unit].keys())]}
            for unit in sorted(a.keys() & b.keys()) if a[unit].keys() != b[unit].keys()]

def contexts(article, row, at):
    native = bool(row.get("sections_cids"))
    if native:
        return tuple(sorted({sid for sid, begin, end in article.sections
                             if (begin is None or begin <= at) and (end is None or at < end)}))
    return (row["section"],) if row["section"] else ()


def evidence(article, row, excerpt, sections):
    return dict(id=article.id, numero=row["numero"], url=article.url, section=list(sections),
                debut=str(article.start), fin=str(article.end) if article.end else None, extrait=excerpt)


def rank(header, rows, at, *, top=30, cache=None, vectors=None, categories=()):
    if not 1 <= top <= 300:
        raise ValueError("--top doit être compris entre 1 et 300.")
    if at > date.fromisoformat(header["snapshot"]):
        raise ValueError("Date postérieure à la couverture du corpus.")
    if cache is not None and vectors is not None:
        raise ValueError("Choisir un cache ou des vecteurs, pas les deux.")
    if any(c not in CATEGORIES for c in categories):
        raise ValueError("Catégorie de revue inconnue.")
    active = {a.id: a for a in typed(rows) if a.active_at(at)}
    if not active:
        raise ValueError("Aucun article applicable dans ce corpus à la date choisie.")
    by_id = {r["id"]: r for r in rows if r["id"] in active}
    # Les fragments des exports transformés peuvent être chevauchants : ne pas
    # les recoller pour donner un faux signal d’égalité intégrale.
    texts = {i: clean(r["fragments"][0]) for i, r in by_id.items() if len(r["fragments"]) == 1}
    full = {i: s for i, s in texts.items() if len(s) >= MIN_TEXT}
    chapters = {i: contexts(a, by_id[i], at) for i, a in active.items()}
    text_groups, masked_groups = defaultdict(list), defaultdict(list)
    quantities = {}
    for i, text in sorted(full.items()):
        text_groups[text].append(i)
        key, matches = skeleton(text)
        if matches:
            masked_groups[key].append(i)
            quantities[i] = (key, matches)
    candidates = defaultdict(dict)
    skipped = {"texte": 0, "quantités": 0}
    for groups, label in ((text_groups, "texte"), (masked_groups, "quantités")):
        for ids in groups.values():
            if len(ids) > GROUP_LIMIT:
                if label == "texte" or len({tuple(m[0] for m in quantities[i][1]) for i in ids}) > 1:
                    skipped[label] += 1
                continue
            for a, b in combinations(ids, 2):
                if label == "quantités":
                    left, right = quantities[a][1], quantities[b][1]
                    if all(x[0] == y[0] for x, y in zip(left, right)):
                        continue
                candidates[a, b][label] = True
    # Une clause commune peut conserver une formulation proche dans deux
    # articles plus longs ; on ne confond jamais ce signal avec un alignement intégral.
    clause_groups = defaultdict(list)
    for i, text in sorted(full.items()):
        offset = 0
        local = defaultdict(list)
        for clause in re.split(r"(?<=[.!?;]) (?=[A-ZÀ-ÖØ-Þ])", text):
            if 65 <= len(clause) <= 900:
                k, positions = skeleton(clause)
                if positions:
                    local[k].append([(m[0], m[1], m[2] + offset, m[3] + offset) for m in positions])
            offset += len(clause) + 1
        for k, alternatives in local.items():
            if len(alternatives) == 1:
                clause_groups[k].append((i, alternatives[0]))
    skipped["clauses"] = 0
    for k, group in clause_groups.items():
        if len({tuple(m[0] for m in positions) for _, positions in group}) < 2:
            continue
        if len(group) > GROUP_LIMIT:
            skipped["clauses"] += 1
            continue
        for (a, left), (b, right) in combinations(group, 2):
            if all(x[0] == y[0] for x, y in zip(left, right)):
                continue
            signals = candidates[a, b]
            if "quantités" not in signals:
                signals.setdefault("clauses", []).append((k, left, right))

    proposals = []
    if cache is not None:
        if cache["date"] != str(at) or cache["sha256"] != header["sha256"]:
            raise ValueError("Cache sémantique d’un corpus ou d’une date différente.")
        proposals = cache["candidats"][:SEMANTIC_LIMIT]
    elif vectors is not None:
        proposals, _ = semantic(active, by_id, vectors, SEMANTIC_LIMIT, header["sha256"], at)
    for proposal in proposals:
        a, b = sorted((proposal["a"], proposal["b"]))
        if a != b and a in active and b in active:
            candidates[a, b].setdefault("sémantique", {
                "score": proposal["score"], "methode": proposal["methode"]})

    scope_text = {i: fold(clean(" ".join(r["fragments"])))
                  for i, r in by_id.items() if any(r["fragments"])}
    clause_ids = {i for pair, signals in candidates.items() if "clauses" in signals for i in pair}
    tokenized = {i: tokens(texts[i]) for i in clause_ids}
    picked = []
    for (a, b), signals in candidates.items():
        labels = []
        if not by_id[a]["fragments"] or not by_id[b]["fragments"]:
            continue
        if not chapters[a] or not chapters[b]:
            labels.append("section non établie pour au moins une version")
        elif chapters[a] != chapters[b]:
            labels.append("sections différentes dans le corpus")
        scope_cues = []
        different_markers = False
        for pattern_label, pattern in SCOPE.items():
            present = [side for i, side in ((a, "A"), (b, "B")) if pattern.search(scope_text.get(i, ""))]
            different_markers |= len(present) == 1
            if present:
                scope_cues.append(f"{pattern_label} ({' et '.join(present)})")
        labels.extend(scope_cues)
        have_scope_cues = different_markers or (chapters[a] and chapters[b] and chapters[a] != chapters[b])
        reasons = []
        partial_scope = "clauses" in signals and (
            chapters[a] != chapters[b] or not chapters[a]
            or jaccard(tokenized[a], tokenized[b]) < .65)
        if partial_scope:
            labels.append("contexte global ou section à rapprocher avant de comparer les valeurs")
        if "quantités" in signals:
            reasons.append("Même formulation après masquage des valeurs alignées ; unités identiques.")
        if "clauses" in signals:
            reasons.append("Clause commune après masquage des valeurs ; le reste du texte n’est pas identique.")
        if "texte" in signals:
            reasons.append("Fragments uniques identiques après normalisation des espaces.")
        if "sémantique" in signals:
            reasons.append("Proximité fournie par le modèle ; score non assimilable à une preuve.")
        unaligned = []
        if "sémantique" in signals and "quantités" not in signals and "clauses" not in signals:
            unaligned = unmatched_amounts(quantities.get(a, ((), [])), quantities.get(b, ((), [])))
            if unaligned:
                reasons.append("Valeurs distinctes dans une unité commune, sans passage aligné.")
        if have_scope_cues or partial_scope or unaligned:
            category, priority = "périmètre à comparer", "basse"
        elif "quantités" in signals:
            category, priority = "écart chiffré à comparer", "moyenne" if labels else "haute"
        elif "clauses" in signals:
            category, priority = "écart chiffré à comparer", "moyenne"
        elif "texte" in signals:
            category, priority = "répétition textuelle", "moyenne" if labels else "haute"
        else:
            category, priority = "proximité à relire", "basse"
        differ = []
        offsets = {}
        matches = signals.get("clauses", [])
        if "quantités" in signals:
            key, left = quantities[a]
            _, right = quantities[b]
            matches = [(key, left, right)]
        for key, left, right in matches:
            for k, (x, y) in enumerate(zip(left, right)):
                if x[0] != y[0]:
                    d = dict(a=x[1], b=y[1], unite=key[k][1])
                    if d not in differ:
                        differ.append(d)
                    offsets.setdefault(a, x[2])
                    offsets.setdefault(b, y[2])
        for ident, side in ((a, "a"), (b, "b")):
            interest = {match for group in unaligned for match in group[side]}
            if interest:
                offsets.setdefault(ident, next(m[2] for m in quantities[ident][1] if m[1] in interest))

        def excerpt(i):
            txt = texts.get(i) or clean(by_id[i]["fragments"][0])
            start = max(0, offsets.get(i, 0) - 85)
            return ("…" if start else "") + txt[start:start+225] + ("…" if len(txt) > start+225 else "")

        picked.append(dict(categorie=category, priorite=priority, motifs=reasons, alertes_perimetre=labels,
                           a=evidence(active[a], by_id[a], excerpt(a), chapters[a]),
                           b=evidence(active[b], by_id[b], excerpt(b), chapters[b]), ecarts=differ,
                           valeurs_non_alignees=unaligned, similarite=signals.get("sémantique"), egalite_textuelle="texte" in signals))
    picked.sort(key=lambda i: (PRIORITIES.index(i["priorite"]), CATEGORIES.index(i["categorie"]),
                               not i["ecarts"], not i["egalite_textuelle"], not i["valeurs_non_alignees"], i["a"]["numero"],
                               i["b"]["numero"], i["a"]["id"], i["b"]["id"]))
    selected = [i for i in picked if i["categorie"] in categories] if categories else picked
    return dict(provenance=header, date=str(at), actifs=len(active), total=len(picked),
                synthese=dict(Counter(i["categorie"] for i in picked)),
                filtres=sorted(set(categories)), total_filtre=len(selected),
                groupes_plafonnes=skipped, pistes=selected[:top])


def report(result):
    h = result["provenance"]
    out = [f"# Pistes de revue · {h['titre']}", "",
           f"**{result['date']}** · {result['actifs']} articles applicables · "
           f"{len(result['pistes'])} pistes affichées sur {result['total']}", "",
           "Ce tri indique quoi lire d’abord. Il ne déclare ni contradiction, ni redondance juridique. "
           "Même deux formulations identiques peuvent s’appliquer à des situations différentes.", ""]
    if result["filtres"]:
        out += [f"Filtre : {', '.join(result['filtres'])} ({result['total_filtre']} pistes).", ""]
    out += [f"- {label} : {count}" for label, count in sorted(result["synthese"].items())]
    for label, count in result["groupes_plafonnes"].items():
        if count:
            out.append(f"- Groupes {label} non développés (plus de {GROUP_LIMIT} articles) : {count}.")
    if not result["pistes"]:
        out += ["", "Aucune piste selon les contrôles activés."]
    for i in result["pistes"]:
        out += ["", f"## {i['a']['numero']} / {i['b']['numero']} : {i['categorie']}", "",
                f"Priorité **{i['priorite']}**. " + " ".join(i["motifs"])]
        if i["alertes_perimetre"]:
            out += ["", "À vérifier : " + " ; ".join(i["alertes_perimetre"]) + "."]
        if i["ecarts"]:
            out += ["", "Valeurs alignées : " + " ; ".join(f"{e['a']} / {e['b']}" for e in i["ecarts"]) + "."]
        for amounts in i["valeurs_non_alignees"]:
            a = ", ".join(amounts["a"]) or "aucune valeur propre"
            b = ", ".join(amounts["b"]) or "aucune valeur propre"
            out += ["", f"Valeurs non alignées ({amounts['unite']}) : A {a} ; B {b}."]
        for side in ("a", "b"):
            src = i[side]
            out += ["", f"- [{src['numero']} · {src['id']}]({src['url']}) : « {src['extrait']} »"]
            if src["section"]:
                out.append("  - Section : " + " / ".join(map(clean, src["section"])))
    return "\n".join(out) + "\n"


def configure(parser):
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--categorie", action="append", choices=CATEGORIES, default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cache", type=Path, help="candidats sémantiques d’un corpus et d’une date donnés")
    mode.add_argument("--vectors", type=Path, help="vecteurs d’embeddings (optionnel)")
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--rapport", type=Path, required=True)


def run(args):
    targets = [args.json.resolve(), args.rapport.resolve()]
    inputs = {p.resolve() for p in (args.corpus, args.cache, args.vectors) if p}
    if len(set(targets)) != 2 or inputs.intersection(targets):
        raise ValueError("Choisir des fichiers de sortie distincts des entrées et entre eux.")
    h, rows = read(args.corpus)
    at = args.date or date.fromisoformat(h["snapshot"])
    cache = json.loads(args.cache.read_text(encoding="utf-8")) if args.cache else None
    r = rank(h, rows, at, top=args.top, cache=cache, vectors=args.vectors, categories=args.categorie)
    args.json.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.rapport.write_text(report(r), encoding="utf-8")
    return 0
