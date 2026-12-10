from datetime import date
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

from analyse_code import analyze
from catalogue import catalogue, identifier, registry
from corpus import read
from linter import Article, audit, normalize

ROOT=Path(__file__).resolve().parents[1]
CIVIL="LEGITEXT000006070721"
TRAVAIL="LEGITEXT000006072050"
ROUTE="LEGITEXT000006074228"
AT=date(2026,10,31)


def art(i, code, num, text="", state="VIGUEUR", end=None):
    return Article(f"LEGIARTI{i:012d}",code,num,date(2010,1,1),end,state,(),text)


def xml_notice(cid,title,nature="CODE"):
    return f"""<TEXTE_VERSION><META><META_COMMUN><ID>{cid}</ID><NATURE>{nature}</NATURE>
    </META_COMMUN><META_SPEC><META_TEXTE_CHRONICLE><CID>{cid}</CID></META_TEXTE_CHRONICLE>
    <META_TEXTE_VERSION><TITRE>{title}</TITRE><ETAT>VIGUEUR</ETAT><DATE_DEBUT>2010-01-01</DATE_DEBUT>
    <DATE_FIN>2999-01-01</DATE_FIN></META_TEXTE_VERSION></META_SPEC></META></TEXTE_VERSION>""".encode()


def xml_article(a):
    end=a.end or "2999-01-01"
    return f"""<ARTICLE><META><META_COMMUN><ID>{a.id}</ID></META_COMMUN><META_SPEC><META_ARTICLE>
    <ETAT>{a.state}</ETAT><NUM>{a.num}</NUM><DATE_DEBUT>{a.start}</DATE_DEBUT><DATE_FIN>{end}</DATE_FIN>
    </META_ARTICLE></META_SPEC></META><CONTEXTE><TEXTE cid="{a.code}"/></CONTEXTE>
    <BLOC_TEXTUEL><CONTENU><p>{a.text}</p></CONTENU></BLOC_TEXTUEL></ARTICLE>""".encode()


def archive(path, pairs):
    with tarfile.open(path,"w:gz") as t:
        for name,raw in pairs:
            row=tarfile.TarInfo(name)
            row.size=len(raw)
            t.addfile(row,io.BytesIO(raw))


class MultiCode(unittest.TestCase):
    def setUp(self):
        self.src=art(1,ROUTE,"L1-1","Voir l’article 1er du Code civil, l’article 2 du même code et "
                     "l’article L. 1-2 du présent code. Voir l’article L. 1-2 du code inconnu.")
        self.civ=art(2,CIVIL,"1")
        self.civ2=art(3,CIVIL,"2")
        self.internal=art(4,ROUTE,"L1-2")
        self.homonym=art(5,CIVIL,"L1-2")
        self.names={"Code civil":CIVIL,"Code de la route":ROUTE}

    def test_scoped_references_never_pick_another_codes_homonym(self):
        _,out=audit([self.src,self.civ,self.civ2,self.internal,self.homonym],AT,ROUTE,"",self.names)
        hits=[f for f in out if f.article=="L1-1"]
        self.assertEqual([(h.ref,h.status,h.targets) for h in hits],
             [("1","résolu",(self.civ.url,)),("2","résolu",(self.civ2.url,)),
              ("L1-2","résolu",(self.internal.url,)),("L1-2","hors corpus",())])

    def test_missing_external_index_does_not_fall_back_to_local_number(self):
        s=art(6,ROUTE,"L1-1","Selon l’article L. 1-2 du code civil.")
        _,f=audit([s,self.internal],AT,ROUTE,"",self.names)
        self.assertEqual(f[0].status,"hors corpus")

    def test_ambiguous_code_name_and_french_numbering(self):
        self.assertEqual(normalize("1er"),"1")
        self.assertEqual(normalize("L. 100-1 A"),"L100-1 A")
        self.assertEqual(normalize("D. 251-1-A"),"D251-1-A")
        s=art(6,ROUTE,"L1-1","L’article L. 100-1 A du code civil est cité.")
        point=art(7,CIVIL,"L100-1 A")
        _,f=audit([s,point],AT,ROUTE,"",{"Code civil":[CIVIL,TRAVAIL]})
        self.assertEqual(f[0].status,"hors corpus")
        _,f=audit([s,point],AT,ROUTE,"",self.names)
        self.assertEqual(f[0].targets,(point.url,))

    def test_catalogue_native_archive_date_name_and_deletion(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/"base.tar.gz"
            delta=Path(d)/"delta.tar.gz"
            civ=f"legi/{CIVIL}/texte/version/{CIVIL}"
            archive(base,[(civ+".xml",xml_notice(CIVIL,"Code civil")),
                          (f"legi/{ROUTE}/texte/version/{ROUTE}.xml",xml_notice(ROUTE,"Code de la route")),
                          (f"legi/{TRAVAIL}/texte/version/{TRAVAIL}.xml",xml_notice(TRAVAIL,"Autre texte","LOI"))])
            archive(delta,[("liste_suppression_legi.dat",f"{civ}\n".encode())])
            full=catalogue([base],AT)
            self.assertEqual(identifier("  CODE  civil  ",full),CIVIL)
            self.assertEqual(set(registry(full)),{"Code civil","Code de la route"})
            self.assertEqual({x["code"] for x in catalogue([base,delta],AT)},{ROUTE})

    def test_generic_cli_archive_to_report_and_normalized_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"archive.tar.gz"
            args=[]
            for title,code in self.names.items():
                args.append((f"legi/{code}/texte/version/{code}.xml",xml_notice(code,title)))
            for a in (self.src,self.internal,self.civ,self.civ2,self.homonym):
                args.append((f"legi/TEXT/{a.code}/article/{a.id}.xml",xml_article(a)))
            archive(source,args)
            cmd=[sys.executable,str(ROOT/"lexdiff.py")]
            common=[str(source),"--code","Code de la route","--instantane",str(AT)]
            js,md,out=root/"audit.json",root/"audit.md",root/"route.jsonl.gz"
            subprocess.run([*cmd,"audit",*common,"--indexer","Code civil",
                            "--json",str(js),"--rapport",str(md)],check=True)
            data=json.loads(js.read_text())
            self.assertEqual(data["actifs"],2)
            self.assertEqual(len(data["graphe"]["aretes_intercodes"]),2)
            self.assertIn("Code de la route",md.read_text())
            subprocess.run([*cmd,"normaliser",*common,"-o",str(out)],check=True)
            header,rows=read(out)
            self.assertEqual(header["code"],ROUTE)
            self.assertEqual({r["code"] for r in rows},{ROUTE})
            self.assertEqual(analyze(header,rows,AT)["actifs"],2)
            with self.assertRaises(ValueError):
                analyze(header,rows,AT,supporting=[(header,rows)])
            with self.assertRaises(ValueError):
                analyze(header,rows,date(2026,11,1))

if __name__=="__main__":
    unittest.main()
