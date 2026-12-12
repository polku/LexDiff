"""Attacher des lectures sourcées à des passages exacts, pas à l’article entier."""
from collections import Counter
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from corpus import read, typed

ROLES = {"objectif", "mise en œuvre", "rapport", "obligation"}
FIELDS = {"code", "version", "passage", "ancre", "role", "lecture", "sources"}


def clean(text):
    return " ".join(text.split())


def load(path):
    notes = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(notes, list):
        raise ValueError("Annotations : liste attendue.")
    seen = set()
    for note in notes:
        if not isinstance(note, dict) or set(note) != FIELDS:
            raise ValueError("Annotations : champs inconnus ou incomplets.")
        if not all(isinstance(note[k], str) and note[k].strip() for k in FIELDS - {"sources"}):
            raise ValueError("Annotations : champs textuels non vides attendus.")
        if not re.fullmatch(r"LEGITEXT\d{12}", note["code"]) or not re.fullmatch(r"LEGIARTI\d{12}", note["version"]):
            raise ValueError("Annotations : indiquer le code et la version exacts.")
        if note["role"] not in ROLES or len(clean(note["ancre"])) < 20:
            raise ValueError("Annotations : rôle inconnu ou extrait trop court (20 caractères).")
        sources = note["sources"]
        if not isinstance(sources, list) or not sources or not all(isinstance(x, str) for x in sources):
            raise ValueError("Annotations : lien de preuve indispensable.")
        for link in sources:
            u = urlsplit(link)
            if (u.scheme != "https" or not u.hostname or u.username is not None
                or re.search(r"""[\s()<>"'\\\[\]]""", link)):
                raise ValueError("Annotations : lien HTTPS invalide.")
        key = note["code"], note["version"], clean(note["passage"])
        if key in seen:
            raise ValueError("Annotations : libellé de passage répété sur la même version.")
        seen.add(key)
    return notes


def match(corpora, notes, at):
    index, provenance = {}, {}
    for header, rows in corpora:
        code = header["code"]
        if code in provenance:
            raise ValueError("Fournir au plus un corpus par code.")
        if at > date.fromisoformat(header["snapshot"]):
            raise ValueError("Date postérieure à la couverture d’un corpus.")
        provenance[code] = header
        index[code] = {article.id: (article, row) for article, row in zip(typed(rows), rows)}
    out = []
    for note in notes:
        code, ident = note["code"], note["version"]
        evidence = {"code": code, "version": ident, "passage": clean(note["passage"]),
                    "url": f"https://www.legifrance.gouv.fr/codes/article_lc/{ident}"}
        row = index.get(code, {}).get(ident)
        if code not in index:
            why = "code non chargé"
        elif not row:
            why = "version absente de ce corpus"
        elif not row[0].active_at(at):
            why = "version non applicable à cette date dans le corpus"
        else:
            article, raw = row
            anchor = clean(note["ancre"])
            # Recherche littérale, sans recoller les fragments qui peuvent se chevaucher.
            hits = [(i, m.start()) for i, t in enumerate(raw["fragments"])
                    for m in re.finditer(r"(?=" + re.escape(anchor) + ")", clean(t))]
            if len(hits) == 1:
                i, start = hits[0]
                out.append(evidence | {"etat": "rattachée", "numero": article.num, "role": note["role"],
                                       "lecture": clean(note["lecture"]), "sources": note["sources"],
                                       "ancre": anchor, "fragment": i,
                                       "position_normalisee": [start, start + len(anchor)]})
                continue
            why = "ancre ambiguë" if hits else "ancre introuvable"
        out.append(evidence | {"etat": "non vérifiée", "motif": why})
    return {"date": str(at), "provenance": list(provenance.values()),
            "synthese": dict(Counter(x["etat"] for x in out)), "passages": out}


def safe(value):
    return re.sub(r"([\\\[\]_*\x60])", r"\\\1", escape(value, quote=False))


def report(result):
    titles = {x["code"]: x["titre"] for x in result["provenance"]}
    passed = result["synthese"].get("rattachée", 0)
    out = ["# Rôles documentés des clauses", "", f"Analyse au **{result['date']}** · "
           f"{passed}/{len(result['passages'])} annotations rattachées.", "",
           "Le rôle est renseigné dans la note de revue. LexDiff vérifie le rattachement au texte daté, "
           "pas la validité juridique de la note. Une annotation non rattachée ne qualifie pas le passage.", ""]
    for x in result["passages"]:
        title = safe(titles.get(x["code"], x["code"]))
        label = safe(x.get("numero", x["version"]))
        out += [f"## {title} · [{label}]({x['url']}) · {safe(x['passage'])}", ""]
        if x["etat"] == "non vérifiée":
            out += [f"**Non vérifiée** : {x['motif']}.", ""]
            continue
        links = " · ".join(f"[Source {i}]({u})" for i, u in enumerate(x["sources"], 1))
        out += [f"**{x['role'].capitalize()}**. {safe(x['lecture'])}", "",
                f"Ancre : « {safe(x['ancre'])} ».", "", links, ""]
    return "\n".join(out) + "\n"


def configure(parser):
    parser.add_argument("corpus", nargs="+", type=Path, help="un ou plusieurs corpus LEGI normalisés")
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--rapport", type=Path, required=True)


def run(args):
    targets = {args.json.resolve(), args.rapport.resolve()}
    inputs = {p.resolve() for p in (args.annotations, *args.corpus)}
    if len(targets) != 2 or targets & inputs:
        raise ValueError("Choisir des fichiers de sortie distincts des entrées et entre eux.")
    result = match([read(p) for p in args.corpus], load(args.annotations), args.date)
    args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.rapport.write_text(report(result), encoding="utf-8")
    return 0
