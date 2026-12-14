const {test}=require("node:test");
const assert=require("node:assert/strict");
const {find,impact}=require("../interface/atelier.js");
const corpus={
  chemins:[["Code témoin","Section 1 : Principes"],["Code témoin","Section 2 : Dérogations au repos dominical"],
    ["Code témoin","Section 3 : Procédure administrative"],["Code témoin","Section 4 : Chauffage"]],
  articles:[
    ["R10-1","1",0,"Dans l’intérêt des salariés, le repos hebdomadaire est donné le dimanche.",true],
    ["R10-2","2",0,"Le repos hebdomadaire a une durée minimale de vingt-quatre heures.",true],
    ["R10-3","3",1,"Un arrêté peut autoriser une dérogation au repos dominical.",true],
    ["R10-4","4",1,"Le salarié privé de repos dominical bénéficie d’un repos compensateur.",true],
    ["R10-5","5",2,"La demande prévue à l’article R. 10-3 est adressée au préfet.",true],
    ["R10-6","6",3,"Les températures de chauffage sont plafonnées.",false],
  ],
  renvois:[[2,0,false],[3,0,false],[4,2,false],[5,4,true]]
};

test("a topic recovers the rule, related guarantees and non-matching references",()=>{
  const results=find(corpus,"travail le dimanche");
  assert(results.hits.some(x=>x.i===4&&x.reason.includes("Renvoi")));
  assert(results.hits.some(x=>x.i===1&&x.reason.includes("principes")));
  assert.equal(results.summary.find(x=>x[0]==="Règle générale")[1][0].i,0);
  assert(results.summary.find(x=>x[0]==="Contreparties et garanties")[1].some(x=>x.i===3));
  assert(!results.hits.some(x=>x.i===5));
});

test("discovery hands its source evidence to the same dossier renderer",()=>{
  const r=find(corpus,"", {chemin:corpus.chemins[3],articles:["R10-6"]});
  assert.equal(r.hits[0].i,5);
});

test("only explicit selected removals are simulated; no automatic cascade",()=>{
  assert.deepEqual(impact(corpus,[]),[]);
  assert.deepEqual(impact(corpus,[0]),[[2,[{i:0,range:false}]],[3,[{i:0,range:false}]]]);
  assert.deepEqual(impact(corpus,[0,2]),[[3,[{i:0,range:false}]],[4,[{i:2,range:false}]]]);
  assert.deepEqual(impact(corpus,[5]),[]);
});

test("a discovered subject keeps all its indexed branches, even with no shared words",()=>{
  const results=find(corpus,"",{indices:[0,1,3],articles:[]});
  assert.equal(results.total,3);
  assert.deepEqual(results.direct,[0,1,3]);
});

test("the downloaded AI dossier includes scoped full sources, instructions and related edges",()=>{
  const {dossierIA}=require("../interface/atelier.js");
  const res=dossierIA(corpus,{code:"Code témoin",date:"2026-10-31",label:"Un sujet à tester",
    sujet:{indices:[0,1,2],rattaches:[3,4]}});
  assert.equal(res.filename,"lexdiff-un-sujet-a-tester.txt");
  assert.match(res.text,/CONSIGNE POUR L’IA/);
  assert.match(res.text,/2026-10-31/);
  assert.match(res.text,/3\/3 dispositions centrales ; 2\/2 dispositions liées/);
  assert.match(res.text,/Le repos hebdomadaire a une durée minimale de vingt-quatre heures\./);
  assert.match(res.text,/https:\/\/www.legifrance.gouv.fr\/codes\/article_lc\/5/);
  assert.match(res.text,/R10-5 \(5\) → R10-3 \(3\)/);
  assert.doesNotMatch(res.text,/Article R10-6/);
  assert.equal(res.omitted,0);
});

test("lexical exports signal scope and budget omissions rather than clipping article text",()=>{
  const {dossierIA}=require("../interface/atelier.js");
  const found=find(corpus,"travail le dimanche");
  const args={code:"Code témoin",date:"2026-10-31",label:"travail le dimanche",found};
  const full=dossierIA(corpus,args);
  assert.match(full.text,/Recherche : travail le dimanche/);
  assert.match(full.text,/Article R10-5/);
  const clipped=dossierIA(corpus,{...args,budget:10});
  assert(clipped.omitted>0);
  assert.match(clipped.text,/Limite de taille/);
  assert.doesNotMatch(clipped.text,/Article R10-/);
});
