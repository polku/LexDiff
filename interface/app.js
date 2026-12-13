"use strict";
const D = JSON.parse(document.querySelector("#data").textContent);
const $ = (id) => document.getElementById(id);
const esc = (x) => String(x ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date = (x) => x ? new Date(x+"T00:00:00Z").toLocaleDateString("fr-FR", {dateStyle:"medium",timeZone:"UTC"}) : "";
const num = (x) => x.toLocaleString("fr-FR");
const norm = (x) => String(x).normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase().replace(/[\W_]/g,"");
const href = (url, label) => {
  if (typeof url !== "string" || !/^https:\/\/[a-z0-9.-]+(?:\/|$)/i.test(url)) return esc(label);
  return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
};
const tag = (text, warn=false) => `<span class="tag${warn?" warn":""}">${esc(text)}</span>`;
const h = (eyebrow, title, lead) => `<div class="panel"><p class="eyebrow">${eyebrow}</p><h2>${title}</h2><p class="label">${lead}</p>`;
const history = D.historique;
$("snapshot").textContent = date(D.snapshot);
$("snapshot").dateTime = D.snapshot;
if (/^https:\/\//.test(D.source)) $("source").href = D.source;
const atlas = D.carte;
$("titre-code").textContent = atlas.titre;
$("active-count").textContent = num(atlas.articles.reduce((n,a)=>n+a[2],0))+" articles dans l’archive à cette date";
$("workspaces").hidden = !history&&!D.reformes&&!D.propositions_auto;
if(D.codes_publics?.length){
  $("code-switch").hidden=false;
  $("code-switch").innerHTML=D.codes_publics.map(([nom,url])=>nom===atlas.titre
    ?`<strong aria-current="true">${esc(nom)}</strong>`:`<a href="${esc(url)}">${esc(nom)}</a>`).join("");
}

function compactDiff(x){
  return `<div class="body"><p>${x.avant?href(x.avant,"Version avant"):""} ${x.avant&&x.apres?" · ":""} ${x.apres?href(x.apres,"Version après"):""}</p>
  ${x.diff.length?`<ul class="changes">${x.diff.map(t=>`<li class="${t.startsWith("-")?"removed":""}">${esc(t)}</li>`).join("")}</ul>`:""}
  ${x.candidats.length?`<p class="micro">Versions candidates : ${x.candidats.map(id=>href("https://www.legifrance.gouv.fr/codes/article_lc/"+id,id)).join(" · ")}</p>`:""}
  </div>`;
}

function linkedByAct(article){
  return D.couplage?.paires.some(p=>p.a.numero===article || p.b.numero===article);
}
function actTitle(s){
  const kinds={LOI:"Loi",DECRET:"Décret",ORDONNANCE:"Ordonnance",ARRETE:"Arrêté"};
  const kind=kinds[s.nature]||"Texte";
  return s.nature||s.numero_texte ? [kind,s.numero_texte?"n° "+s.numero_texte:"",s.date_signature?"du "+date(s.date_signature):""].filter(Boolean).join(" ") : date(s.date_signature)||s.id;
}
function renderGroups(article="") {
  const bundle = D.couplage;
  const groups=bundle.groupes, labelsFor=g=>g.articles.map(a=>a.numero);
  const known=g=>bundle.code==="LEGITEXT000023983208"&&labelsFor(g).join("|")==="L134-25|L134-26|L134-29";
  const byNum = new Map(atlasRows.map(a=>[a.id,a]));
  const labelCache=new Map();
  function label(g){
    if(known(g))return "Procédure de sanction de la CRE";
    if(labelCache.has(g))return labelCache.get(g);
    const paths=labelsFor(g).map(n=>byNum.get(n)?.path||[]);
    const shared=paths[0].filter((_,i)=>paths.every(p=>p.slice(0,i+1).join("|")===paths[0].slice(0,i+1).join("|")));
    const clean=shared.length>=3 ? compact(shared.at(-1)) : "";
    const ids=labelsFor(g).slice(0,3).join(", ")+(g.articles.length>3?"…":"");
    const display=clean && !/dispositions (générales|communes)/i.test(clean)?clean.slice(0,65)+" · "+ids:ids;
    labelCache.set(g,display);
    return display;
  }
  const pairMatch=(p)=>[p.a.numero,p.b.numero].some(n=>norm(n)===norm(article));
  const lead = `On rapproche uniquement les articles modifiés par les mêmes lois, décrets ou ordonnances. ${bundle.extrait===false?"Archives chargées":"Extrait analysé"} : ${num(bundle.versions)} versions, ${num(bundle.actes_retenus)} textes retenus.`;
  const groupOf=article?groups.findIndex(g=>g.articles.some(a=>norm(a.numero)===norm(article))):-1;
  let index=Math.max(0,groupOf);
  let otherLimit=25;
  const inAnyGroup=new Set(groups.flatMap(g=>g.paires.map(p=>[p.a.numero,p.b.numero].sort().join("|"))));
  const linkPairs=bundle.paires.filter(p=>!inAnyGroup.has([p.a.numero,p.b.numero].sort().join("|")));
  const scope=article?`<p class="action-scope">Actes communs pour <b>${esc(article)}</b> · <a href="#groupes">Voir tous les groupes</a></p>`:"";
  const completeness = typeof bundle.actifs_retrouves==="number" ? `<p class="act-coverage"><b>${num(bundle.actifs_retrouves)} / ${num(bundle.actifs_corpus)} articles de l’instantané retrouvés dans le stock</b> · ${num(bundle.actifs_avec_acte)} numéros avec un acte identifié dans leur historique · ${num(groups.length)} groupes.</p>`:"";
  $("panel").innerHTML=h("TEXTES MODIFICATEURS","Articles touchés par les mêmes textes",lead)+scope+completeness+`
    ${bundle.extrait===false?"":'<p class="callout">Cette vue ne couvre pas encore tout le code. Les liens ci-dessous sont vérifiés dans les données chargées.</p>'}
    ${groups.length>1?`<div class="controls group-controls"><label>Rechercher un groupe ou un article<input type="search" id="group-search" placeholder="Par ex. L. 134-25"></label>
      <label class="group-choice">Groupe à afficher<select id="group-choice"></select></label></div><p id="group-count" class="micro" aria-live="polite"></p>`:""}
    <div id="act-group"></div>
    ${linkPairs.length?`<details class="card"${article&&linkPairs.some(pairMatch)?" open":""}><summary>${num(linkPairs.length)} liens ne formant pas un groupe</summary>
      <div class="body" id="other-pairs"></div><button id="other-more" class="more" type="button">Afficher 25 autres liens</button></details>`:""}
    <details class="card act-method"><summary>Comment les groupes sont calculés</summary>
      <p>Pour relier deux articles, il faut au moins ${num(bundle.minimum)} textes sources en commun, représentant au moins ${num(Math.round(bundle.jaccard_min*100))} % de leurs textes modificateurs retenus. Dans un groupe, chaque paire doit passer ce test.</p>
      <p>Les ${num(bundle.actes_ecartes_taille.length)} textes qui touchent plus de ${num(bundle.plafond)} articles sont écartés du regroupement : les grandes réformes ne suffisent pas à créer un lien entre tous les articles concernés. Un lien absent ne veut pas dire qu’aucun texte n’existe.</p>
      ${bundle.source?`<p>${href(bundle.source,"Stock LEGI de la DILA")}</p>`:""}</details></div>`;
  function drawOther(){
    if(!$("other-pairs"))return;
    const input=norm($("group-search")?.value||"");
    const filtered=linkPairs.filter(p=>!input||[p.a.numero,p.b.numero].some(n=>norm(n).includes(input)))
      .sort((a,b)=>Number(pairMatch(b))-Number(pairMatch(a)));
    $("other-pairs").innerHTML=filtered.slice(0,otherLimit).map(p=>`<p><b>${esc(p.a.numero)} / ${esc(p.b.numero)}</b> · ${p.actes_communs}/${p.actes_union} actes communs. ${p.sources.map(s=>href(s.url,actTitle(s))).join(" · ")}</p>`).join("")||"<p>Aucun lien isolé pour cette recherche.</p>";
    $("other-more").hidden=filtered.length<=otherLimit;
  }
  function draw(){
    const g=groups[index];
    if(!g){$("act-group").innerHTML="<p>Aucun groupe dans cette sélection.</p>";return;}
    const labels=labelsFor(g), pairId=(a,b)=>[a,b].sort().join("|");
    const indexes=new Map(g.paires.map((p,i)=>[pairId(p.a.numero,p.b.numero),i]));
    const matrix = labels.map(a=>`<tr><th scope="row">${esc(a)}</th>${labels.map(b=>{
      if(a===b)return '<td class="diag">—</td>';
      const i=indexes.get(pairId(a,b)),p=g.paires[i];
      return `<td><button data-pair="${i}" style="background:hsl(151 25% ${97-28*p.jaccard}%)" aria-pressed="false" aria-label="${esc(a+" et "+b+" : "+p.actes_communs+" textes communs sur "+p.actes_union)}">${p.actes_communs}/${p.actes_union}</button></td>`;
    }).join("")}</tr>`).join("");
    $("act-group").innerHTML=`<div class="group-grid">
      <section class="card"><p class="eyebrow">${labels.length} ARTICLES</p><h3>${esc(label(g))}</h3>
        <div class="scroll"><table aria-label="Matrice des textes modificateurs communs">
        <thead><tr><th>Article</th>${labels.map(x=>'<th scope="col">'+esc(x)+'</th>').join("")}</tr></thead>
        <tbody>${matrix}</tbody></table></div>
        <p class="micro">Choisis une case pour voir les textes. 5/10 signifie que 5 des 10 textes relevés ont modifié les deux articles.</p>
      </section>
      <section class="card pitch" id="pair-detail" aria-live="polite"></section></div>
      <p class="micro">Un groupe indique quels articles lire ensemble, pas lesquels fusionner.</p>`;
    function select(i){
      const p=g.paires[i];
      if(!p)return;
      document.querySelectorAll("[data-pair]").forEach(b=>b.setAttribute("aria-pressed",String(+b.dataset.pair===i)));
      $("pair-detail").innerHTML=`<p class="eyebrow">TEXTES SOURCES</p><h3>${esc(p.a.numero)} × ${esc(p.b.numero)}</h3>
        <p><b>${p.actes_communs} textes communs</b> sur ${p.actes_union} au total.</p>
        <ol class="act-list">${p.sources.map(s=>`<li>${href(s.url,actTitle(s))}</li>`).join("")}</ol>
        <p class="micro">Dates de signature des textes sources.</p>`;
    }
    document.querySelectorAll("[data-pair]").forEach(b=>b.addEventListener("click",()=>select(+b.dataset.pair)));
    select(Math.max(0,g.paires.findIndex(pairMatch)));
  }
  if($("group-choice")){
    function options(){
      const q=norm($("group-search").value);
      const found=groups.map((g,i)=>({g,i})).filter(({g})=>!q||norm(label(g)).includes(q)||labelsFor(g).some(n=>norm(n).includes(q)));
      $("group-count").textContent=`${num(found.length)} groupe${found.length===1?"":"s"}`;
      $("group-choice").innerHTML=found.map(({g,i})=>`<option value="${i}">${esc(label(g))} · ${num(g.articles.length)} articles</option>`).join("");
      if(!found.some(x=>x.i===index))index=found[0]?.i??-1;
      $("group-choice").disabled=!found.length;
      $("group-choice").value=String(index);
      otherLimit=25;drawOther();draw();
    }
    $("group-choice").onchange=e=>{index=+e.target.value;draw();};
    $("group-search").oninput=options;
    options();
  }else{draw();drawOther();}
  if($("other-more"))$("other-more").onclick=()=>{otherLimit+=25;drawOther();};

}

function listFilter(items, getText, getCategory, render, categories, initial="") {
  $("query").value=initial;
  $("filter").insertAdjacentHTML("beforeend",categories.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join(""));
  let limit = 20;
  const draw = () => {
    const s = norm($("query").value), category = $("filter").value;
    const matches=items.filter(x=>(!s||norm(getText(x)).includes(s))&&(!category||getCategory(x)===category));
    $("count").textContent=`${num(Math.min(limit,matches.length))} affichés / ${num(matches.length)} résultats`;
    $("cards").innerHTML=matches.slice(0,limit).map(render).join("") || '<p class="card">Aucun résultat avec ces filtres.</p>';
    $("more").hidden=matches.length<=limit;
  };
  for (const id of ["query","filter"]){$(id).addEventListener(id==="query"?"input":"change",()=>{limit=20;draw();});}
  $("more").addEventListener("click",()=>{limit+=20;draw();});
  draw();
}
const searchUI = (label) => `<div class="controls"><label class="search">${label}<input type="search" id="query" placeholder="Ex. L. 134-25" autocomplete="off"></label>
  <label>Catégorie<select id="filter"><option value="">Toutes</option></select></label></div>
  <p id="count" aria-live="polite" class="micro"></p><div class="cards" id="cards"></div><button id="more" class="more" type="button">Afficher 20 résultats de plus</button>`;

function lifecycleChecks(article){
  const stages = D.lifecycle.renvois.filter(r=>!article||norm(r.article)===norm(article)).map(r=>{
    const d=r.ecart_source?.echeance_documentee;
    return `<section class="card"><p>${tag(d?"Source à vérifier":"Renvoi à relire",!!d)}</p>
      <h3>${href(r.source,r.article)} → ${href(r.apres.targets[0],r.cible)}</h3>
      <p>${d?`La cible est indiquée comme abrogée. Le texte source reste marqué en vigueur dans l’export, mais son échéance est documentée au ${date(d.date)}.`
       : "La cible est indiquée comme abrogée. Le renvoi reste dans les pistes à relire séparément, sans modification automatique."}</p>
      ${d?`<p class="micro">${d.sources.map((s,i)=>href(s,"Pièce "+(i+1))).join(" · ")}</p>`:""}</section>`;
  }).join("");
  if(!stages)return "";
  return `<details class="card lifecycle-review"><summary>Vérifier des renvois après une échéance</summary>
    <p class="micro">Comparaison du ${date(D.lifecycle.avant)} au ${date(D.lifecycle.apres)}. Aucun retrait proposé ici.</p>
    <div class="need">${stages}</div></details>`;
}

function renderHistory(){
  $("panel").innerHTML = h("02 / VERSIONS", "Ce qui a changé", `Du ${date(history.avant)} au ${date(history.apres)} · comparaison des articles applicables dans l’export.`) + `
    <div class="inline-list">${Object.entries(history.synthese).map(([k,v])=>'<span class="chip">'+num(v)+' '+esc(k)+'</span>').join("")}</div>
    <p class="micro">Disparition dans l’export ne veut pas forcément dire abrogation. Les extraits de diff sont abrégés.</p>
    ${searchUI("Rechercher un article modifié")}</div>`;
  listFilter(history.articles, x=>x.numero, x=>x.type, x=>`
    <details class="card"><summary>${esc(x.numero)} · ${esc(x.type)}</summary><div class="body"><p>
    ${x.avant?href(x.avant,"Version avant"):""} ${x.avant&&x.apres?" · ":""} ${x.apres?href(x.apres,"Version après"):""}</p>
    ${x.diff.length?`<ul class="changes">${x.diff.map(t=>`<li class="${t.startsWith("-")?"removed":""}">${esc(t)}</li>`).join("")}</ul>`:""}
    ${x.candidats.length?`<p class="micro">Versions candidates : ${x.candidats.map(id=>href("https://www.legifrance.gouv.fr/codes/article_lc/"+id,id)).join(" · ")}</p>`:""}
    </div></details>`,Object.keys(history.synthese));
}

function reformComparison(r) {
  if (!r.comparaison) return "";
  return `<details class="card reform-compare">
    <summary>Comparer les effets des propositions</summary>
    <div class="reform-comparison-grid">
      ${r.comparaison.map(c=>`<section class="reform-criterion">
        <h4>${esc(c.critere)}</h4><dl>
          <div class="reform-baseline"><dt>Droit de départ</dt><dd>${esc(c.actuel)}</dd></div>
          ${r.variantes.map(v=>`<div${v.niveau===r.variantes.at(-1).niveau?' class="reform-max"':''}>
            <dt>${esc(v.nom_court)}</dt><dd>${esc(c.scenarios[v.id])}</dd></div>`).join("")}
        </dl></section>`).join("")}
    </div>
  </details>`;
}

function renderReforms(article, dossier, r, auto=false) {
  if (!r) return "";
  const variants = r.variantes.filter(v=>!article||v.editions.some(e=>norm(e.numero)===norm(article)));
  if (!variants.length&&!auto) return "";
  return `<section class="reform-zone" aria-label="Projets de refonte">
    <p class="eyebrow">${auto?"GÉNÉRATION AUTOMATIQUE":"EXEMPLE RÉDIGÉ"}</p>
    <h3>${esc(r.titre)}</h3>
    <p class="label">${auto?`${num(r.articles_parcourus)} articles en vigueur parcourus · ${num(r.groupes_detectes)} groupes détectés · ${num(r.variantes.length)} projets après contrôle des renvois.`:
      `Variantes rédigées et simulées séparément sur le code du ${date(r.date)}.`}</p>
    ${auto&&!variants.length?`<p>${article?"Aucune proposition générée présentée pour cet article.":"Le moteur ne propose rien sur ce corpus avec ses règles actuelles. Cela ne veut pas dire que le code n’a rien à simplifier."}</p>`:""}
    ${auto?`<p class="micro">Le moteur regroupe des alinéas d’amende identiques en fin d’article, dans une même section. Il écarte les cas où déplacer la phrase risquerait de changer le sens de ce qui suit. Les projets ne se cumulent pas.</p>`:""}
    ${!article?reformComparison(r):""}
    ${variants.map(v=>`<details class="card reform-card" id="reform-${esc(v.id)}"${dossier===v.id||article?" open":""}>
      <summary><span>${tag(v.type)} <span class="reform-type">${num(v.editions.length)} articles touchés</span></span>
        <strong>${esc(v.titre)}</strong></summary>
      <div class="reform-content">
        <p>${esc(v.idee)}</p>
        ${v.preuve?`<p class="excerpt">${esc(v.preuve)}</p><p class="micro">${esc(v.section)}</p>`:""}
        <dl class="reform-effect"><div><dt>Ce qui change</dt><dd>${esc(v.change)}</dd></div>
        <div><dt>Ce que le projet conserve</dt><dd>${esc(v.garde)}</dd></div></dl>
        ${v.cas.length?`<h4>Sur des cas concrets</h4>
        <div class="reform-cases">${v.cas.map(([s,b,a])=>`<div><b>${esc(s)}</b><span><small>Avant</small>${esc(b)}</span><span><small>Projet</small>${esc(a)}</span></div>`).join("")}</div>`:""}
        <h4>Texte des articles avant / après</h4>
        <div class="reform-edits">${v.editions.map(e=>`<details class="card">
          <summary>${esc(e.numero)} · ${e.operation==="abroger"?"Abroger":"Réécrire"}</summary>
          <div class="side body"><div><b>Avant · ${href(e.url,"Légifrance")}</b><p>${esc(e.avant)}</p></div>
          <div><b>Projet</b><p>${e.apres?esc(e.apres):"Article abrogé dans ce scénario. Vérifier les renvois dans les autres textes."}</p></div></div>
        </details>`).join("")}</div>
        <h4>Ce que LexDiff a vérifié</h4>
        <p>${v.bilan.alertes.length
          ? `${num(v.bilan.alertes.length)} nouveau(x) renvoi(s) non résolu(s) ou dont la résolution s’est dégradée.`
          : "Aucun nouveau renvoi non résolu détecté par le contrôle automatique dans ce code."}</p>
        ${v.bilan.alertes.length?`<ul>${v.bilan.alertes.map(x=>`<li>${href(x.source,x.article)} → ${esc(x.renvoi)} : ${esc(x.statut)}</li>`).join("")}</ul>`:""}
        ${v.bilan.entrants.length?`<details class="dependency-list"><summary>Articles inchangés qui renvoient à un article touché</summary>
          <ul>${v.bilan.entrants.map(x=>`<li>${href(x.source,x.article)} → ${href(x.cibles[0],x.renvoi)}</li>`).join("")}</ul></details>`:""}
        <p class="micro">Contrôle limité aux renvois numérotés reconnus dans ce corpus (bornes de plages seulement). Il ne prouve pas l’équivalence juridique.</p>
        <h4>À vérifier avant d’aller plus loin</h4>
        <ul>${v.verifications.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>
        ${v.sources.length?`<p class="micro">Autres sources : ${v.sources.map(s=>href(s.url,s.nom)).join(" · ")}</p>`:""}
      </div>
    </details>`).join("")}
  </section>`;
}

function regimeScenario(v, title, abrogation=false) {
  const b=v.bilan;
  const blockers=b.alertes.length;
  const count=blockers?new Set(b.alertes.map(x=>x.source)).size:0;
  const changeBadge=blockers
    ?tag(`${num(count)} article${count===1?"":"s"} à coordonner`,true)
    :tag("Aucun nouveau renvoi non résolu détecté");
  return `<section class="scenario" aria-label="${esc(title)}">
    <h4>${esc(title)}</h4><p>${esc(v.strategie)}.</p>
    <p>${changeBadge}</p>
    ${abrogation?`<p class="micro">${blockers?"Abrogation brute, pas un texte prêt à adopter. Les articles dépendants sont conservés pour montrer ce qu’il reste à traiter.":"Simulation de suppression, pas une recommandation. Les autres codes, arrêtés et effets de fond restent à vérifier."}</p>`:""}
    <p class="scenario-changes">${v.editions.map(e=>`${href(e.url,e.numero)} · ${e.operation==="abroger"?"abrogé":"réécrit"}`).join("<br>")}</p>
    ${blockers?`<details class="scenario-alerts"><summary>Voir les renvois à traiter</summary>
      <ul>${b.alertes.map(x=>`<li>${href(x.source,x.article)} → ${esc(x.renvoi)} : ${x.statut==="abrogé"?"cible supprimée":esc(x.statut)}</li>`).join("")}</ul></details>`:""}
    <details class="scenario-diff"><summary>Voir le projet d’article</summary>
      ${v.editions.map(e=>`<details class="card"><summary>${esc(e.numero)} · ${esc(e.operation)}</summary>
      <div class="side body"><div><b>Texte source</b><p>${esc(e.avant)}</p></div><div><b>Projet</b>
      <p>${e.apres?esc(e.apres):"Article abrogé dans ce scénario."}</p></div></div></details>`).join("")}
    </details>
  </section>`;
}

function renderRegimes(article, selected) {
  const data=D.regimes;
  if (!data) return "";
  const visible=data.blocs.filter(b=>!article||norm(b.article)===norm(article)||
    b.liens.some(x=>norm(x.source)===norm(article)));
  if (!visible.length&&article) return "";
  return `<section class="regime-zone" aria-label="Règles liées">
    <p class="eyebrow">RÈGLES LIÉES · DÉTECTION AUTOMATIQUE</p>
    <h3>Clarifier ou supprimer la règle ?</h3>
    <p class="label">${num(data.articles_parcourus)} articles parcourus · ${num(data.total)} blocs repérés${data.total>data.blocs.length?` · ${num(data.blocs.length)} affichés`:""}. La détection suit les renvois explicites entre l’article de départ, ses exceptions ou ses sanctions.</p>
    ${visible.length?"":'<p>Aucun bloc de ce type détecté dans le corpus.</p>'}
    ${visible.map((b,i)=>`<details class="card regime-card" id="bloc-${esc(b.article)}"${selected===b.article||article||(!selected&&i===0)?" open":""}>
      <summary><strong>${esc(b.article)}</strong> · ${esc(b.section.split(" - ").at(-1)||"Article de départ")}
        <span class="micro"> · ${num(b.liens.length)} lien${b.liens.length===1?"":"s"} repéré${b.liens.length===1?"":"s"}</span></summary>
      <div class="regime-content">
        <p>Article de départ : ${href(b.url,b.article)}</p>
        <div class="regime-evidence" aria-label="Textes qui forment le bloc">${b.liens.map(x=>`<details>
          <summary>${tag(x.role)} ${href(x.url,x.source)}${x.source!==b.article?` → ${esc(b.article)}`:""}</summary>
          <p>${esc(x.preuve)}</p></details>`).join("")}</div>
        <div class="scenario-grid">${regimeScenario(b.clarification,"Conserver et clarifier")}${regimeScenario(b.suppression,"Supprimer la règle",true)}</div>
        <p class="micro">Contrôle des renvois numérotés dans ce code seulement. Une absence d’alerte n’établit pas l’équivalence d’une rédaction ni la faisabilité d’une abrogation.</p>
      </div>
    </details>`).join("")}
  </section>`;
}

/* ATELIER */
function renderReview(article="",dossier="",bloc=""){
  if(D.atelier)return renderAtelier(article,dossier,bloc);
  const p=D.proposition;
  const showProposal=p&&(!article||norm(article)===norm(p.article));
  const scope=article?`<p class="action-scope">Revue de <b>${esc(article)}</b> · <a href="#actions">Afficher toutes les pistes</a></p>`:"";
  $("panel").innerHTML = h("REVUE DU CODE", "Que pourrait-on améliorer ?", "Ces pistes servent à préparer une revue. LexDiff ne change aucun texte.") + scope + `
    ${renderRegimes(article,bloc)}
    ${renderReforms(article,dossier,D.propositions_auto,true)}
    ${renderReforms(article,dossier,D.reformes)}
    ${showProposal?`<section class="card pitch action-proposal">
      <p class="eyebrow">RETOUCHE SIMULÉE</p>
      <h3>Retirer un renvoi obsolète dans ${href(p.url,p.article)}</h3>
      <p>La simulation retire ${p.retire.map(esc).join(", ")} sans ajouter de renvoi. La proposition reste à valider.</p>
      <details><summary>Voir le texte avant / après</summary>
      <div class="side body"><div><b>Texte source</b><p>${esc(p.retouche.avant)}</p></div><div><b>Retouche proposée</b><p>${esc(p.retouche.apres)}</p></div></div>
      <p class="micro">${p.a_verifier.map(esc).join(" ")}</p></details>
    </section>`:""}
    ${D.lifecycle?lifecycleChecks(article):""}
    ${D.revue?`<section class="action-review">
      <p class="eyebrow">À VÉRIFIER</p><h3>Comparer des dispositions proches</h3>
      <p class="label">Deux textes semblables peuvent viser des publics ou des territoires différents. Ce n’est pas une recommandation de fusion.</p>
      ${searchUI("Chercher un article à relire")}
    </section>`:""}</div>`;
  if(!D.revue)return;
  listFilter(D.revue.pistes,x=>[x.a.numero,x.b.numero,x.a.extrait,x.b.extrait].join(" "),x=>x.categorie,
    x=>`<details class="card"><summary>${esc(x.a.numero)} / ${esc(x.b.numero)} · ${esc(x.categorie)}</summary>
      <div class="body"><p>${tag(x.priorite+" priorité")}</p>
        <p>${x.motifs.map(esc).join(" ")}</p>
        ${x.alertes_perimetre.length?"<p class='callout'>"+esc(x.alertes_perimetre.join(" · "))+"</p>":""}
        <div class="side">${[x.a,x.b].map(a=>`<div>${href(a.url,a.numero)}<p>${esc(a.extrait)}</p>${a.section.length?"<p class='micro'>"+esc(a.section.join(" / "))+"</p>":""}</div>`).join("")}</div>
      </div></details>`,Object.keys(D.revue.synthese),article);
}

/* CARTE */
const routes={carte:renderAtlas};
if(history)routes.historique=renderHistory;
if(history||D.reformes||D.propositions_auto)routes.actions=renderReview;
if(D.couplage)routes.groupes=renderGroups;
document.querySelectorAll("[data-view]").forEach(a=>a.hidden=!Object.hasOwn(routes,a.dataset.view));
function route(moveFocus=false){
  const [raw,query]=location.hash.slice(1).split("?",2);
  const at=raw==="revue"?"actions":raw;
  const selected=Object.hasOwn(routes,at)?at:"carte";
  const actions=selected==="actions";
  $("visual-views").hidden=actions||(!history&&!D.couplage);
  document.querySelectorAll("[data-workspace]").forEach(a=>{
    if(a.dataset.workspace===(actions?"actions":"explorer"))a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  document.querySelectorAll("[data-view]").forEach(a=>{
    if(a.dataset.view===selected)a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  const params=new URLSearchParams(query||"");
  const article=params.get("article")?.slice(0,100)||"";
  if(actions)renderReview(article,params.get("dossier"),params.get("bloc"));
  else if(selected==="groupes")renderGroups(article);
  else routes[selected]();
  if(moveFocus && Object.hasOwn(routes,at)){
    $("panel").focus({preventScroll:true});
    window.scrollTo({top:0,behavior:"instant"});
  }
  if(actions&&params.has("bloc"))$("bloc-"+params.get("bloc"))?.scrollIntoView({block:"start",behavior:"instant"});
  if(actions&&params.has("dossier")){
    $("reform-"+params.get("dossier"))?.scrollIntoView({block:"start",behavior:"instant"});
  }
}
addEventListener("hashchange",()=>route(true));
route();
