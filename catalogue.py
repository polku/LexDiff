"""Catalogue des codes à partir des notices TEXTE_VERSION des archives LEGI."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys
import tarfile
import xml.etree.ElementTree as ET

from linter import name_key, parse_date

CID_RE = re.compile(r"LEGITEXT\d{12}")
FILE_RE = re.compile(r"LEGITEXT\d{12}\.xml$", re.I)


def version_bytes(path: Path):
    if path.is_dir():
        for p in sorted(path.rglob("*.xml")):
            if "version" in p.parts and FILE_RE.fullmatch(p.name) and not p.is_symlink():
                if p.stat().st_size > 4_000_000:
                    raise ValueError(f"Notice trop volumineuse : {p.name}")
                yield p.name, p.read_bytes()
    else:
        with tarfile.open(path,"r|*") as t:
            for m in t:
                name=m.name.rsplit("/",1)[-1]
                if not m.isfile():
                    continue
                if name=="liste_suppression_legi.dat":
                    if m.size>8_000_000:
                        raise ValueError("Liste de suppressions trop volumineuse")
                    with t.extractfile(m) as f:
                        for line in f.read().decode("utf-8-sig").splitlines():
                            last=line.strip().rsplit("/",1)[-1].removesuffix(".xml")
                            if "/texte/version/" in line and CID_RE.fullmatch(last):
                                yield last, None
                    continue
                if "/texte/version/" in m.name and FILE_RE.fullmatch(name):
                    if m.size>4_000_000:
                        raise ValueError(f"Notice trop volumineuse : {name}")
                    with t.extractfile(m) as f:
                        yield name,f.read()


def parse_version(raw: bytes) -> dict | None:
    if re.search(rb"<!ENTITY\s",raw,re.I):
        raise ValueError("Déclaration d’entité XML interdite")
    xml=ET.fromstring(raw)
    if xml.tag!="TEXTE_VERSION" or xml.findtext("./META/META_COMMUN/NATURE")!="CODE":
        return None
    common=xml.find("./META/META_COMMUN")
    chrono=xml.find("./META/META_SPEC/META_TEXTE_CHRONICLE")
    version=xml.find("./META/META_SPEC/META_TEXTE_VERSION")
    if version is None or chrono is None:
        return None
    ident, cid=common.findtext("ID","").strip(), chrono.findtext("CID","").strip()
    if not CID_RE.fullmatch(ident) or not CID_RE.fullmatch(cid):
        return None
    titres=list(dict.fromkeys(t.strip() for t in (version.findtext("TITRE",""),version.findtext("TITREFULL","")) if t.strip()))
    if not titres:
        return None
    return dict(id=ident,code=cid,titres=titres,debut=version.findtext("DATE_DEBUT"),
                fin=version.findtext("DATE_FIN"),etat=version.findtext("ETAT",""))


def catalogue(paths: list[Path], at: date | None=None) -> list[dict]:
    versions={}
    for path in paths:
        writes,deletes={},set()
        for name,raw in version_bytes(path):
            if raw is None:
                deletes.add(name)
            else:
                try:
                    row=parse_version(raw)
                except (ValueError,ET.ParseError) as err:
                    raise ValueError(f"{name} : {err}") from err
                if row:
                    writes[row["id"]]=row
        for key in deletes:
            versions.pop(key,None)
        versions.update(writes)
    groups=defaultdict(list)
    for v in versions.values():
        debut,fin=parse_date(v["debut"]),parse_date(v["fin"])
        if at and ((debut and debut>at) or (fin and fin<=at)
                   or (v["etat"] in {"ABROGE","MODIFIE","TRANSFERE"} and fin is None)
                   or v["etat"] in {"ANNULE","MODIFIE_MORT_NE","ABROGE_MORT_NE","NON_VIGUEUR"}):
            continue
        groups[v["code"]].append(v)
    out=[]
    for cid,vs in groups.items():
        vs.sort(key=lambda v:(parse_date(v["debut"]) or date.min,v["id"]),reverse=True)
        titles=vs[0]["titres"]+sorted({t for v in vs for t in v["titres"] if t not in vs[0]["titres"]})
        out.append(dict(code=cid,titre=titles[0],alias=titles,
                        source=f"https://www.legifrance.gouv.fr/codes/texte_lc/{cid}"))
    return sorted(out,key=lambda v:(name_key(v["titre"]),v["code"]))


def registry(rows: list[dict]) -> dict[str,list[str]]:
    d=defaultdict(set)
    for row in rows:
        for title in [row["titre"],*row.get("alias",[])]:
            if title:
                d[title].add(row["code"])
    return {k:sorted(v) for k,v in d.items()}


def identifier(value: str, entries: list[dict]) -> str:
    if CID_RE.fullmatch(value.upper()):
        return value.upper()
    key=name_key(value)
    matches={row["code"] for row in entries
             if any(name_key(s)==key for s in [row["titre"],*row.get("alias",[])])}
    if len(matches)==1:
        return next(iter(matches))
    if not matches:
        raise ValueError(f"Code absent du catalogue : {value}. Indiquer son identifiant LEGITEXT.")
    raise ValueError(f"Nom ambigu : {value} ({', '.join(sorted(matches))}). Choisir un identifiant LEGITEXT.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources",nargs="+",type=Path)
    p.add_argument("--date",type=date.fromisoformat)
    p.add_argument("--filtre",default="")
    p.add_argument("-o","--output",type=Path)
    a=p.parse_args()
    try:
        rows=[r for r in catalogue(a.sources,a.date) if not a.filtre
              or any(name_key(a.filtre) in name_key(s) for s in [r["titre"],*r["alias"]])]
        data=json.dumps(rows,ensure_ascii=False,indent=2)+"\n"
        if a.output: a.output.write_text(data,encoding="utf-8")
        else: sys.stdout.write(data)
    except (OSError,ValueError,tarfile.TarError) as err:
        print(f"Erreur : {err}",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
