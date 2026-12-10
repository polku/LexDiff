"""Audit daté de renvois dans les articles XML du stock LEGI (DILA)."""
from __future__ import annotations

import argparse
from collections import defaultdict, Counter
from dataclasses import asdict, dataclass
from datetime import date
import json
from pathlib import Path
import re
import sys
import tarfile
import unicodedata
import xml.etree.ElementTree as ET

ENERGIE = "LEGITEXT000023983208"
CHAUFFAGE = "LEGISCTA000031748163"
PENAL = "LEGITEXT000006070719"
DILA = "https://www.data.gouv.fr/datasets/legi-codes-lois-et-reglements-consolides"
ARTICLE_FILE = re.compile(r"LEGIARTI\d{12}\.xml$", re.I)
COMITE = re.compile(r"comité\s+consultatif\s+de\s+l['’]utilisation\s+de\s+l['’]énergie", re.I)
# Le pluriel, les listes et les bornes de plage sont explicites, sans inventer
# un article intermédiaire à partir de la seule numérotation.
PREFIX = r"(?:LO|LR|L|R\*\*?|R|D\*?|A)"
NUM = (r"\d+(?:\s*[-‐‑–]\s*\d+)*(?:er|re)?"
       r"(?:\s*[-‐‑–]\s*(?-i:[A-Z])\b|\s+(?-i:[A-Z])\b)?"
       r"(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?")
TOKEN = rf"(?:{PREFIX}\.?\s*)?{NUM}"
SEPARATOR = r"\s*(?:,\s*(?:(?:et|ou)\s+)?|\s+(?:et|ou|à)\s+)\s*"
GROUP = re.compile(rf"\barticles?\s+(?P<refs>{TOKEN}(?:{SEPARATOR}{TOKEN})*)(?![\w-])", re.I)
MEMBER = re.compile(rf"(?:(?P<p>{PREFIX})\.?\s*)?(?P<n>{NUM})", re.I)
QUALIFIER = re.compile(
    r"^\s+(?P<scope>du\s+présent\s+code|du\s+même\s+code|du\s+code|de\s+la\s+loi|"
    r"de\s+l['’]ordonnance|du\s+décret|de\s+l['’]arrêté|du\s+règlement|de\s+la\s+directive)\b"
    r"(?P<tail>[^.;:\n]{0,160})", re.I)
DEFAULT_NAMES = {"Code de l'énergie": ENERGIE, "Code pénal": PENAL}



def fold(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c)).replace("’", "'")


def normalize(s: str) -> str:
    s = re.sub(r"\s+", " ", s.strip().upper()).translate(str.maketrans("‐‑–", "---"))
    m = MEMBER.fullmatch(s)
    if not m:
        return s
    number=re.sub(r"\s*-\s*", "-", m["n"])
    number=re.sub(r"(?<=\d)(?:ER|RE)\b", "", number)
    return (m["p"] or "") + number


def parse_date(s: str | None) -> date | None:
    return date.fromisoformat(s) if s and s not in {"0000-00-00", "2999-01-01"} else None


@dataclass(frozen=True)
class Article:
    id: str
    code: str
    num: str
    start: date | None
    end: date | None
    state: str
    sections: tuple[tuple[str, date | None, date | None], ...]
    text: str

    @property
    def url(self) -> str:
        return f"https://www.legifrance.gouv.fr/codes/article_lc/{self.id}"

    def active_at(self, at: date) -> bool:
        # L’ancienne version MODIFIE/ABROGE peut être applicable avant sa fin.
        return (self.start is not None and self.start <= at
                and (self.end is None or at < self.end)
                and self.state not in {"ANNULE", "DISJOINT", "NON_VIGUEUR", "MODIFIE_MORT_NE", "ABROGE_MORT_NE"}
                and not (self.state in {"ABROGE", "MODIFIE", "TRANSFERE", "PERIME"} and self.end is None))


def body_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    out: list[str] = []
    def visit(e: ET.Element) -> None:
        if e.tag.lower() in {"p", "br", "li", "tr"}:
            out.append("\n")
        if e.text:
            out.append(e.text)
        for child in e:
            visit(child)
            if child.tail:
                out.append(child.tail)
        if e.tag.lower() in {"p", "li", "tr"}:
            out.append("\n")
    visit(node)
    return "\n".join(line for x in "".join(out).splitlines() if (line := " ".join(x.split())))


def parse_xml(raw: bytes) -> Article | None:
    # Les archives officielles ont une déclaration DTD, pas besoin de l’ouvrir.
    if re.search(rb"<!ENTITY\s", raw, re.I):
        raise ValueError("Déclaration d’entité XML interdite")
    root = ET.fromstring(raw)
    if root.tag != "ARTICLE":
        return None
    spec = root.find("./META/META_SPEC/META_ARTICLE")
    ctx = root.find("./CONTEXTE/TEXTE")
    ident = root.findtext("./META/META_COMMUN/ID", "").strip()
    if spec is None or ctx is None or not re.fullmatch(r"LEGIARTI\d{12}", ident):
        return None
    code = ctx.get("cid") or ctx.get("cidtexte") or ""
    if not code:
        return None
    sections = tuple(dict.fromkeys((n.get("id"), parse_date(n.get("debut")),
                                   parse_date(n.get("fin"))) for n in ctx.iter("TITRE_TM") if n.get("id")))
    num = normalize(spec.findtext("NUM", ""))
    if not num:
        return None
    return Article(ident, code, num, parse_date(spec.findtext("DATE_DEBUT")),
                   parse_date(spec.findtext("DATE_FIN")), spec.findtext("ETAT", "").strip(),
                   sections, body_text(root.find("./BLOC_TEXTUEL/CONTENU")))


def xml_stream(path: Path, codes: set[str]):
    if path.is_dir():
        for f in sorted(path.rglob("*.xml")):
            if ARTICLE_FILE.fullmatch(f.name) and not f.is_symlink():
                if f.stat().st_size > 4_000_000:
                    raise ValueError(f"XML trop volumineux : {f.name}")
                yield f.name, f.read_bytes()
    elif path.suffix.lower() == ".xml":
        if path.stat().st_size > 4_000_000:
            raise ValueError(f"XML trop volumineux : {path.name}")
        yield path.name, path.read_bytes()
    else:
        with tarfile.open(path, "r|*") as archive:
            for m in archive:
                name = m.name.rsplit("/", 1)[-1]
                if m.isfile() and name == "liste_suppression_legi.dat":
                    if m.size > 8_000_000:
                        raise ValueError(f"Liste de suppressions trop volumineuse : {name}")
                    with archive.extractfile(m) as f:
                        for line in f.read().decode("utf-8-sig").splitlines():
                            last = line.strip().rsplit("/", 1)[-1].removesuffix(".xml")
                            if re.fullmatch(r"LEGIARTI\d{12}", last):
                                yield last, None
                    continue
                if m.isfile() and ARTICLE_FILE.fullmatch(name):
                    if "/TEXT/" in m.name and not any("/" + c + "/" in m.name for c in codes):
                        continue
                    if m.size > 4_000_000:
                        raise ValueError(f"XML trop volumineux : {name}")
                    with archive.extractfile(m) as f:
                        yield name, f.read()


def materialize(paths: list[Path], codes: set[str]) -> dict[str, tuple[Article, bytes]]:
    data = {}
    markers = tuple(c.encode() for c in codes)
    for path in paths:
        writes, deletes = {}, set()
        for name, raw in xml_stream(path, codes):
            if raw is None:
                deletes.add(name)
                continue
            if not any(cid in raw for cid in markers):
                continue
            try:
                a = parse_xml(raw)
            except (ValueError, ET.ParseError) as err:
                raise ValueError(f"{name} : {err}") from err
            if a and a.code in codes:
                writes[a.id] = (a, raw)
        for key in deletes:
            data.pop(key, None)
        data.update(writes)
    return data


def load(paths: list[Path], codes: set[str]) -> list[Article]:
    return sorted((a for a, _ in materialize(paths, codes).values()),
                  key=lambda a: (a.code, a.num, a.start or date.min, a.id))


@dataclass(frozen=True)
class Finding:
    article: str
    source: str
    ref: str
    status: str
    excerpt: str
    targets: tuple[str, ...] = ()
    detail: str = ""


def name_key(s: str) -> str:
    return " ".join(fold(s).split())


def code_alias_index(registry: dict[str, str | list[str]] | None = None):
    # L’index ne choisit pas arbitrairement si un libellé désigne plusieurs codes.
    names = defaultdict(set)
    for title, ids in (registry or DEFAULT_NAMES).items():
        for ident in [ids] if isinstance(ids, str) else ids:
            names[name_key(title)].add(ident)
    return sorted(names.items(), key=lambda item: (-len(item[0]), item[0]))


def target_code(a: Article, qualifier: re.Match | None, names, previous: str | None) -> str | None:
    if qualifier is None:
        return a.code
    scope = name_key(qualifier["scope"])
    if scope == "du present code":
        return a.code
    if scope == "du meme code":
        return previous
    if scope != "du code":
        return None
    target_name = name_key("code" + qualifier["tail"])
    for name, ids in names:
        if target_name == name or target_name.startswith(name + " ") or target_name.startswith(name + ","):
            return next(iter(ids)) if len(ids) == 1 else None
    return None


def excerpt_for(text: str, left: int, right: int) -> str:
    start = max(0, left - 45)
    end = min(len(text), right + 65)
    if start:
        cut = text.find(" ", start, left)
        start = cut + 1 if cut >= 0 else start
    if end < len(text):
        cut = text.rfind(" ", right, end)
        end = cut if cut >= 0 else end
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


def audit(rows: list[Article], at: date, code: str, section: str,
          registry: dict[str, str | list[str]] | None = None,
          mentions: tuple[str, ...] | None = None) -> tuple[list[Article], list[Finding]]:
    watched = ([COMITE] if code == ENERGIE else []) if mentions is None else [
        re.compile(r"(?<!\w)"+re.sub(r"['’]", "['’]", re.escape(label.strip()))+r"(?!\w)", re.I)
        for label in mentions if label.strip()
    ]
    names = code_alias_index(registry)
    index = defaultdict(list)
    for row in rows:
        index[row.code, row.num].append(row)
    pilot = sorted((a for a in rows if a.code == code and (not section or any(
                        sid == section and (begin is None or begin <= at) and (end is None or at < end)
                        for sid, begin, end in a.sections))
                    and a.active_at(at)), key=lambda a: (a.num, a.id))
    findings = []
    for a in pilot:
        txt = " ".join(a.text.split())
        previous = None
        for g in GROUP.finditer(txt):
            q = QUALIFIER.match(txt[g.end():])
            dst = target_code(a, q, names, previous)
            previous = dst
            excerpt = excerpt_for(txt, g.start(), q.end() + g.end() if q else g.end())
            carry = ""
            for m in MEMBER.finditer(g["refs"]):
                if m["p"]:
                    carry = m["p"]
                ref = normalize(carry + m["n"])
                all_versions = index[dst, ref]
                active = [x for x in all_versions if x.active_at(at)]
                # Une fin de version n’est pas à elle seule une abrogation.
                latest = max((x.end for x in all_versions if x.end and x.end <= at), default=None)
                abrogated = [x for x in all_versions if x.state in {"ABROGE", "ABROGE_DIFF"} and x.end and x.end == latest]
                if len(active) > 1:
                    status, targets, detail = "ambigu", active, "Plusieurs versions valides à cette date."
                elif active:
                    status, targets, detail = "résolu", active, "Version valide à la date d’analyse."
                elif abrogated:
                    status, targets, detail = "abrogé", abrogated, "Dernière version échue explicitement marquée ABROGE dans le corpus ; aucun successeur actif identifié."
                else:
                    status, targets, detail = "hors corpus", [], ("Code cible non identifié ; aucune conclusion juridique." if dst is None
                                  else "Cible non établie dans les données chargées ; aucune conclusion juridique.")
                if re.search(r"\sà\s", g["refs"]):
                    detail += " Plage : seules les bornes sont vérifiées."
                findings.append(Finding(a.num, a.url, ref, status, excerpt, tuple(x.url for x in targets), detail))
        for expression in watched:
            for m in expression.finditer(txt):
                findings.append(Finding(a.num, a.url, m[0], "mention à vérifier",
                                        excerpt_for(txt, m.start(), m.end()), (),
                                        "Mention textuelle, pas un renvoi numéroté. Statut juridique et effets non établis par cette détection."))
    return pilot, findings


def report(rows: list[Article], pilot: list[Article], findings: list[Finding], at: date, notice: str = '') -> str:
    counts = Counter(f.status for f in findings)
    summary = ", ".join(f"{s} : {n}" for s, n in sorted(counts.items())) or "aucun renvoi reconnu"
    out = ["# Audit des renvois juridiques", "",
           f"**Date analysée :** {at.isoformat()} · **Articles audités :** {len(pilot)} "
           f"· **Versions indexées :** {len(rows)}", "",
           f"Format source : [DILA, données LEGI]({DILA}). Résultat : {summary}.", "",
           *([notice, ""] if notice else []),
           "Une cible absente n’est pas déclarée cassée. Les bornes de plages sont analysées séparément. "
           "Le rapport ne tranche ni la validité juridique ni l’activité d’un organisme.", "", "## Articles", ""]
    for a in pilot:
        end = a.end.isoformat() if a.end else "sans fin renseignée"
        start = a.start.isoformat() if a.start else "début non renseigné"
        out.append(f"- [{a.num}]({a.url}) · {a.id} · {start} → {end}")
    out += ["", "## Constats", ""]
    for f in findings:
        dst = " · " + ", ".join(f"[cible {i}]({u})" for i, u in enumerate(f.targets, 1)) if f.targets else ""
        out += [f"- [{f.article}]({f.source}) → **{f.ref}** · **{f.status}**{dst}",
                f"  - Extrait : « {f.excerpt} »", f"  - {f.detail}"]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources", nargs="+", type=Path, help="archives tar.gz ou répertoires d’articles XML LEGI")
    p.add_argument("--date", required=True, type=date.fromisoformat, help="YYYY-MM-DD")
    p.add_argument("--code", default=ENERGIE, help="CID du code à auditer")
    p.add_argument("--section", help="ID de section ; par défaut pilote chauffage pour énergie, sinon tout le code")
    p.add_argument("--index-code", action="append", default=[], help="CID supplémentaire pour résoudre les renvois")
    p.add_argument("--format", choices=("md", "json"), default="md")
    p.add_argument("--notice", default="", help="note de provenance à reproduire dans le rapport")
    p.add_argument("-o", "--output", type=Path)
    args = p.parse_args(argv)
    try:
        rows = load(args.sources, {args.code, PENAL, *args.index_code})
        section = args.section if args.section is not None else (CHAUFFAGE if args.code == ENERGIE else "")
        pilot, findings = audit(rows, args.date, args.code, section)
        if not pilot:
            raise ValueError("aucun article applicable trouvé pour ce code, cette section et cette date")
        content = (report(rows, pilot, findings, args.date, args.notice) if args.format == "md" else
                   json.dumps({"date": args.date, "versions_indexees": len(rows),
                               "notice": args.notice,
                               "articles": [asdict(a) | {"url": a.url} for a in pilot],
                               "constats": [asdict(f) for f in findings]},
                              default=str, ensure_ascii=False, indent=2) + "\n")
        if args.output:
            args.output.write_text(content, encoding="utf-8")
        else:
            sys.stdout.write(content)
    except (OSError, ValueError, tarfile.TarError) as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
