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

  const hasSubject=Boolean(query||topic);
  const searchForm=`<form id="atelier-search" class="atelier-line">
      <label for="atelier-query">Chercher un sujet ou un article</label>
      <div><input id="atelier-query" type="search" value="${esc(query)}" placeholder="Ex. repos dominical" maxlength="120" required>
      <button class="atelier-btn" type="submit">Rechercher</button></div></form>`;
  $("panel").innerHTML=`<div class="panel atelier-shell">
    ${!hasSubject&&!selectedMode?`<header class="atelier-heading"><h2>Simplifier le code</h2>
      <p class="label">Commence par trouver un sujet. Tu verras ses règles avant de choisir quoi changer.</p></header>
      <div class="atelier-start">
        <section class="atelier-start-search">${searchForm}</section>
        <section class="atelier-start-browse"><h3>Pas encore de sujet ?</h3>
          <a class="atelier-btn secondary" href="#actions?entree=pistes">Voir les sujets par taille</a></section>
      </div>`:""}
    ${selectedMode&&!picked?`<section class="atelier-discovery">
      <a class="atelier-back" href="#actions">← Retour à la recherche</a>
      <header class="atelier-heading"><h2>Choisir un sujet</h2>
      <p class="label">${num(c.sujets.length)} sujets, du plus grand au plus petit.</p></header>
      <form class="atelier-line" id="topic-filter-form" role="search">
        <label for="topic-filter">Filtrer la liste</label>
        <input id="topic-filter" type="search" placeholder="Ex. repos hebdomadaire">
      </form><div class="atelier-topic-list" id="topic-results"></div>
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
      $("topic-results").innerHTML=results.slice(0,limit).map(t=>`<a class="atelier-topic-row" href="${esc(aLink("sujet",t.id))}">
        <span><strong>${esc(t.titre)}</strong>${t.parent?`<small>${esc(t.parent)}</small>`:""}</span>
        <span class="atelier-topic-size">${num(t.nombre)} articles <span aria-hidden="true">›</span></span>
      </a>`).join("")||"<p>Aucun sujet ne correspond à ce filtre.</p>";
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
  // The dossier owns the reviewed suggestions; a lexical query can surface the
  // same packet when the focus title matches, without rewriting the search scope.
  const foldFocus=s=>Atelier.key(s);
  const pilot=(D.pistes_ia||[]).find(pack=>pack.sujet===topic?.id||
    [pack.focus,...(pack.aliases||[])].some(name=>foldFocus(name)===foldFocus(query)));
  const proposals=pilot?.pistes||[];
  const byNumero=new Map(c.articles.flatMap((a,i)=>a[4]?[[a[0],i]]:[]));
  function proposalPanel(){
    if(!proposals.length)return "";
    return `<section class="atelier-ia" aria-labelledby="atelier-ia-title">
      <h3 id="atelier-ia-title">Ce que l’IA propose</h3>
      <p class="label">${esc(pilot.focus)} · Pistes préparées à l’avance sur les textes du dossier. À vérifier avant toute réforme.</p>
      ${proposals.map((p,j)=>`<details class="card atelier-reading-details">
        <summary>${esc(p.titre)} <span class="micro">· ${esc(p.type)}</span></summary>
        <p><b>Pourquoi :</b> ${esc(p.probleme)}</p>
        <p><b>Changement proposé :</b> ${esc(p.changement)}</p>
        <p><b>À préserver :</b> ${esc(p.preserver)}</p>
        <p><b>Effet attendu :</b> ${esc(p.effet)}</p>
        <p><b>À vérifier :</b> ${esc(p.vigilance)}</p>
        <p><b>Sources :</b> ${p.sources.map(n=>byNumero.has(n)?ref(byNumero.get(n)):esc(n)).join(" · ")}</p>
        ${p.brouillon?`<details class="card"><summary>Comparer l’article avant et après</summary>
          <div class="side body"><div><b>Texte du corpus</b><p>${esc(c.articles[byNumero.get(p.brouillon.article)][3])}</p></div>
          <div><b>Brouillon IA</b><p>${esc(p.brouillon.texte)}</p></div></div></details>`:""}
        <button type="button" class="atelier-btn secondary" data-use-proposal="${j}">${p.brouillon?"Reprendre ce brouillon":"Explorer ce scénario"}</button>
      </details>`).join("")}</section>`;
  }
  if(!found.hits.length){
    subj.innerHTML=`<section class="card atelier-subject"><h2>${esc(label)}</h2><p>Aucun résultat. Essaie un terme plus court ou un numéro d’article.</p><a href="#actions">Revenir à la recherche</a></section>`;
    return;
  }
  function topicDossier(t){
    const labels=["Règle générale","Exceptions et cas particuliers","Procédure et décision","Garanties et contreparties","Sanctions et contrôle"];
    const principle=t.roles["Règle générale"]?.[0];
    const exception=t.roles["Exceptions et cas particuliers"]?.[0];
    return `<section class="topic-dossier">
      <p class="atelier-stats">${num(t.nombre)} articles du sujet <span>·</span> ${num(t.branches.length)} branches du code</p>
      <div class="atelier-reading">
        <h3>À retenir</h3>
        ${principle?`<p><b>Le principe.</b> ${esc(short(principle[1],300))} ${ref(principle[0])}</p>`:""}
        ${exception?`<p><b>Un exemple d’exception.</b> ${esc(short(exception[1],300))} ${ref(exception[0])}</p>`:""}
        ${t.questions[0]?`<p class="atelier-lead"><b>Une piste à vérifier</b> ${esc(t.questions[0])}</p>`:""}
      </div>
      <details class="card atelier-reading-details"><summary>Comparer les ${num(t.branches.length)} branches du régime</summary>
      <p class="micro">Les branches suivent le plan du code. Certaines couvrent plusieurs cas.</p>
      <div class="topic-branches">${t.branches.map(b=>`<details class="card">
        <summary>${esc(b.titre)} <span class="micro">· ${num(new Set(b.indices.map(i=>c.articles[i][0])).size)} articles</span></summary>
        ${b.acteurs?.length?`<p><b>Intervenants et instruments :</b> ${b.acteurs.map(esc).join(", ")}.</p>`:""}
        ${b.conditions?.length?`<p><b>Conditions signalées :</b> ${b.conditions.map(esc).join(", ")}.</p>`:""}
        ${b.preuves.map(([role,[i,p]])=>`<p><b>${esc(role)}</b> · ${ref(i)}<br>${esc(p)}${p.length>=400?"…":""}</p>`).join("")}
        <p class="micro">Articles : ${b.indices.map(ref).join(" · ")}</p>
      </details>`).join("")}</div></details>
      <details class="card atelier-reading-details"><summary>Lire les règles, garanties et sanctions</summary>
        <div class="atelier-summary">${labels.filter(k=>t.roles[k]).map(k=>`<div>
          <h4>${esc(k)}</h4><ul>${t.roles[k].slice(0,3).map(([i,p,section])=>`<li>${ref(i)} · ${esc(section)}<span>${esc(short(p,250))}</span></li>`).join("")}</ul>
        </div>`).join("")}</div>
        ${t.acteurs.length?`<p><b>Intervenants et instruments cités :</b> ${t.acteurs.map(([a])=>esc(a)).join(" · ")}.</p>`:""}
        ${t.conditions.length?`<p><b>Types de conditions repérées :</b> ${t.conditions.map(([a])=>esc(a)).join(" · ")}.</p>`:""}
        ${t.questions.length>1?`<ul>${t.questions.slice(1).map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`:""}
      </details>
      ${t.rattaches.length?`<details class="card atelier-reading-details"><summary>${num(t.rattaches.length)} dispositions liées hors du sujet</summary>
        <p>${t.rattaches.map(ref).join(" · ")}</p><p class="micro">Renvois explicites ; ils ne prouvent pas que chaque disposition doit être modifiée.</p></details>`:""}
    </section>`;
  }
  let shown=14;
  const hitSet=new Set(found.hits.map(x=>c.articles[x.i][0]));
  const drafts=[...(D.regimes?.blocs||[]).filter(b=>b.clarification.editions.length>1&&!b.clarification.bilan.alertes.length).map(b=>({
    ...b.clarification,titre:b.clarification.strategie
  })),...(D.propositions_auto?.variantes||[])].filter(v=>v.editions.some(e=>hitSet.has(e.numero)));

  const full=(i)=>`<details class="atelier-full"><summary>Lire le texte dans l’archive</summary><p>${esc(c.articles[i][3])}</p></details>`;
  subj.innerHTML=`<section class="atelier-subject">
    <a class="atelier-back" href="${picked?"#actions?entree=pistes":"#actions"}">← ${picked?"Tous les sujets":"Nouvelle recherche"}</a>
    <header class="atelier-subject-title"><p class="eyebrow">${esc(topic?.parent||"Sujet de recherche")}</p><h2>${esc(label)}</h2></header>
    <nav class="atelier-step-tabs" aria-label="Étapes du dossier">
      <button type="button" id="atelier-read-tab" aria-controls="atelier-read-view" aria-pressed="true">1. Comprendre</button>
      <button type="button" id="atelier-change-tab" aria-controls="atelier-change-view" aria-pressed="false">2. Préparer un changement</button>
    </nav>
    <div id="atelier-read-view">
      ${topic?topicDossier(topic):`
      <p class="atelier-stats">${num(found.total)} résultats dans le code</p>
      ${found.summary.length?`<div class="atelier-reading">
        <h3>À retenir</h3>
        ${found.summary.slice(0,3).map(([name,[x]])=>`<p><b>${esc(name)}.</b> ${esc(short(x.text,320))} ${ref(x.i)}</p>`).join("")}
      </div>
      <details class="card atelier-reading-details"><summary>Lire les autres passages repérés</summary>
        <div class="atelier-summary">${found.summary.map(([name,ps])=>`<div>
          <h4>${esc(name)}</h4><ul>${ps.map(x=>`<li>${ref(x.i)} <span>${esc(short(x.text,320))}</span></li>`).join("")}</ul>
        </div>`).join("")}</div></details>`:""}`}
      ${proposalPanel()}
      <details class="card atelier-reading-details atelier-sources"><summary>Voir les articles trouvés et les renvois</summary>
        <div id="atelier-matches"></div><button type="button" class="atelier-btn secondary" id="atelier-more">Afficher plus d’articles</button>
      </details>
      <div class="atelier-export">
        <button class="atelier-btn secondary" type="button" id="atelier-dossier-ia">Télécharger pour mon IA</button>
        <p class="micro">Joins le fichier à une conversation avec ton IA. La consigne et les textes sourcés sont déjà dedans.</p>
        <p class="micro" id="atelier-export-status" role="status"></p>
      </div>
      <button class="atelier-btn" type="button" id="atelier-continue">Préparer un changement</button>
    </div>
    <div id="atelier-change-view" hidden>
      <h3>Que veux-tu faire de ces règles ?</h3>
      <div class="atelier-nav atelier-intents" role="group" aria-label="Intention">
        <button type="button" data-intention="garder" aria-pressed="false"><strong>Simplifier le texte</strong><small>Reformuler sans changer les droits et obligations</small></button>
        <button type="button" data-intention="modifier" aria-pressed="false"><strong>Tester une modification</strong><small>Choisir les règles à modifier ou à retirer</small></button>
      </div><div id="atelier-project"></div>
    </div>
  </section>`;
  function showStage(change, focus=true){
    $("atelier-read-view").hidden=change;
    $("atelier-change-view").hidden=!change;
    $("atelier-read-tab").setAttribute("aria-pressed",String(!change));
    $("atelier-change-tab").setAttribute("aria-pressed",String(change));
    if(focus){
      const tab=$(change?"atelier-change-tab":"atelier-read-tab");
      tab.focus({preventScroll:true});
      tab.scrollIntoView({block:"start"});
    }
  }
  $("atelier-read-tab").addEventListener("click",()=>showStage(false));
  $("atelier-change-tab").addEventListener("click",()=>showStage(true));
  $("atelier-continue").addEventListener("click",()=>showStage(true));
  $("atelier-dossier-ia").addEventListener("click",()=>{
    const {text,filename,omitted}=Atelier.dossierIA(c,{code:atlas.titre,date:D.snapshot,label,sujet:topic,found});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(new Blob([text],{type:"text/plain;charset=utf-8"}));
    a.download=filename;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    $("atelier-export-status").textContent=omitted
      ? "Dossier prêt. Certaines dispositions n’ont pas été incluses pour limiter sa taille."
      : "Dossier prêt à joindre à une conversation.";
  });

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
  subj.addEventListener("click",e=>{
    const button=e.target.closest("[data-use-proposal]");
    if(!button)return;
    const proposal=proposals[Number(button.dataset.useProposal)];
    if(!proposal)return;
    if($("atelier-plan-form")&&!window.confirm("Remplacer le scénario en cours par cette piste ?"))return;
    renderIntent("modifier",proposal);
    showStage(true);
  });
  function renderIntent(mode, proposal=null){
    document.querySelectorAll("[data-intention]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.intention===mode)));
    const project=$("atelier-project");
    if(mode==="garder"){
      project.innerHTML=`<section class="card atelier-result">
        <h4>Propositions de rédaction</h4>
        <p>Ces propositions cherchent à garder les mêmes effets. Elles restent à valider juridiquement.</p>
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
      <h4>Définir ton scénario</h4>
      <p>Commence par préciser ton objectif. Aucun article n’est sélectionné à ta place.</p>
      <form id="atelier-plan-form">
        <div class="atelier-fields">
          <label>Ce que je veux préserver<textarea id="atelier-keep" rows="2" maxlength="1500" required placeholder="Droits, garanties, obligations, exceptions…"></textarea></label>
          <label>Ce que je veux changer<textarea id="atelier-change" rows="2" maxlength="1500" required placeholder="Quelle règle ou procédure doit changer ?"></textarea></label>
        </div>
        ${draftTemplates.length?`<details${oldDraft?" open":""}><summary>Voir aussi les hypothèses déjà rédigées</summary>
          ${draftTemplates.map(v=>`<details${v.id===oldDraft?.id?" open":""}><summary>${esc(v.titre)}</summary>
            ${regimeScenario({...v,strategie:v.change},"Exemple rédigé",v.editions.some(e=>e.operation==="abroger"))}</details>`).join("")}</details>`:""}
        <button type="button" id="atelier-open-articles" class="atelier-btn" aria-controls="atelier-plan-articles" aria-expanded="false">Choisir les articles</button>
        <section id="atelier-plan-articles" hidden>
        <h4>Articles à inclure dans ton scénario</h4>
        <label class="atelier-plan-filter">Filtrer les articles à traiter<input type="search" id="atelier-plan-filter" placeholder="Numéro d’article ou mot du titre" maxlength="90"></label>
        <div id="atelier-plan-choices"></div>
        <div class="atelier-plan-buttons"><button type="button" id="atelier-plan-more" class="atelier-btn secondary">Voir plus d’articles</button>
        <button type="submit" class="atelier-btn">Vérifier les renvois</button></div>
        </section>
      </form>
      <div id="atelier-plan-result" aria-live="polite"></div>
    </section>`;
    let planLimit=14;
    const suggested=(proposal?.sources||[]).filter(n=>byNumero.has(n)).map(n=>byNumero.get(n));
    const planHits=[...suggested.map(i=>({i,reason:"Source de la proposition IA"})),...found.hits.filter(x=>!suggested.includes(x.i))];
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
    $("atelier-open-articles").addEventListener("click",()=>{
      const k=$("atelier-keep"), q=$("atelier-change");
      if(!k.value.trim()||!q.value.trim()){
        const empty=!k.value.trim()?k:q;
        empty.setCustomValidity("Précise ce point avant de choisir les articles.");
        empty.reportValidity();
        return;
      }
      $("atelier-plan-articles").hidden=false;
      $("atelier-open-articles").setAttribute("aria-expanded","true");
      $("atelier-open-articles").hidden=true;
      drawChoices();
      $("atelier-plan-filter").focus();
    });
    if(proposal){
      $("atelier-keep").value=proposal.preserver;
      $("atelier-change").value=proposal.changement;
      if(proposal.brouillon){
        const i=byNumero.get(proposal.brouillon.article);
        if(i!==undefined){
          selected.set(i,"réécrire");
          edited.set(i,proposal.brouillon.texte);
        }
      }
      $("atelier-open-articles").click();
    }
    planChoices.addEventListener("change",e=>{
      if(!e.target.matches("[data-plan]"))return;
      selected.set(Number(e.target.dataset.plan),e.target.value);
      resetResult();drawChoices();
      planChoices.querySelector(`[data-plan="${Number(e.target.dataset.plan)}"]`)?.focus();
    });
    planChoices.addEventListener("input",e=>{
      if(e.target.matches("[data-edit]")){edited.set(Number(e.target.dataset.edit),e.target.value);resetResult();}
    });
    for(const id of ["atelier-keep","atelier-change"])$(id).addEventListener("input",e=>{e.target.setCustomValidity("");resetResult();});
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
  if(oldDraft&&!args.get("theme")){showStage(true,false);renderIntent(drafts.some(v=>v.id===oldDraft.id)?"garder":"modifier");}
}
