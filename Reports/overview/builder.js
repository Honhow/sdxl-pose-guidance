'use strict';

const compareMetric = (a,b)=>(a??Infinity)-(b??Infinity) || 0;

function matchCombinations(runs, selected) {
  const choices = new Set(selected);
  const combinations = new Map();
  for (const run of runs) {
    const key = JSON.stringify([...run.modules].sort());
    if (!combinations.has(key)) combinations.set(key,[]);
    combinations.get(key).push(run);
  }
  const exact = [];
  const containing = [];
  const nearby = [];
  for (const batches of combinations.values()) {
    const ids = batches[0].modules;
    const actual = new Set(ids);
    const added = ids.filter(id=>!choices.has(id));
    const missing = selected.filter(id=>!actual.has(id));
    const distance = added.length+missing.length;
    if (!missing.length) containing.push(batches);
    if (distance===0) exact.push(...batches);
    else nearby.push({batches:[...batches].sort((a,b)=>compareMetric(a.error,b.error)),added,missing,distance});
  }
  nearby.sort((a,b)=>a.distance-b.distance || compareMetric(a.batches[0].error,b.batches[0].error));
  return {exact,containing,nearby};
}

function mountBuilder(root, data) {
  const {ui,categories,cases,media,runs,defaultModules,families} = data;
  const familyById = new Map(families.map(f=>[f.id,f]));
  const modules = new Map(categories.flatMap(c=>c.modules.map(m=>[m.id,{...m,category:c.id}])));
  const defaultCategories = new Set(defaultModules.map(id=>modules.get(id).category));
  const isGuidance = id=>!defaultCategories.has(modules.get(id).category);
  const automatic = new Set();
  const locales = {zh:'zh-CN',en:'en-GB',de:'de-DE'};
  const storageKey = 'report-hub.lang';
  const url = new URL(location.href);
  const linkedRun = runs.find(run=>run.id===url.searchParams.get('run'));
  const esc = s=>String(s).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  let saved;
  try { saved=localStorage.getItem(storageKey); } catch {}
  let lang = [url.searchParams.get('lang'),saved].find(key=>Object.hasOwn(locales,key)) ?? 'zh';
  let selected = linkedRun ? [...linkedRun.modules] : [];
  let runId = linkedRun?.id;
  let sortBy = 'error';
  let familyId = '';
  let matches;
  let caseId, seed, step, dragging;
  const opened = new Set(categories.slice(0,3).map(c=>c.id));
  const v = value=>typeof value==='string' ? value : value[lang];
  const t = key=>v(ui[key]);
  const familyTitle = f=>f.id+' · '+v(f.name);
  const reportLink = path=>path+'?lang='+lang;
  const button = (action, value, label, attrs='')=>'<button type="button" data-action="'+action+'" data-value="'+esc(value)+'" '+attrs+'>'+esc(label)+'</button>';
  const option = (value, text, active)=>'<option value="'+esc(value)+'"'+(value===active?' selected':'')+'>'+esc(text)+'</option>';
  const select = (name,label,children)=>'<label>'+esc(label)+'<select data-select="'+name+'">'+children+'</select></label>';
  const numbered = (value, signed=false)=>value==null ? t('missing') : new Intl.NumberFormat(locales[lang],{
    minimumFractionDigits:4,maximumFractionDigits:4,signDisplay:signed?'exceptZero':'auto',
  }).format(value);
  const machine = r=>r.sourceMachine && r.sourceMachine!==r.machine ? r.machine+' ('+r.sourceMachine+')' : r.machine;
  const runLabel = r=>[r.group,v(r.study),machine(r),r.batch,r.reused?t('reused'):null].filter(Boolean).join(' · ');
  const empty = ()=>'<p class="missing">'+esc(t('missing'))+'</p>';
  const noThumbnail = ()=>'<span class="run-thumb run-thumb-empty" aria-hidden="true"></span>';
  const cropStyle = ({size:[width,height],mask:[l,t,r,b]})=>{
    const w=r-l, h=b-t;
    return [`aspect-ratio:${w}/${h}`,`width:${100*width/w}%;height:${100*height/h}%;left:${-100*l/w}%;top:${-100*t/h}%`];
  };

  function showAsset(path, label, crop) {
    if (!path) return empty();
    const [outer,inner] = crop ? cropStyle(crop) : [];
    return '<a class="asset'+(crop?' crop':'')+'" href="'+esc(path)+'" target="_blank" rel="noopener"'+
      (crop?' style="'+outer+'" aria-label="'+esc(t('original'))+' · '+esc(label)+'"':'')+'><img src="'+esc(path)+'"'+
      (crop?' style="'+inner+'"':'')+' alt="'+esc(label)+'" loading="lazy" decoding="async"></a>';
  }

  function setAddress() {
    url.searchParams.set('lang',lang);
    if (runId) url.searchParams.set('run',runId);
    else url.searchParams.delete('run');
    try { history.replaceState(null,'',url); } catch {}
  }

  function shell() {
    document.documentElement.lang = locales[lang];
    document.title = t('builder');
    try { localStorage.setItem(storageKey,lang); } catch {}
    const sortOptions = [['error','finalError'],['delta','delta'],['date','experimentDate']];
    const familyOptions = option('',t('chooseFamily'),familyId)+
      families.map(f=>option(String(f.id),familyTitle(f),familyId)).join('');
    root.innerHTML = '<header><div class="wrap"><div class="toolbar"><nav><a href="'+esc(reportLink(data.hubLink))+'">'+esc(t('hub'))+
      '</a><a href="'+esc(reportLink('index.html'))+'">'+esc(t('overviewReport'))+'</a></nav><div class="languages" aria-label="'+esc(t('language'))+'">'+
      Object.keys(locales).map((key,i)=>button('language',key,['中','EN','DE'][i],'lang="'+locales[key]+'" aria-pressed="'+(key===lang)+'"')).join('')+
      '</div></div><h1>'+esc(t('builder'))+'</h1><p class="meta">'+esc(t('builderHelp'))+'</p></div></header>'+
      '<main class="wrap builder-layout"><section class="panel library" aria-labelledby="library-title"><h2 id="library-title">'+esc(t('library'))+'</h2>'+
      '<div data-library></div></section><div class="builder-main"><section class="panel" aria-labelledby="family-title">'+
      '<h2 id="family-title">'+esc(t('familySection'))+'</h2><details class="family-descriptions"><summary>'+esc(t('familyDesc'))+
      '</summary><dl>'+families.map(f=>'<dt>'+esc(familyTitle(f))+'</dt><dd>'+esc(v(f.approach))+'</dd>').join('')+
      '</dl></details><div class="filters">'+select('family',t('familyFilter'),familyOptions)+'</div><div data-family-results></div></section>'+
      '<section class="panel" aria-labelledby="pipeline-title"><div class="panel-heading">'+
      '<h2 id="pipeline-title">'+esc(t('pipeline'))+'</h2>'+button('clear','',t('clear'))+'</div><ol class="pipeline" data-pipeline></ol></section>'+
      '<div class="panel builder-results"><section aria-labelledby="exact-title"><h2 id="exact-title" tabindex="-1">'+esc(t('exact'))+
      '</h2><div data-exact></div></section><section aria-labelledby="containing-title"><div class="panel-heading">'+
      '<h2 id="containing-title">'+esc(t('containing'))+'</h2><div class="filters">'+
      select('sort',t('sortBy'),sortOptions.map(([value,key])=>option(value,t(key),sortBy)).join(''))+
      '</div></div><div data-containing></div></section><section aria-labelledby="nearby-title"><h2 id="nearby-title">'+esc(t('near'))+
      '</h2><div data-nearby></div></section></div></div></main>';
    root.querySelector('[data-library]').innerHTML = categories.map(c=>'<details class="module-category" data-category="'+esc(c.id)+'"'+
      (opened.has(c.id)?' open':'')+'><summary>'+esc(v(c.title))+'</summary>'+c.modules.map(m=>'<div class="library-module">'+
      button('add',m.id,v(m.label),'draggable="true" aria-pressed="false" title="'+esc(v(m.description))+'"')+
      '<details class="module-description"><summary aria-label="'+esc(t('description'))+' · '+esc(v(m.label))+'">ⓘ</summary><p>'+esc(v(m.description))+'</p></details></div>').join('')+
      '</details>').join('');
  }

  function pipeline() {
    for (const entry of root.querySelectorAll('[data-action="add"]')) entry.setAttribute('aria-pressed',selected.includes(entry.dataset.value));
    root.querySelector('[data-action="clear"]').disabled = selected.length===0;
    root.querySelector('[data-pipeline]').innerHTML = '<li class="base-module"><strong>'+esc(t('baseline'))+'</strong></li>'+
      selected.map((id,i)=>{
        const label = v(modules.get(id).label);
        const control = (action,key,symbol,disabled)=>button(action,id,symbol,'aria-label="'+esc(t(key)+' · '+label)+'" title="'+esc(t(key))+'"'+(disabled?' disabled':''));
        const badge = automatic.has(id) ? '<span class="default-module-label">'+esc(t('automaticDefault'))+'</span>' : '';
        return '<li data-module="'+esc(id)+'" draggable="true"><strong>'+esc(label)+'</strong>'+badge+'<div class="module-controls">'+
          control('earlier','earlier','←',i===0)+control('later','later','→',i===selected.length-1)+control('remove','remove','×',false)+'</div></li>';
      }).join('');
  }

  function updateSkeleton() {
    for (const item of root.querySelectorAll('[data-skeleton]')) {
      const set = media[item.dataset.skeleton]?.[caseId+'|'+seed];
      const skeleton = set?.skeleton;
      const frame = skeleton?.steps.includes(step) ? skeleton.pattern.replace('{index}',String(step-1).padStart(3,'0')) : null;
      item.innerHTML = showAsset(frame ?? set?.check,t('skeleton'));
    }
  }

  function exactResults() {
    const block = root.querySelector('[data-exact]');
    const {exact} = matches;
    if (!exact.length) {
      runId = undefined;
      block.innerHTML = '<p class="callout" role="status"><strong>'+esc(t('unrun'))+'</strong></p>';
      return;
    }
    const run = exact.find(r=>r.id===runId) ?? exact[0];
    runId = run.id;
    const samples = run.samples;
    const pairs = Object.keys(samples).map(key=>key.split('|'));
    const images = Object.keys(cases).filter(id=>pairs.some(([image])=>image===id));
    if (!images.includes(caseId)) caseId = images.find(id=>pairs.some(([image,s])=>image===id && samples[image+'|'+s].error!=null)) ?? images[0];
    const seeds = pairs.filter(([image])=>image===caseId).map(([,s])=>s).sort((a,b)=>Number(a)-Number(b));
    if (!seeds.includes(seed)) seed = seeds[0];
    const key = caseId+'|'+seed;
    const sample = samples[key] ?? {};
    const source = media[run.media]?.[key] ?? {};
    const baseline = media[run.baselineMedia]?.[key] ?? {};
    const crop = cases[caseId]?.crop;
    const steps = [...new Set([...(source.skeleton?.steps??[]),...(baseline.skeleton?.steps??[])])].sort((a,b)=>a-b);
    if (!steps.includes(step)) step = steps.at(-1);
    const heading = (name,content)=>'<div><h4>'+esc(name)+'</h4>'+content+'</div>';
    const value = (label, number, signed=false)=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(numbered(number,signed))+'</dd></div>';
    const metrics = (error,delta)=>'<dl class="sample-metrics">'+value(t('error'),error)+value(t('delta'),delta,true)+'</dl>';
    const pair = (label,left,right)=>'<h4 class="pair-heading">'+esc(label)+'</h4>'+left+right;
    block.innerHTML = '<div class="result-heading"><h3>'+esc(run.group+' · '+v(run.study))+'</h3><p class="meta">'+
      esc(machine(run)+' · '+run.batch+(run.reused?' · '+t('reused'):''))+'</p>'+groupDetails([run])+
      '<a href="'+esc(reportLink(run.report))+'">'+esc(t('reportLink'))+'</a></div>'+
      '<div class="filters result-filters">'+select('run',t('resultRun'),exact.map(r=>option(r.id,runLabel(r),run.id)).join(''))+
      select('case',t('image'),images.map(id=>option(id,v(cases[id].label)+' · '+id.split('/')[0].slice(4),caseId)).join('')||option('',t('missing')))+
      select('seed',t('seed'),seeds.map(s=>option(s,s,seed)).join('')||option('',t('missing')))+'</div><div class="result-pairs">'+
      heading(t('baseline')+(run.baselineMachine?' · '+run.baselineMachine:''),metrics(sample.baseline,sample.baseline==null?null:0))+
      heading(run.group+' · '+machine(run),metrics(sample.error,sample.delta))+
      pair(t('final'),showAsset(baseline.final,t('baseline'),crop),showAsset(source.final,run.group,crop))+
      pair(t('process'),showAsset(baseline.gif,t('process')+' · B0'),showAsset(source.gif,t('process')+' · '+run.group))+
      '<div class="pair-heading panel-heading"><h4>'+esc(t('skeleton'))+'</h4>'+ (steps.length ?
        select('step',t('skeletonStep'),steps.map(s=>option(s,s,step)).join('')) : '')+'</div>'+
      [run.baselineMedia,run.media].map(id=>'<div data-skeleton="'+esc(id??'')+'"></div>').join('')+'</div>';
    updateSkeleton();
  }

  function thumbnail(run) {
    const path = media[run.media]?.[run.thumbnail]?.final;
    if (!path) return noThumbnail();
    const [caseId] = run.thumbnail.split('|');
    const [outer,inner] = cropStyle(cases[caseId].crop);
    return '<span class="run-thumb crop" style="'+outer+'"><img src="'+esc(path)+'" style="'+inner+
      '" alt="" loading="lazy" decoding="async"></span>';
  }

  function groupDetails(batches) {
    const multipleGroups = batches.some(batch=>batch.group!==batches[0].group);
    const entries = new Set(batches.map(run=>(multipleGroups ? run.group+' · ' : '')+
      t('family')+' '+familyTitle(familyById.get(run.family))+' · '+t('tweaks')+' · '+v(run.tweaks)));
    return [...entries].map(text=>'<span class="run-detail">'+esc(text)+'</span>').join('');
  }

  function runRow(batches,detail,includeDelta=false) {
    const [run] = batches;
    const grouped = batches.length>1;
    const groups = [...new Set(batches.map(batch=>batch.group))].join(' / ');
    const context = [v(run.study),machine(run),run.reused?t('reused'):null,run.date].filter(Boolean).join(' · ');
    const metric = (key,value,signed)=>'<span class="run-metric"><span>'+esc(t(key))+'</span><strong>'+
      esc(numbered(value,signed))+'</strong></span>';
    const count = grouped ? '<span class="run-batch-count">'+esc(t('batchCount').replace('{count}',batches.length))+'</span>' : '';
    const content = thumbnail(run)+'<span><strong>'+esc(groups)+'</strong>'+count+
      '<span class="meta run-context">'+esc(context)+'</span>'+groupDetails(batches)+detail+'</span><span class="run-values">'+
      metric('finalError',run.error)+(includeDelta?metric('delta',run.delta,true):'')+'</span>';
    const item = '<li data-groups="'+esc(groups)+'">';
    if (!grouped) return item+'<button type="button" class="run-row" data-action="choose" data-value="'+esc(run.id)+'">'+content+'</button></li>';
    const options = option('',t('chooseBatch'), '')+batches.map(batch=>option(batch.id,runLabel(batch))).join('');
    return item+'<details class="run-group"><summary class="run-row">'+content+'</summary>'+
      '<div class="filters run-batch-picker">'+select('batch',t('resultRun'),options)+'</div></details></li>';
  }

  function familyResults() {
    const block = root.querySelector('[data-family-results]');
    if (!familyId) {
      block.innerHTML = '';
      return;
    }
    const family = familyById.get(Number(familyId));
    const groups = new Map();
    for (const run of runs) {
      if (run.family!==family.id) continue;
      if (!groups.has(run.group)) groups.set(run.group,[]);
      groups.get(run.group).push(run);
    }
    block.innerHTML = '<p class="meta">'+esc(v(family.approach))+'</p>'+
      '<ul class="run-list">'+[...groups.values()].map(batches=>runRow(batches,'',true)).join('')+'</ul>';
  }

  function containingResults() {
    const compare = (a,b)=>sortBy==='date' ? b.date.localeCompare(a.date) : compareMetric(a[sortBy],b[sortBy]);
    const sorted = matches.containing.map(batches=>[...batches].sort(compare)).sort((a,b)=>compare(a[0],b[0]));
    const tags = run=>run.modules.length ? '<span class="tags">'+run.modules.map(id=>
      '<span'+(selected.includes(id)?' class="selected-module"':'')+'>'+esc(v(modules.get(id).label))+'</span>').join('')+'</span>' : '';
    root.querySelector('[data-containing]').innerHTML = sorted.length ?
      '<ul class="run-list">'+sorted.map(batches=>runRow(batches,tags(batches[0]),true)).join('')+'</ul>' :
      '<p>'+esc(t('noContaining'))+'</p>';
  }

  function nearbyResults() {
    const {nearby} = matches;
    const names = ids=>ids.map(id=>v(modules.get(id).label)).join(' · ') || t('none');
    const row = ({batches,added,missing})=>runRow(batches,
      '<span class="run-detail">'+esc(t('added')+' · '+names(added))+'</span>'+
      '<span class="run-detail">'+esc(t('missingModules')+' · '+names(missing))+'</span>'+
      (!missing.length?'<span class="run-detail meta">'+esc(t('alsoContaining'))+'</span>':''));
    const list = entries=>'<ol class="run-list">'+entries.map(row).join('')+'</ol>';
    const block = root.querySelector('[data-nearby]');
    if (!nearby.length) {
      block.innerHTML = '<p>'+esc(t('noNear'))+'</p>';
      return;
    }
    const limit = 10;
    const extra = nearby.slice(limit);
    block.innerHTML = list(nearby.slice(0,limit))+(extra.length ?
      '<details class="more-nearby"><summary>'+esc(t('moreNearby').replace('{count}',extra.length))+'</summary>'+list(extra)+'</details>' : '');
  }

  function updateSelection() {
    if (!selected.some(isGuidance)) selected = selected.filter(id=>!automatic.has(id));
    for (const id of automatic) if (!selected.includes(id)) automatic.delete(id);
    matches = matchCombinations(runs,selected);
    pipeline();
    exactResults();
    containingResults();
    nearbyResults();
    setAddress();
  }

  function place(id, before) {
    if (id===before) return;
    const category = modules.get(id).category;
    const firstGuidance = isGuidance(id) && !selected.some(isGuidance);
    const existing = selected.findIndex(moduleId=>modules.get(moduleId).category===category);
    selected = selected.filter(moduleId=>modules.get(moduleId).category!==category);
    const target = selected.indexOf(before);
    const position = target>=0 ? target : existing>=0 && !before ? existing : selected.length;
    selected.splice(position,0,id);
    if (firstGuidance) {
      for (const defaultId of defaultModules) {
        if (selected.some(value=>modules.get(value).category===modules.get(defaultId).category)) continue;
        selected.push(defaultId);
        automatic.add(defaultId);
      }
    }
    updateSelection();
  }

  function chooseRun(id) {
    const run = runs.find(r=>r.id===id);
    selected = [...run.modules];
    automatic.clear();
    runId = run.id;
    updateSelection();
    const heading = root.querySelector('#exact-title');
    heading.focus({preventScroll:true});
    heading.scrollIntoView({block:'start'});
  }

  root.addEventListener('click', event=>{
    const target = event.target.closest('button[data-action]');
    if (!target) return;
    const {action,value} = target.dataset;
    if (action==='language') {
      lang = value;
      shell();
      familyResults();
    } else if (action==='add') {
      if (selected.includes(value)) selected = selected.filter(id=>id!==value);
      else return place(value);
    } else if (action==='clear') {
      selected = [];
    } else if (action==='remove') {
      selected = selected.filter(id=>id!==value);
    } else if (action==='choose') {
      return chooseRun(value);
    } else if (action==='earlier' || action==='later') {
      const i = selected.indexOf(value);
      const j = i+(action==='earlier'?-1:1);
      if (j<0 || j>=selected.length) return;
      [selected[i],selected[j]] = [selected[j],selected[i]];
    }
    updateSelection();
    const replacement = [...root.querySelectorAll('button[data-action]')].find(el=>el.dataset.action===action && el.dataset.value===value && !el.disabled);
    const moved = action==='earlier'||action==='later';
    const focus = replacement ?? (moved ? [...root.querySelectorAll('[data-module] button')].find(el=>el.dataset.value===value && !el.disabled) : null);
    focus?.focus({preventScroll:true});
  });

  root.addEventListener('change', event=>{
    const {value,dataset} = event.target;
    if (dataset.select==='batch') {
      if (value) chooseRun(value);
      return;
    }
    if (dataset.select==='step') {
      step = Number(value);
      updateSkeleton();
      return;
    }
    if (dataset.select==='sort') {
      sortBy = value;
      containingResults();
      return;
    }
    if (dataset.select==='family') {
      familyId = value;
      familyResults();
      return;
    }
    if (dataset.select==='run') runId = value;
    if (dataset.select==='case') caseId = value;
    if (dataset.select==='seed') seed = value;
    if (dataset.select) {
      exactResults();
      setAddress();
      root.querySelector('[data-select="'+dataset.select+'"]').focus({preventScroll:true});
    }
  });

  root.addEventListener('toggle', event=>{
    const id = event.target.dataset.category;
    if (id) event.target.open ? opened.add(id) : opened.delete(id);
  },true);

  root.addEventListener('dragstart', event=>{
    const entry = event.target.closest('[data-module],[data-action="add"]');
    if (!entry) return;
    const id = entry.dataset.module ?? entry.dataset.value;
    dragging = {id,move:!!entry.dataset.module};
    event.dataTransfer.setData('text/plain',id);
    event.dataTransfer.effectAllowed = dragging.move?'move':'copy';
  });
  root.addEventListener('dragover', event=>{
    if (!dragging || !event.target.closest('[data-pipeline]')) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = dragging.move?'move':'copy';
    root.querySelector('[data-pipeline]').classList.add('drop-active');
  });
  root.addEventListener('dragleave', event=>{
    const zone = event.target.closest('[data-pipeline]');
    if (zone && !zone.contains(event.relatedTarget)) zone.classList.remove('drop-active');
  });
  root.addEventListener('drop', event=>{
    const zone = event.target.closest('[data-pipeline]');
    if (!zone || !dragging) return;
    event.preventDefault();
    const {id,move} = dragging;
    const before = event.target.closest('[data-module]')?.dataset.module;
    dragging = undefined;
    zone.classList.remove('drop-active');
    if (move && !before) {
      selected = [...selected.filter(value=>value!==id),id];
      updateSelection();
    } else place(id,before);
  });
  root.addEventListener('dragend',()=>{
    dragging = undefined;
    root.querySelector('[data-pipeline]').classList.remove('drop-active');
  });

  root.addEventListener('error',event=>{
    const failed = event.target.closest('a.asset');
    if (failed) failed.outerHTML = empty();
    const thumb = event.target.closest('.run-thumb.crop');
    if (thumb) thumb.outerHTML = noThumbnail();
  },true);

  shell();
  familyResults();
  updateSelection();
}

const builderRoot = document.getElementById('builder-root');
if (builderRoot) mountBuilder(builderRoot,JSON.parse(document.getElementById('builder-data').textContent));
