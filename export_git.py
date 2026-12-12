"""Créer un dépôt Git local qui rejoue les versions applicables par date."""
from collections import defaultdict
from datetime import date
import os
from pathlib import Path
import subprocess
from urllib.parse import quote

from catalogue import CID_RE
from corpus import read, typed


def invoke(dest, *args, at=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    if at:
        stamp = f"{at}T00:00:00+00:00"
        env.update(GIT_AUTHOR_NAME="LexDiff", GIT_AUTHOR_EMAIL="lexdiff@example.invalid",
                   GIT_COMMITTER_NAME="LexDiff", GIT_COMMITTER_EMAIL="lexdiff@example.invalid",
                   GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    try:
        p = subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", "-C", str(dest), *args],
                           env=env, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"Git : {exc.stderr.strip() or exc.stdout.strip()}") from exc
    return p.stdout.strip()


def render(article, raw):
    text = "\n\n<!-- Fragment distinct dans l’export LEGI -->\n\n".join(raw["fragments"])
    return (f"# Article {article.num}\n\nVersion LEGI : [{article.id}]({article.url}) "
            f"· Applicable depuis : {article.start}\n\n{text.rstrip()}\n")


def export(corpora, dest, first, last):
    if first > last:
        raise ValueError("--depuis doit précéder --jusqua.")
    seen, units, events, active = set(), defaultdict(list), defaultdict(set), {}
    sources = []
    for h, rows in corpora:
        code = h["code"]
        if not CID_RE.fullmatch(code) or code in seen:
            raise ValueError("Identifiant de code invalide ou dupliqué.")
        if last > date.fromisoformat(h["snapshot"]):
            raise ValueError("Date postérieure à la couverture du corpus.")
        seen.add(code)
        sources.append(h)
        for article, raw in zip(typed(rows), rows):
            if not article.num:
                continue
            key = code, article.num
            units[key].append((article, raw))
            for bound in (article.start, article.end):
                if bound and first < bound <= last:
                    events[bound].add(key)
    if not units:
        raise ValueError("Aucun article numéroté à exporter.")
    dest.mkdir(exist_ok=False)
    invoke(dest, "init", "--template=", "--initial-branch=main")
    notes = ["# États historiques du corpus LEGI", "", "Dépôt généré par LexDiff. "
             "Un commit correspond à un changement de l’état applicable à une date, pas à une loi. "
             "Ne pas déduire le texte modificateur de la seule date.", "",
             "Chaque fichier suit un numéro au sein d’un code. Les renumérotations ne sont pas suivies. "
             "Plusieurs versions actives pour un numéro sont conservées dans le même fichier et signalées. "
             "Les fragments d’un export transformé peuvent se chevaucher.", ""]
    for h in sorted(sources, key=lambda x: x["code"]):
        notes.append(f"- {h['code']} : instantané {h['snapshot']} ; source {h['source']} ; SHA-256 {h['sha256']}.")
    (dest / "README.md").write_text("\n".join(notes) + "\n", encoding="utf-8")
    n = 0
    for at, keys in [(first, units.keys()), *sorted(events.items())]:
        changed = at == first
        for key in sorted(keys):
            code, num = key
            versions = sorted(((a, r) for a, r in units[key] if a.active_at(at)), key=lambda p: p[0].id)
            signature = tuple(a.id for a, _ in versions)
            if signature == active.get(key, ()):
                continue
            active[key] = signature
            target = dest / code / f"article-{quote(num, safe='')}.md"
            if versions:
                target.parent.mkdir(exist_ok=True)
                ambiguity = "> Plusieurs versions applicables selon le corpus ; à vérifier.\n\n" if len(versions) > 1 else ""
                target.write_text(ambiguity + "\n---\n\n".join(render(a, r) for a, r in versions),
                                  encoding="utf-8", newline="\n")
            else:
                target.unlink()
            changed = True
        if changed:
            invoke(dest, "add", "--all")
            label = "État initial" if at == first else "Entrées en vigueur et fins d’application"
            invoke(dest, "commit", "--quiet", "-m", f"{label} : {at}", at=at)
            n += 1
    return n


def configure(p):
    p.add_argument("corpus", nargs="+", type=Path, help="corpus LEGI normalisés")
    p.add_argument("destination", type=Path, help="nouveau répertoire (ne doit pas exister)")
    p.add_argument("--depuis", required=True, type=date.fromisoformat)
    p.add_argument("--jusqua", required=True, type=date.fromisoformat)


def run(a):
    n = export([read(p) for p in a.corpus], a.destination, a.depuis, a.jusqua)
    print(f"Dépôt local créé : {n} états Git.")
    return 0
