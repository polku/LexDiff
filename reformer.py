"""Simulations atomiques de refonte : chaque variante part du même instantané LEGI."""
from collections import Counter
from dataclasses import replace
from datetime import date
import hashlib

from catalogue import registry as names_for
from corpus import typed
from linter import DEFAULT_NAMES, audit


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def simulate_package(header, rows, model, at):
    """Simule des réécritures et abrogations, sans changer les sources."""
    if at > date.fromisoformat(header["snapshot"]):
        raise ValueError("Instantané trop ancien pour la date de simulation.")
    if model["code"] != header["code"]:
        raise ValueError("Le dossier vise un autre code.")
    base = typed(rows)
    selected = {a.id: a for a in base if a.active_at(at)}
    active_numbers = Counter(a.num for a in selected.values())
    names = {**DEFAULT_NAMES, **names_for([header])}

    def scan(articles):
        return audit(articles, at, header["code"], "", names, ())[1]

    def ref_key(r):
        return r.source, r.ref, r.status, r.targets, r.detail

    def compact(ref):
        return {"article": ref.article, "source": ref.source, "renvoi": ref.ref,
                "statut": ref.status, "cibles": ref.targets}

    original = scan(base)
    before_refs = Counter(map(ref_key, original))
    before_samples = {ref_key(r): r for r in original}
    result = []
    variant_ids = set()
    for variant in model["variantes"]:
        ident = variant["id"]
        if not ident or ident in variant_ids:
            raise ValueError("Identifiant de variante manquant ou répété.")
        variant_ids.add(ident)
        changes = {}
        editions = []
        touches = variant["editions"]
        if not 2 <= len(touches) <= 40 or not variant["verifications"]:
            raise ValueError("Prévoir 2 à 40 articles et des points à vérifier.")
        for edit in touches:
            a = selected.get(edit["id"])
            if (a is None or a.id in changes or active_numbers[a.num] != 1
                    or fingerprint(a.text) != edit["sha256"]
                    or edit["numero"] != a.num):
                raise ValueError(f"Version source non applicable, ambiguë ou modifiée : {edit['id']}")
            op = edit["operation"]
            new = edit.get("texte")
            if op == "réécrire" and isinstance(new, str) and new.strip() and new != a.text:
                changes[a.id] = replace(a, text=new)
            elif op == "abroger" and new is None:
                # Clore cette version dans le scénario, sans modifier son texte source.
                changes[a.id] = replace(a, end=at, state="ABROGE")
            else:
                raise ValueError(f"Édition invalide pour {a.num}")
            editions.append({"numero": a.num, "url": a.url, "operation": op,
                             "avant": a.text, "apres": new})
        revised = scan([changes.get(a.id, a) for a in base])
        after_refs = Counter(map(ref_key, revised))
        after_samples = {ref_key(r): r for r in revised}
        added, removed = after_refs - before_refs, before_refs - after_refs
        touched_urls = {e["url"] for e in editions}
        entries = {}
        for ref in original:
            if ref.status == "résolu" and ref.source not in touched_urls:
                for dest in touched_urls.intersection(ref.targets):
                    entries.setdefault((ref.source, dest), compact(ref) | {"cibles": [dest]})
        alerts = [compact(after_samples[key]) | {"occurrences": added[key]}
                  for key in sorted(added) if after_samples[key].status != "résolu"]
        result.append({k: v for k, v in variant.items() if k != "editions"} | {
            "editions": editions,
            "bilan": {
                "retirees": removed.total(),
                "ajoutees": added.total(),
                "alertes": alerts,
                "entrants": sorted(entries.values(), key=lambda x: (x["article"], x["renvoi"])),
            }})
    return {"titre": model["titre"], "date": str(at), "variantes": result}
