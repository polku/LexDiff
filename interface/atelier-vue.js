function renderAtelier(article="", dossier="", bloc=""){
  const c=D.atelier;
  const args=new URLSearchParams(location.hash.split("?",2)[1]||"");
  const topic=c.sujets.find(p=>p.id===args.get("sujet"));
  const picked=topic?{...topic,articles:[]}:null;
  const oldDraft=D.propositions_auto?.variantes.find(v=>v.id===dossier)||
    D.reformes?.variantes.find(v=>v.id===dossier);
  const query=(args.get("theme")||args.get("piste")||article||bloc||oldDraft?.editions[0]?.numero||"").trim().slice(0,120);
  const mode=args.get("entree")==="pistes"||picked?"pistes":"sujet";
  const articleUrl=i=>"https://www.legifrance.gouv.fr/codes/article_lc/"+c.articles[i][1];
  const ref=i=>href(articleUrl(i),c.articles[i][0]);
  const short=(x,l=270)=>x.length>l?x.slice(0,l-1).trimEnd()+"…":x;
  const aLink=(k,v)=>"#actions?"+new URLSearchParams({[k]:v});
  const path=p=>p.slice(-2).map(Atelier.sectionName).join(" / ");
  const selectedMode=mode==="pistes";

  $("panel").innerHTML=h("ATELIER DE SIMPLIFICATION","Par quoi veux-tu commencer ?",
    "LexDiff repère et explique les règles. C’est toi qui choisis ce que le projet doit préserver.")+`
    <nav class="atelier-nav" aria-label="Entrées de l’atelier">
      <a href="#actions"${!selectedMode?' aria-current="true"':""}><strong>J’ai un sujet en tête</strong><small>Rechercher un sujet ou un numéro d’article</small></a>
      <a href="#actions?entree=pistes"${selectedMode?' aria-current="true"':""}><strong>Par où commencer ?</strong><small>Voir les pistes repérées dans tout le code</small></a>
    </nav>
    ${!selectedMode?`<form id="atelier-search" class="atelier-line">
      <label for="atelier-query">Quel sujet veux-tu examiner ?</label>
      <div><input id="atelier-query" type="search" value="${esc(query)}" placeholder="Sujet ou numéro d’article" maxlength="120" required>
      <button class="atelier-btn" type="submit">Retrouver les règles</button></div></form>`:""}
    ${selectedMode&&!picked?`<section class="atelier-discovery">
      <h3>Sujets analysés dans le code</h3>
      <p class="label">${num(c.articles.length)} dispositions parcourues · ${num(c.sujets.length)} sujets cartographiés. Tri par nombre d’articles dans le périmètre, du plus grand au plus petit. Les renvois hors du sujet sont comptés à part.</p>
      <form class="atelier-line" id="topic-filter-form" role="search">
        <label for="topic-filter">Filtrer les sujets analysés</label>
        <input id="topic-filter" type="search" placeholder="Rechercher dans les sujets">
      </form><div class="atelier-topics" id="topic-results"></div>
      <button type="button" class="atelier-btn secondary" id="topic-more">Voir plus de sujets</button></section>`:""}
    <div id="atelier-subject"></div>
  </div>`;
  $("atelier-search")?.addEventListener("submit",e=>{
    e.preventDefault();
    const q=$("atelier-query").value.trim();
    if(q)location.hash=aLink("theme",q).slice(1);
  });
  if(selectedMode&&!picked){
    let limit=12;
    const field=$("topic-filter"), more=$("topic-more");
    const simplify=s=>s.normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase();
    const drawTopics=()=>{
      const q=simplify(field.value.trim()).split(/\s+/).filter(Boolean);
      const results=c.sujets.filter(p=>q.every(t=>simplify([p.titre,p.parent,...p.branches.map(b=>b.titre)].join(" ")).includes(t)));
      $("topic-results").innerHTML=results.slice(0,limit).map(t=>`<section class="card">
        <p class="micro">${esc(t.parent)}</p>
        <h4><a href="${esc(aLink("sujet",t.id))}">${esc(t.titre)}</a></h4>
        <p>${num(t.nombre)} articles · ${num(t.branches.length)} branches${t.exceptions?` · ${num(t.exceptions)} branches rattachées aux dérogations`:""}</p>
        <p>${esc(t.questions[0])}</p>
      </section>`).join("")||"<p>Aucun sujet ne correspond à ce filtre.</p>";
      more.hidden=limit>=results.length;
    };
    field.addEventListener("input",()=>{limit=12;drawTopics();});
    $("topic-filter-form").addEventListener("submit",e=>e.preventDefault());
    more.addEventListener("click",()=>{limit+=12;drawTopics();});
    drawTopics();
    return;
  }
  if(!query&&!picked)return;

  const found=Atelier.find(c,picked?"":query,picked);
  const subj=$("atelier-subject"), label=picked?picked.titre:query;
  if(!found.hits.length){
    subj.innerHTML=`<section class="card atelier-subject"><h3>${esc(label)}</h3><p>Aucun passage trouvé. Essaie un terme plus court ou un numéro d’article. Ce résultat ne prouve pas l’absence de règles.</p></section>`;
    return;
  }
  function topicDossier(t){
    const labels=["Règle générale","Exceptions et cas particuliers","Procédure et décision","Garanties et contreparties","Sanctions et contrôle"];
    return `<section class="topic-dossier">
      <p class="label">Périmètre : ${esc(t.parent||"le chapitre")} · ${num(t.nombre)} articles du sujet dans le code, ${num(t.rattaches.length)} dispositions reliées par renvoi hors de ce périmètre.</p>
      <div class="atelier-summary">${labels.filter(k=>t.roles[k]).map(k=>`<div class="card">
        <h4>${esc(k)}</h4><ul>${t.roles[k].slice(0,3).map(([i,p,section])=>`<li>${ref(i)} · ${esc(section)}<span>${esc(short(p,250))}</span></li>`).join("")}</ul>
      </div>`).join("")}</div>
      <h4>Comparer les parcours · ${num(t.branches.length)} branches</h4>
      <p class="micro">Chaque branche reprend une subdivision du code. Certaines regroupent plusieurs cas. Les étiquettes résument les formulations repérées, pas un avis juridique.</p>
      <div class="topic-branches">${t.branches.map(b=>`<details class="card">
        <summary>${esc(b.titre)} <span class="micro">· ${num(new Set(b.indices.map(i=>c.articles[i][0])).size)} articles</span></summary>
        ${b.acteurs?.length?`<p><b>Intervenants et instruments :</b> ${b.acteurs.map(esc).join(", ")}.</p>`:""}
        ${b.conditions?.length?`<p><b>Conditions signalées :</b> ${b.conditions.map(esc).join(", ")}.</p>`:""}
        ${b.preuves.map(([role,[i,p]])=>`<p><b>${esc(role)}</b> · ${ref(i)}<br>${esc(p)}${p.length>=400?"…":""}</p>`).join("")}
        <p class="micro">Articles : ${b.indices.map(ref).join(" · ")}</p>
      </details>`).join("")}</div>
      <div class="atelier-summary">
        ${t.acteurs.length?`<div class="card"><h4>Intervenants et instruments cités</h4><p>${t.acteurs.map(([a,n])=>esc(a)+" ("+num(n)+")").join(" · ")}</p></div>`:""}
        ${t.conditions.length?`<div class="card"><h4>Types de conditions repérées</h4><p>${t.conditions.map(([a,n])=>esc(a)+" ("+num(n)+")").join(" · ")}</p></div>`:""}
      </div>
      ${t.rattaches.length?`<details class="card"><summary>Dispositions reliées hors de ce sujet</summary>
        <p>${t.rattaches.map(ref).join(" · ")}</p><p class="micro">Renvois explicites dans un sens ou dans l’autre ; ils ne prouvent pas que chaque disposition doit être modifiée.</p></details>`:""}
      <div class="card topic-questions"><h4>Ce qui vaut la peine d’être comparé</h4><ul>${t.questions.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>
      <p class="micro">La diversité du régime indique où regarder. Elle ne prouve pas qu’une différence est inutile.</p></div>
    </section>`;
  }
  let shown=14;
  const hitSet=new Set(found.hits.map(x=>c.articles[x.i][0]));
  const drafts=[...(D.regimes?.blocs||[]).filter(b=>b.clarification.editions.length>1&&!b.clarification.bilan.alertes.length).map(b=>({
    ...b.clarification,titre:b.clarification.strategie
  })),...(D.propositions_auto?.variantes||[])].filter(v=>v.editions.some(e=>hitSet.has(e.numero)));

  const full=(i)=>`<details class="atelier-full"><summary>Lire le texte dans l’archive</summary><p>${esc(c.articles[i][3])}</p></details>`;
  subj.innerHTML=`<section class="atelier-subject">
    ${picked?`<p><a href="#actions?entree=pistes">← Toutes les pistes</a></p>`:""}
    <p class="eyebrow">01 · COMPRENDRE</p><h3>${esc(label)}</h3>
    ${topic?topicDossier(topic):`
    <p class="label">${num(found.total)} dispositions retenues par la recherche initiale. La carte de lecture sélectionne des passages ; elle ne garantit pas l’exhaustivité.</p>
    <div class="atelier-summary">${found.summary.map(([name,ps])=>`<div class="card">
      <h4>${esc(name)}</h4><ul>${ps.map(x=>`<li>${ref(x.i)} <span>${esc(short(x.text,320))}</span></li>`).join("")}</ul>
    </div>`).join("")}</div>`}
    <details class="card atelier-sources"><summary>Voir les articles trouvés et les renvois suivis</summary>
      <div id="atelier-matches"></div><button type="button" class="atelier-btn" id="atelier-more">Afficher plus d’articles</button>
    </details>
    <p class="eyebrow atelier-step">02 · CHOISIR CE QU’ON PRÉSERVE</p><h3>Comment veux-tu simplifier ce sujet ?</h3>
    <div class="atelier-nav atelier-intents" role="group" aria-label="Intention">
      <button type="button" data-intention="garder" aria-pressed="false"><strong>Conserver les effets</strong><small>Clarifier le texte ou regrouper des dispositions</small></button>
      <button type="button" data-intention="modifier" aria-pressed="false"><strong>Changer une règle</strong><small>Choisir ce qui peut changer ou disparaître</small></button>
    </div><div id="atelier-project"></div>
  </section>`;
  function drawHits(){
    $("atelier-matches").innerHTML=found.hits.slice(0,shown).map(hit=>{
      const row=c.articles[hit.i];
      return `<section class="atelier-match"><p>${ref(hit.i)} · ${esc(path(c.chemins[row[2]]))}</p>
        <p class="micro">${esc(hit.reason)}</p><p>${esc(short(Atelier.sample(c,hit,found.roots),330))}</p>${full(hit.i)}</section>`;
    }).join("");
    $("atelier-more").hidden=shown>=found.hits.length;
  }
  drawHits();
  $("atelier-more").addEventListener("click",()=>{shown+=14;drawHits();});

  const exportDraft=data=>{
    const a=document.createElement("a");
    const file=new Blob([JSON.stringify({code:atlas.titre,date:D.snapshot,sujet:label,...data},null,2)+"\n"],{type:"application/json"});
    a.href=URL.createObjectURL(file);a.download="LexDiff-brouillon.json";a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  function renderIntent(mode){
    document.querySelectorAll("[data-intention]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.intention===mode)));
    const project=$("atelier-project");
    if(mode==="garder"){
      project.innerHTML=`<section class="card atelier-result">
        <p class="eyebrow">03 · PROJETS DE RÉDACTION</p><h4>Mêmes effets recherchés</h4>
        <p>LexDiff ne présente ici que les regroupements qu’il sait déjà rédiger et vérifier dans le corpus. Une équivalence juridique reste à valider.</p>
        ${drafts.length?drafts.slice(0,6).map(v=>`<details class="card"><summary>${esc(v.titre)} · ${v.editions.length} articles</summary>
          ${v.editions.map(e=>`<details><summary>${href(e.url,e.numero)} · ${esc(e.operation)}</summary>
          <div class="side body"><div><b>Avant</b><p>${esc(e.avant)}</p></div><div><b>Projet</b><p>${esc(e.apres||"Disposition retirée après regroupement.")}</p></div></div></details>`).join("")}
          <p class="micro">${v.bilan?.alertes.length?"Nouveaux renvois à traiter : "+num(v.bilan.alertes.length):"Aucun nouveau renvoi non résolu détecté par le contrôle interne."}</p>
          </details>`).join(""):"<p>Aucun regroupement assez étayé pour ce sujet. La carte de lecture reste disponible.</p>"}
      </section>`;
      return;
    }
    const selected=new Map(), edited=new Map();
    const draftTemplates=D.reformes?.variantes.filter(v=>v.editions.some(e=>hitSet.has(e.numero)))||[];
    project.innerHTML=`<section class="card atelier-result">
      <p class="eyebrow">03 · SCÉNARIO À COMPOSER</p><h4>Définir ce qui change</h4>
      <p>Précise l’hypothèse, puis choisis les articles à garder, réécrire ou supprimer. Rien n’est présélectionné pour suppression.</p>
      <form id="atelier-plan-form">
        <div class="atelier-fields">
          <label>Ce que je veux préserver<textarea id="atelier-keep" rows="2" maxlength="1500" required placeholder="Droits, garanties, obligations, exceptions…"></textarea></label>
          <label>Ce que je veux changer<textarea id="atelier-change" rows="2" maxlength="1500" required placeholder="Quelle règle ou procédure doit changer ?"></textarea></label>
        </div>
        ${draftTemplates.length?`<details${oldDraft?" open":""}><summary>Voir aussi les hypothèses déjà rédigées</summary>
          ${draftTemplates.map(v=>`<details${v.id===oldDraft?.id?" open":""}><summary>${esc(v.titre)}</summary>
            ${regimeScenario({...v,strategie:v.change},"Exemple rédigé",v.editions.some(e=>e.operation==="abroger"))}</details>`).join("")}</details>`:""}
        <label class="atelier-plan-filter">Filtrer les articles à traiter<input type="search" id="atelier-plan-filter" placeholder="Numéro d’article ou mot du titre" maxlength="90"></label>
        <div id="atelier-plan-choices"></div>
        <div class="atelier-plan-buttons"><button type="button" id="atelier-plan-more" class="atelier-btn secondary">Voir plus d’articles</button>
        <button type="submit" class="atelier-btn">Vérifier mon scénario</button></div>
      </form>
      <div id="atelier-plan-result" aria-live="polite"></div>
    </section>`;
    let planLimit=14;
    const planHits=[...found.hits];
    const planChoices=$("atelier-plan-choices");
    function resetResult(){$("atelier-plan-result").innerHTML="";}
    function drawChoices(){
      const q=Atelier.key($("atelier-plan-filter").value);
      const subset=planHits.filter(hit=>!q||Atelier.key(c.articles[hit.i][0]).includes(q)||
        Atelier.key(c.chemins[c.articles[hit.i][2]].join(" ")).includes(q));
      planChoices.innerHTML=subset.slice(0,planLimit).map(hit=>{
        const i=hit.i,a=c.articles[i];
        const picked=selected.get(i)||"";
        return `<section class="atelier-plan-row"><label><span>${esc(a[0])} · ${esc(path(c.chemins[a[2]]))}</span>
          <select data-plan="${i}"${a[4]?"":" disabled"} aria-label="Traitement de ${esc(a[0])}">
            ${[["","À examiner"],["garder","Garder"],["réécrire","Réécrire"],["supprimer","Supprimer dans la simulation"]]
              .map(([k,v])=>`<option value="${k}"${picked===k?" selected":""}>${v}</option>`).join("")}</select></label>
          <p class="micro">${a[4]?esc(short(Atelier.sample(c,hit,found.roots),170)):"Plusieurs versions possibles : choix désactivé."} · ${ref(i)}</p>
          ${picked==="réécrire"?`<label class="atelier-wording">Texte proposé (modifiable)<textarea data-edit="${i}" rows="5">${esc(edited.get(i)??a[3])}</textarea></label>`:""}
        </section>`;
      }).join("")||"<p>Aucun article ne correspond à ce filtre.</p>";
      $("atelier-plan-more").hidden=planLimit>=subset.length;
    }
    drawChoices();
    planChoices.addEventListener("change",e=>{
      if(!e.target.matches("[data-plan]"))return;
      selected.set(Number(e.target.dataset.plan),e.target.value);
      resetResult();drawChoices();
      planChoices.querySelector(`[data-plan="${Number(e.target.dataset.plan)}"]`)?.focus();
    });
    planChoices.addEventListener("input",e=>{
      if(e.target.matches("[data-edit]")){edited.set(Number(e.target.dataset.edit),e.target.value);resetResult();}
    });
    $("atelier-keep").addEventListener("input",resetResult);
    $("atelier-change").addEventListener("input",resetResult);
    $("atelier-plan-filter").addEventListener("input",()=>{planLimit=14;drawChoices();});
    $("atelier-plan-more").addEventListener("click",()=>{planLimit+=14;drawChoices();});
    $("atelier-plan-form").addEventListener("submit",e=>{
      e.preventDefault();
      const keep=$("atelier-keep").value.trim(), change=$("atelier-change").value.trim();
      if(!keep||!change)return;
      const decisions=[...selected].filter(([,v])=>v);
      const removed=decisions.filter(([,v])=>v==="supprimer").map(([i])=>i);
      const affected=Atelier.impact(c,removed);
      const dedicated=new Map();
      for(const i of removed){
        const b=D.regimes?.blocs.find(x=>x.article===c.articles[i][0]);
        for(const n of b?.dispositions_dediees||[]){
          const j=c.articles.findIndex(a=>a[0]===n&&a[4]);
          if(j>=0&&!removed.includes(j)&&!selected.get(j))dedicated.set(j,i);
        }
      }
      const outgoing=new Set(c.renvois.filter(([a,b])=>removed.includes(a)&&!removed.includes(b)).map(([,b])=>b));
      const notWritten=decisions.filter(([i,v])=>v==="réécrire"&&(!edited.get(i)?.trim()||edited.get(i).trim()===c.articles[i][3].trim())).length;
      const box=$("atelier-plan-result");
      box.innerHTML=`<section class="atelier-impact"><h4>Ce que le scénario change</h4>
        <dl><dt>À préserver</dt><dd>${esc(keep)}</dd><dt>Hypothèse</dt><dd>${esc(change)}</dd></dl>
        ${decisions.length?`<ul>${decisions.map(([i,v])=>`<li>${ref(i)} · ${esc(v)}
          ${v==="réécrire"&&edited.get(i)?.trim()&&edited.get(i).trim()!==c.articles[i][3].trim()?`<details><summary>Voir l’avant / après</summary><div class="side body"><div><b>Avant</b><p>${esc(c.articles[i][3])}</p></div><div><b>Brouillon</b><p>${esc(edited.get(i))}</p></div></div></details>`:""}
          </li>`).join("")}</ul>`:"<p>Aucun article n’est encore choisi. Commence par les passages sourcés ci-dessus.</p>"}
        ${notWritten?`<p>${num(notWritten)} réécriture(s) restent à rédiger.</p>`:""}
        ${affected.length?`<h4>${num(affected.length)} articles conservés renvoient à une disposition retirée</h4>
          <ul>${affected.map(([i,links])=>`<li>${ref(i)} → ${links.map(x=>ref(x.i)+(x.range?" (borne de plage)":"")).join(", ")} · à vérifier</li>`).join("")}</ul>`:
          removed.length?"<p>Aucun renvoi entrant explicite n’a été trouvé pour cette sélection.</p>":""}
        ${dedicated.size?`<h4>Dispositions qui visent spécifiquement la règle retirée</h4>
          <p>LexDiff n’a trouvé qu’un article cible pour ces dispositions. Leur retrait peut s’envisager, sans être automatique.</p>
          <ul>${[...dedicated].map(([i,k])=>`<li>${ref(i)} vise ${ref(k)}. <button class="atelier-btn secondary" type="button" data-include="${i}">Ajouter au scénario de suppression</button></li>`).join("")}</ul>`:""}
        ${outgoing.size?`<p>Textes cités par les dispositions retirées, non retirés automatiquement : ${[...outgoing].slice(0,16).map(ref).join(", ")}${outgoing.size>16?` et ${num(outgoing.size-16)} autres`:""}.</p>`:""}
        <p class="micro">LexDiff contrôle ici les renvois explicites vers les articles retirés. Il ne valide pas les nouvelles formulations, les effets implicites ou les références hors de ce code.</p>
        ${decisions.length?'<button type="button" id="atelier-export" class="atelier-btn secondary">Télécharger le brouillon</button>':""}
      </section>`;
      box.querySelectorAll("[data-include]").forEach(b=>b.addEventListener("click",()=>{
        const i=Number(b.dataset.include);
        const j=planHits.findIndex(x=>x.i===i);
        if(j>=0)planHits.splice(j,1);
        planHits.unshift({i,reason:"Dépendance dédiée"});
        selected.set(i,"supprimer");
        $("atelier-plan-filter").value="";
        drawChoices();
        $("atelier-plan-form").requestSubmit();
      }));
      $("atelier-export")?.addEventListener("click",()=>exportDraft({
        a_preserver:keep,hypothese:change,
        articles:decisions.map(([i,operation])=>({
          numero:c.articles[i][0],id:c.articles[i][1],source:articleUrl(i),operation,
          avant:c.articles[i][3],apres:operation==="supprimer"?null:operation==="réécrire"?edited.get(i)??null:c.articles[i][3]
        })),
        renvois_a_verifier:affected.map(([i,links])=>({source:articleUrl(i),cibles:links.map(x=>articleUrl(x.i))}))
      }));
    });
  }
  document.querySelectorAll("[data-intention]").forEach(b=>b.addEventListener("click",()=>renderIntent(b.dataset.intention)));
  if(oldDraft&&!args.get("theme"))renderIntent(drafts.some(v=>v.id===oldDraft.id)?"garder":"modifier");
}
