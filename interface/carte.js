const atlasRows = atlas.articles.map(([id,path,active,events,words,preview])=>({
  id,path:atlas.chemins[path],active,events,words,preview,key:norm(id)
}));
const years = Array.from({length:+D.snapshot.slice(0,4)- +atlas.debut.slice(0,4)+1},(_,i)=>+atlas.debut.slice(0,4)+i);
const atlasState = {path:[], year:"", scope:"active", metric:"taux", selected:null, direct:false};
const labels = {m:"Texte ou section modifiés", "+":"Apparition dans l’archive", "-":"Disparition dans l’archive", v:"Version seule", "?":"Versions ambiguës"};
const amt = (n,one,many)=>num(n)+" "+(n===1?one:many);
const isChange = e=>"+-m".includes(e[1]) && e[0]!==atlas.debut;
const atYear = (d)=>!atlasState.year||d.startsWith(atlasState.year);
const changes = a=>a.events.filter(e=>isChange(e)&&atYear(e[0]));
const revisions = a=>changes(a).filter(e=>e[1]==="m").length;
const pathMatch = (a,p)=>p.every((v,i)=>a.path[i]===v);
const versionLink = (id,name)=>href("https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI"+id,name);
const actLink = ([id,day])=>href("https://www.legifrance.gouv.fr/jorf/id/"+id,day?date(day):id);
const compact = s=>s.split(":").slice(1).join(":").trim()||s;
const hot = v=>v===0?"#e6eeed":v<.18?"#fbe5be":v<.4?"#f6c580":v<.7?"#ed9a65":"#d77156";
const evidence = new Map((atlas.actes||[]).flatMap(a=>a[2].map(n=>[n,[]])));
for(const act of atlas.actes||[]) for(const n of act[2]) evidence.get(n).push(act);

function tileRect(list,x=0,y=0,w=100,h=100){
  if(list.length===1)return [{...list[0],x,y,w,h}];
  if(!list.length)return [];
  const total=list.reduce((s,v)=>s+v.size,0);
  let split=1, curr=list[0].size;
  while(split<list.length-1 && Math.abs(curr+list[split].size-total/2)<Math.abs(curr-total/2)){curr+=list[split++].size;}
  const q=curr/total, a=list.slice(0,split), b=list.slice(split);
  return w>h*1.25
    ? [...tileRect(a,x,y,w*q,h),...tileRect(b,x+w*q,y,w*(1-q),h)]
    : [...tileRect(a,x,y,w,h*q),...tileRect(b,x,y+h*q,w,h*(1-q))];
}
function related(a, candidates, mode){
  const aa = mode==="actes" ? (evidence.get(a.id)||[]).filter(s=>!atlasState.year || (s[1] && atYear(s[1]))) : changes(a).filter(e=>atlas.jours[e[0]]<=30);
  const keys = new Map(aa.map(e=>[e[0],e]));
  const rows=[];
  for(const b of candidates){
    if(a===b)continue;
    const bb=mode==="actes" ? (evidence.get(b.id)||[]).filter(s=>!atlasState.year || (s[1] && atYear(s[1]))) : changes(b).filter(e=>atlas.jours[e[0]]<=30);
    const shared=bb.filter(e=>keys.has(e[0]));
    if(shared.length<2)continue;
    const value=shared.length/(aa.length+bb.length-shared.length);
    rows.push({b, shared, value});
  }
  return rows.sort((a,b)=>b.shared.length-a.shared.length||b.value-a.value||a.b.id.localeCompare(b.b.id));
}
function clusters(rows){
  const dated=new Map(), totals=new Map(), edges=new Map();
  for(const a of rows){
    const usable=changes(a).filter(e=>atlas.jours[e[0]]<=30);
    totals.set(a.id,usable.length);
    for(const [d] of usable){
      if(!dated.has(d))dated.set(d,[]);
      dated.get(d).push(a.id);
    }
  }
  for(const ids of dated.values()){
    for(let i=0;i<ids.length;i++)for(let j=i+1;j<ids.length;j++){
      const key=ids[i]<ids[j]?ids[i]+"|"+ids[j]:ids[j]+"|"+ids[i]; edges.set(key,1+(edges.get(key)||0));
    }
  }
  const exact=(a,b)=>a<b?a+"|"+b:b+"|"+a;
  const accepted=new Map([...edges].filter(([key,n])=>{
    const [a,b]=key.split("|");
    return n>=2 && n/(totals.get(a)+totals.get(b)-n)>=.30;
  }));
  const owners=new Map(), sets=new Set();
  for(const [key] of [...accepted].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))){
    const [a,b]=key.split("|");
    if(!owners.has(a)){const g=[a];owners.set(a,g);sets.add(g);}
    if(!owners.has(b)){const g=[b];owners.set(b,g);sets.add(g);}
    const one=owners.get(a),two=owners.get(b);
    if(one===two||!one.every(x=>two.every(y=>accepted.has(exact(x,y)))))continue;
    for(const t of two){one.push(t);owners.set(t,one);}
    sets.delete(two);
  }
  return [...sets].filter(g=>g.length>1).map(g=>{
    let n=Infinity;
    g.sort();
    for(let i=0;i<g.length;i++)for(let j=i+1;j<g.length;j++)n=Math.min(n,accepted.get(exact(g[i],g[j])));
    return {g,n};
  }).sort((a,b)=>b.n-a.n||b.g.length-a.g.length||a.g[0].localeCompare(b.g[0]));
}
function graph(a, matches){
  if(!matches.length)return "";
  const top=matches.slice(0,8), cx=225, cy=120;
  const nodes=top.map((p,i)=>{
    const angle=Math.PI*2*i/top.length-Math.PI/2;
    return {...p,x:cx+Math.cos(angle)*158,y:cy+Math.sin(angle)*88};
  });
  return `<svg class="relations" viewBox="0 0 450 240" aria-label="Graphe des articles liés" role="img">
  ${nodes.map(n=>`<line x1="${cx}" y1="${cy}" x2="${n.x}" y2="${n.y}" stroke-width="${1+n.value*5}"/>`).join("")}
  ${nodes.map(n=>`<g><rect x="${n.x-46}" y="${n.y-13}" width="92" height="26" rx="8"></rect><text x="${n.x}" y="${n.y}" dominant-baseline="central" text-anchor="middle">${esc(n.b.id)}</text></g>`).join("")}
  <g class="centre"><rect x="${cx-52}" y="${cy-15}" width="104" height="30" rx="9"></rect><text x="${cx}" y="${cy}" dominant-baseline="central" text-anchor="middle">${esc(a.id)}</text></g></svg>`;
}
function renderAtlas(){
  const example = atlasRows.find(a=>a.id==="D251-7"&&a.events.length>2)||atlasRows.find(a=>a.active&&a.events.length>2);
  $("panel").innerHTML=`<div class="panel map-home">
  <div class="atlas-search">
    <label class="search">Rechercher un article<input id="atlas-q" type="search" autocomplete="off" placeholder="N° d’article, ex. ${esc(example?.id||atlasRows[0]?.id||"")}"></label>
    ${example?`<button id="atlas-example" type="button">Voir l’exemple ${esc(example.id)}</button>`:""}
  </div>
  <div id="atlas-results"></div>
  <div class="map-heading"><div><h2>Carte du code</h2><p>Choisis un bloc pour zoomer. Plus il est foncé, plus ses articles ont changé.</p></div>
    <details id="atlas-options">
      <summary>Options de la carte</summary>
      <div class="atlas-controls">
        <label>Périmètre<select id="atlas-scope"><option value="active">Articles de l’instantané</option><option value="all">Inclure les anciens articles</option></select></label>
        <label>Couleur de la carte<select id="atlas-metric"><option value="taux">Part des articles modifiés</option><option value="intensite">Nombre moyen de modifications</option></select></label>
      </div>
    </details>
  </div>
  <div class="atlas-grid">
    <section class="atlas-card">
      <div id="atlas-path" class="crumbs" aria-label="Périmètre de la carte"></div>
      <div id="atlas-map" class="treemap" aria-label="Carte interactive"></div>
      <div id="atlas-legend" class="legend"></div>
      <div id="atlas-branches"></div>
    </section>
    <section class="atlas-card atlas-right">
      <div class="period-head"><div><p class="eyebrow">CHANGEMENTS PAR ANNÉE</p><h3 id="atlas-period"></h3></div><button id="atlas-reset" type="button">Toutes</button></div>
      <div id="atlas-bars" class="year-bars" aria-label="Filtrer par année"></div>
      <p class="micro">Clique sur une année pour filtrer la carte et les classements.</p>
      <div id="atlas-rank"></div>
    </section>
  </div>
  <div id="atlas-clusters"></div>
  <div id="atlas-detail" class="atlas-detail" tabindex="-1"></div>
  <details class="card atlas-method"><summary>Comment lire ces chiffres ?</summary><p>Un changement d’état est compté à la date d’effet dans l’archive : apparition, disparition ou modification du texte ou de la section. La première date observée (${date(atlas.debut)}) sert d’état initial. La carte et le classement ne comptent que les changements de texte ou de section, pas les créations, les disparitions, les versions à texte et section identiques ni les recouvrements ambigus.</p><p>La carte classe les articles dans la section de leur dernière version ou de leur version dans l’instantané. Le couplage par dates ne retient que les paires ayant au moins deux dates d’effet communes et exclut les jours où plus de 30 articles changent dans le code. Deux modifications qui prennent effet ensemble ne proviennent pas forcément du même texte. Une disparition dans l’archive ne suffit pas à conclure à une abrogation.</p></details></div>`;
  const base=()=>atlasRows.filter(a=>atlasState.scope==="all"||a.active);
  $("atlas-scope").value=atlasState.scope; $("atlas-metric").value=atlasState.metric;
  function show(a,focus=true){
    atlasState.selected=a;
    draw();
    if(focus){$("atlas-detail").focus({preventScroll:true});$("atlas-detail").scrollIntoView({block:"start"});}
  }
  function articleButton(a,label){
    return `<button data-article="${esc(a.id)}" type="button">${esc(label||a.id)}</button>`;
  }
  function hooks(root){
    root.querySelectorAll("[data-article]").forEach(b=>b.onclick=()=>show(atlasRows.find(a=>a.id===b.dataset.article)));
  }
  function drawDetail(){
    const a=atlasState.selected;
    const el=$("atlas-detail");
    if(!a){el.innerHTML="";return;}
    const pairs = related(a,base(),"dates"), native = atlas.actes ? related(a,base(),"actes") : [];
    const mode = native.length ? "actes":"dates", matches=native.length?native:pairs;
    const recent=a.events.at(-1), ids=recent[3].length?recent[3]:recent[2];
    const diff = history?.articles.find(x=>x.numero===a.id);
    const hasAction = norm(D.proposition?.article||"")===a.key ||
      D.revue?.pistes.some(x=>x.a.numero===a.id||x.b.numero===a.id) ||
      D.lifecycle?.renvois.some(x=>x.article===a.id);
    el.innerHTML=`<section class="atlas-card article-sheet">
      <p class="eyebrow">${esc(a.path.map(compact).join(" / "))}</p><h2>${esc(a.id)}</h2>
      <p class="article-stats">${amt(revisions(a),"modification","modifications")} ${atlasState.year?"en "+atlasState.year:"depuis l’état initial"} · ${a.active?"Dans l’instantané":"Absent de l’instantané"} ${a.words?"· "+amt(a.words,"mot","mots"):""}</p>
      ${a.preview?`<p class="excerpt">${esc(a.preview)}${a.preview.length>=300?"…":""}</p>`:""}
      <p>${ids.map(id=>versionLink(id,"Lire sur Légifrance")).join(" · ")}</p>
      ${diff?`<details class="article-diff"><summary>Comparer les versions du ${date(history.avant)} et du ${date(history.apres)}</summary>${compactDiff(diff)}</details>`:""}
      ${hasAction?`<p><a class="to-actions" href="#actions?article=${encodeURIComponent(a.id)}">Voir les pistes d’action pour ${esc(a.id)}</a></p>`:""}
      <div class="article-grid">
      <div><h3>Historique de l’article</h3><ol class="version-steps">${a.events.slice().reverse().map(([d,k,b,c])=>`<li><strong>${date(d)}</strong><span>${labels[k]}${d===atlas.debut?" (état initial)":""}</span><small>${[...b.map(id=>versionLink(id,"Avant")),...c.map(id=>versionLink(id,"Après"))].join(" · ")}</small></li>`).join("")}</ol></div>
      <div><h3>${mode==="actes"?"Actes modificateurs communs":"Dates d’effet communes"}</h3>
      <p class="micro">${mode==="actes"?`Identifiants JORF dans les ${num(atlas.versions_xml)} versions XML chargées.`:"Dates observées, pas nécessairement les mêmes actes."} ${atlasState.year||"Toute la période"}.</p>
      ${graph(a,matches)}
      ${matches.length?`<div class="pair-list">${matches.slice(0,12).map(p=>`<div>${articleButton(p.b)} <span>${amt(p.shared.length,mode==="actes"?"acte commun":"date commune",mode==="actes"?"actes communs":"dates communes")} · ${num(Math.round(100*p.value))} %</span><details><summary>Voir les ${mode==="actes"?"actes":"dates"}</summary><small>${p.shared.slice().sort((x,y)=>x[0].localeCompare(y[0])).map(e=>mode==="actes"?actLink(e):date(e[0])).join(" · ")}</small></details></div>`).join("")}</div>`:"<p>Aucun autre article au seuil de deux changements communs dans cette sélection.</p>"}
      </div></div></section>`;
    hooks(el);
  }
  function drill(p){
    atlasState.path=p; atlasState.direct=false; $("atlas-q").value=""; $("atlas-results").innerHTML=""; draw();
    $("atlas-path").lastElementChild?.focus({preventScroll:true});
  }
  function draw(){
    const p=atlasState.path;
    const rows=base().filter(a=>pathMatch(a,p)&&(!atlasState.direct||a.path.length===p.length));
    const sizes=new Map();
    for(const a of rows){
      const extension = p.length===0 ? a.path.slice(0, /^LIVRE\b/i.test(a.path[1]||"")?2:1) : a.path.slice(p.length,p.length+1);
      const section=extension.length?extension.join(" / "):"Articles de cette section";
      const r=revisions(a);
      if(!sizes.has(section)){
        const part = !p.length&&extension.length===2 ? (/réglementaire/i.test(extension[0])?"Rég.":"Lég.") : "";
        sizes.set(section,{name:section,label:compact(extension.at(-1)||section),part,next:[...p,...extension],size:0,changes:0,hit:0});
      }
      const s=sizes.get(section);s.size++;s.changes+=r;s.hit+=Number(r>0);
    }
    const cells=[...sizes.values()].sort((a,b)=>b.size-a.size||a.name.localeCompare(b.name,"fr"));
    $("atlas-path").innerHTML=["Tout le code",...p].map((s,i)=>`<button data-step="${i}" type="button"${i===p.length?' aria-current="location"':""}>${esc(i===0?s:compact(s))}</button>`).join("");
    $("atlas-path").querySelectorAll("[data-step]").forEach(b=>b.onclick=()=>drill(p.slice(0,+b.dataset.step)));
    const leaf=atlasState.direct||!cells.length||cells.every(c=>c.name==="Articles de cette section");
    function cellName(c){return `${compact(c.name)} : ${amt(c.size,"article","articles")}, ${amt(c.hit,"article modifié","articles modifiés")}`;}
    const tile = (c,i,style="")=>`<button class="map-cell" data-branch="${i}" aria-label="${esc(cellName(c))}" title="${esc(cellName(c))}" style="${style}background:${hot(atlasState.metric==="taux"?c.hit/c.size:Math.min(1,c.changes/c.size/2))}"><b>${esc(c.part?c.part+" · "+c.label:c.label)}</b><small>${num(c.size)} · ${atlasState.metric==="taux"?Math.round(100*c.hit/c.size)+" %":(c.changes/c.size).toLocaleString("fr-FR",{maximumFractionDigits:2})+" modif./art."}</small></button>`;
    const list=rows.map(a=>[a,revisions(a)]).sort((a,b)=>b[1]-a[1]||a[0].id.localeCompare(b[0].id,"fr",{numeric:true}));
    if(leaf){
      $("atlas-map").classList.add("leaf");
      $("atlas-map").innerHTML=list.length?list.map(([a,r])=>`<button class="leaf-cell" data-article="${esc(a.id)}" type="button" style="background:${hot(Math.min(r/5,1))}"><b>${esc(a.id)}</b><small>${r} modification${r===1?"":"s"}</small></button>`).join(""):"<p>Aucun article dans ce périmètre.</p>";
      hooks($("atlas-map"));
    }else{
      $("atlas-map").classList.remove("leaf");
      // Keep tiny regions reachable by keyboard and on touch via the list below.
      const rect=tileRect(cells.map((c,i)=>({...c,i})),0,0,150,100);
      $("atlas-map").innerHTML=rect.map(c=>tile(c,c.i,`left:${c.x/1.5}%;top:${c.y}%;width:${c.w/1.5}%;height:${c.h}%;`)).join("");
    }
    $("atlas-branches").innerHTML=leaf?"":`<details class="branch-list"><summary>Liste des ${cells.length} sous-sections</summary><ul>${cells.map((c,i)=>`<li><button data-branch="${i}" type="button">${esc(c.part?c.part+" · "+c.label:c.label)}</button><small>${amt(c.hit,"modifié","modifiés")} sur ${num(c.size)}</small></li>`).join("")}</ul></details>`;
    document.querySelectorAll("[data-branch]").forEach(b=>b.onclick=()=>{
      const name=cells[+b.dataset.branch].name;
      if(name==="Articles de cette section"){
        atlasState.direct=true; draw(); $("atlas-path").lastElementChild?.focus({preventScroll:true});
      }else drill(cells[+b.dataset.branch].next);
    });
    $("atlas-legend").innerHTML=leaf?"<span>Plus la couleur est chaude, plus l’article a changé.</span>":`<span>${atlasState.metric==="taux"?"Part des articles modifiés : de 0 à 100 %":"Modifications par article : de 0 à 2+"}</span><span class="swatches">${[0,.12,.25,.5,.9].map(n=>`<i style="background:${hot(n)}"></i>`).join("")}</span>`;
    const totals=new Map(years.map(y=>[y,0]));
    for(const a of rows)for(const e of a.events)if(isChange(e)){const y=+e[0].slice(0,4);totals.set(y,totals.get(y)+1);}
    const max=Math.max(1,...totals.values());
    $("atlas-period").textContent=atlasState.year||"Toute la période";
    $("atlas-reset").disabled=!atlasState.year;
    $("atlas-bars").innerHTML=years.map(y=>`<button type="button" data-year="${y}" aria-pressed="${atlasState.year===String(y)}" aria-label="${y} : ${amt(totals.get(y),"changement","changements")}" title="${y} : ${num(totals.get(y))}"><i style="height:${Math.max(2,75*totals.get(y)/max)}px"></i><small>${String(y).slice(2)}</small></button>`).join("");
    $("atlas-bars").querySelectorAll("button").forEach(b=>b.onclick=()=>{
      const y=b.dataset.year;atlasState.year=atlasState.year===y?"":y;draw();
      $("atlas-bars").querySelector(`[data-year="${y}"]`)?.focus({preventScroll:true});
    });
    const leaders=list.filter(([,r])=>r).slice(0,8);
    $("atlas-rank").innerHTML=`<h3>Articles les plus remaniés</h3>${leaders.length?`<ol class="ranking">${leaders.map(([a,r])=>`<li>${articleButton(a)}<i style="width:${100*r/leaders[0][1]}%"></i><strong>${num(r)}</strong></li>`).join("")}</ol>`:"<p>Aucun changement compté dans cette sélection.</p>"}`;
    hooks($("atlas-rank"));
    const blocks=clusters(rows);
    $("atlas-clusters").innerHTML=`<section class="atlas-card cluster-box"><div class="period-head"><div><p class="eyebrow">CO-CHANGEMENTS</p><h3>Groupes d’articles qui évoluent ensemble</h3></div><b>${amt(blocks.length,"groupe","groupes")}</b></div>
      <p class="micro">Chaque paire du groupe partage au moins deux dates d’effet et 30 % de ses dates retenues. Ce ne sont pas forcément les mêmes textes modificateurs.</p>
      ${blocks.length?`<div class="cluster-list">${blocks.slice(0,8).map(block=>`<div><small>Au moins ${amt(block.n,"date commune par paire","dates communes par paire")}</small><div>${block.g.map(id=>articleButton({id})).join("")}</div></div>`).join("")}</div>${blocks.length>8?`<details class="branch-list"><summary>Afficher les ${blocks.length-8} autres groupes</summary><div class="cluster-list">${blocks.slice(8).map(block=>`<div><small>Au moins ${amt(block.n,"date commune par paire","dates communes par paire")}</small><div>${block.g.map(id=>articleButton({id})).join("")}</div></div>`).join("")}</div></details>`:""}`:"<p>Aucun groupe à ce seuil dans la sélection actuelle.</p>"}</section>`;
    hooks($("atlas-clusters"));
    drawDetail();
  }
  $("atlas-reset").onclick=()=>{atlasState.year="";draw();};
  $("atlas-metric").onchange=e=>{atlasState.metric=e.target.value;draw();};
  $("atlas-scope").onchange=e=>{atlasState.scope=e.target.value;atlasState.path=[];atlasState.direct=false;atlasState.selected=null;draw();};
  if(example) $("atlas-example").onclick=()=>show(example);
  $("atlas-q").oninput=e=>{
    const term=norm(e.target.value);
    const choices=term?atlasRows.filter(a=>a.key.includes(term)).sort((a,b)=>Number(b.key===term)-Number(a.key===term)||b.active-a.active||a.id.length-b.id.length).slice(0,12):[];
    $("atlas-results").innerHTML=term?`<div class="search-results">${choices.length?choices.map(a=>articleButton(a)).join(""):"Aucun numéro ne correspond."}</div>`:"";
    hooks($("atlas-results"));
  };
  $("atlas-q").onkeydown=e=>{if(e.key==="Enter")$("atlas-results").querySelector("button")?.click();};
  draw();
}
