"""Annotations de fin d’application relues et sourcées, sans modifier le corpus."""
from datetime import date
import json
import re
from urllib.parse import urlsplit


def load(path):
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Échéances : liste de notices attendue.")
    result = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {"code", "versions", "date", "motif", "sources"}:
            raise ValueError("Échéances : notice incomplète ou inconnue.")
        code = record["code"]
        versions = record["versions"]
        if not isinstance(code, str) or not re.fullmatch(r"LEGITEXT\d{12}", code):
            raise ValueError("Échéances : identifiant LEGITEXT invalide.")
        if not isinstance(versions, list) or not versions or any(
            not isinstance(i, str) or not re.fullmatch(r"LEGIARTI\d{12}", i) for i in versions
        ):
            raise ValueError("Échéances : indiquer les versions LEGIARTI exactes.")
        end = record["date"]
        if not isinstance(end, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", end):
            raise ValueError("Échéances : date ISO attendue.")
        date.fromisoformat(end)
        motive = record["motif"]
        if not isinstance(motive, str) or not motive.strip():
            raise ValueError("Échéances : motif indispensable.")
        sources = record["sources"]
        if not isinstance(sources, list) or not sources or not all(isinstance(s, str) for s in sources):
            raise ValueError("Échéances : fournir au moins un lien de preuve.")
        for link in sources:
            parts = urlsplit(link)
            if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or re.search(r"""[\s()<>"'\\\[\]]""", link)):
                raise ValueError("Échéances : lien de preuve HTTPS invalide.")
        for version in versions:
            key = code, version
            if key in result:
                raise ValueError(f"Échéances : version annotée plusieurs fois : {version}.")
            result[key] = {"date": end, "motif": " ".join(motive.split()), "sources": sources}
    return result


def detect(lookup, notes, before, after):
    """Signaler uniquement une version que les métadonnées donnent encore applicable."""
    differences = {}
    for url, article in sorted(lookup.items()):
        note = notes.get((article.code, article.id))
        if not note:
            continue
        end = date.fromisoformat(note["date"])
        dates = [str(at) for at in (before, after) if at >= end and article.active_at(at)]
        if dates:
            differences[url] = {"numero": article.num, "id": article.id, "code": article.code, "url": url,
                                "etat_corpus": article.state, "debut_corpus": str(article.start),
                                "fin_corpus": str(article.end) if article.end else None,
                                "dates_en_ecart": dates, "echeance_documentee": note}
    return differences
