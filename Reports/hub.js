'use strict';
(() => {
 const $=id=>document.getElementById(id),I=window.I18N,t=I.t,v=I.value,R=window.REPORT_REGISTRY,C=window.ReportComparison;
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let selected=new Set(),filter='',demo=false,sortMetric=null,ascending=true;
 const n=(x,digits)=>x==null?'—':Number(x).toLocaleString(I.lang,{minimumFractionDigits:digits??0,maximumFractionDigits:digits??5});
 const referenceCell=(reports,metric)=>C.references(reports,metric).map(r=>esc(v(r.source))+': '+(Array.isArray(r.value)?r.value.map(x=>n(x)).join('–'):n(r.value))).join('<br>')||'—';
 const sampleCount=r=>r.cohort ? esc(v(r.cohort)) : t('trajectories')+': n='+r.groups.reduce((s,g)=>s+g.n,0);
 function cards(){
  const q=filter.trim().toLocaleLowerCase();const rows=R.reports.filter(r=>[r.id,r.experiment,r.batch,...Object.values(r.title),...Object.values(r.question),...Object.values(r.conclusion)].join(' ').toLocaleLowerCase().includes(q));
  $('cards').innerHTML=rows.map(r=>'<article class="report-card"><div class="section-head"><time>'+esc(r.date)+'</time><span class="tag">'+t(r.status)+'</span></div><h3><a href="'+esc(I.link(r.url))+'">'+esc(v(r.title))+'</a></h3><p>'+esc(v(r.question))+'</p><p class="fine">'+esc(v(r.conclusion))+'</p><p class="fine">'+t('groupCount')+': '+r.groups.length+' · '+sampleCount(r)+' · '+r.groups.map(g=>esc(g.short)+' n='+g.n).join(' / ')+'</p><label><input type="checkbox" data-report="'+esc(r.id)+'" '+(selected.has(r.id)?'checked':'')+'> '+t('choose')+'</label></article>').join('')||'<p>'+t('noReports')+'</p>';
  $('cards').querySelectorAll('[data-report]').forEach(e=>e.addEventListener('change',()=>{if(e.checked&&selected.size===4){e.checked=false;$('selection-status').textContent=t('compareMax');return;}e.checked?selected.add(e.dataset.report):selected.delete(e.dataset.report);$('selection-status').textContent='';comparison();}));
 }
 function comparison(){
  let reports=R.reports.filter(r=>selected.has(r.id));if(demo&&R.reports.length===1)reports=R.reports;
  if(reports.length<2&&!(demo&&R.reports.length===1)){ $('comparison').innerHTML='<p class="callout">'+t(R.reports.length===1?'compareHint':'compareNeed')+'</p>';return;}
  const {common,uncommon}=C.metrics(reports);let columns=C.columns(reports);if(sortMetric&&common.includes(sortMetric))columns=C.sort(columns,sortMetric,ascending);
  $('comparison').innerHTML='<p class="fine">'+t('compareNote')+'</p><div class="table-scroll"><table><thead><tr><th>'+t('metric')+'</th>'+columns.map(c=>'<th>'+esc(v(c.report.title))+' · '+esc(c.group.short)+'<small>'+esc(v(c.group.desc))+'</small></th>').join('')+'<th>'+t('reference')+'</th></tr></thead><tbody>'+common.map(k=>'<tr><th><button class="metric-sort" data-sort="'+esc(k)+'" aria-pressed="'+(sortMetric===k)+'">'+esc(k)+(sortMetric===k?(ascending?' ↑':' ↓'):' ↕')+'</button><small>'+esc(v(reports[0].metric_defs[k]))+'</small><small>'+t(reports[0].metric_defs[k].better)+'</small></th>'+columns.map(c=>'<td title="'+esc(c.group.metrics[k]??'—')+'">'+n(c.group.metrics[k],c.report.metric_defs[k].digits)+'<small>(n='+(c.group.metric_n?.[k]??c.group.n)+')</small></td>').join('')+'<td>'+referenceCell(reports,k)+'</td></tr>').join('')+'</tbody></table></div>'+(common.length?'':'<p>'+t('noCommon')+'</p>')+'<h3>'+t('uncommon')+'</h3><p class="fine">'+(uncommon.length?uncommon.map(k=>esc(k)+' ('+reports.filter(r=>Object.hasOwn(r.metric_defs,k)).map(r=>esc(v(r.title))).join('; ')+')').join('<br>'):t('noUncommon'))+'</p>';
  $('comparison').querySelectorAll('[data-sort]').forEach(b=>b.addEventListener('click',()=>{ascending=sortMetric===b.dataset.sort?!ascending:reports[0].metric_defs[b.dataset.sort].better!=='higher';sortMetric=b.dataset.sort;comparison();}));
 }
 function render(){
  const overview=R.overview;
  const top=overview?'<section id="overview" class="panel hub-overview"><div class="section-head"><span class="tag">'+
   esc(v(overview.label))+'</span><time>'+esc(overview.date)+'</time></div><h2><a href="'+esc(I.link(overview.url))+'">'+
   esc(v(overview.title))+'</a></h2><p>'+esc(v(overview.question))+'</p>'+(overview.builder?'<p><a href="'+
   esc(I.link(overview.builder.path))+'">'+esc(v(overview.builder.label))+'</a></p>':'')+'</section>':'';
  document.title=t('hubTitle');$('page-title').textContent=t('hubTitle');$('page-lead').textContent=t('hubIntro');$('page-meta').textContent='file:///D:/Abschlussarbeit/Reports/index.html';$('page-nav').innerHTML=(overview?'<a href="#overview">'+esc(v(overview.label))+'</a>':'')+['reports','compare','legacy'].map(k=>'<a href="#'+k+'">'+t(k)+'</a>').join('');
  $('hub').innerHTML=top+'<section id="reports" class="panel"><div class="section-head"><h2>'+t('reports')+'</h2><span class="tag">'+R.reports.length+'</span></div><label class="search">'+t('search')+'<input id="search" type="search" value="'+esc(filter)+'"></label><div id="selection-status" role="status"></div><div id="cards" class="report-grid"></div></section><section id="compare" class="panel"><h2>'+t('compare')+'</h2>'+(R.reports.length===1?'<label><input id="demo" type="checkbox" '+(demo?'checked':'')+'> '+t('compareDemo')+'</label>':'')+'<div id="comparison" aria-live="polite"></div></section><section id="legacy" class="panel"><h2>'+t('legacy')+'</h2><div class="legacy-grid">'+R.legacy.map(l=>'<article><time>'+esc(l.date)+'</time><h3><a href="'+esc(l.languages.includes(I.lang)?I.link(l.url):l.url)+'">'+esc(v(l.title_i18n)||l.title)+'</a></h3><span class="tag">'+t(l.languages.length===1?'chineseOnly':'multilingual')+'</span></article>').join('')+'</div></section>';
  $('search').addEventListener('input',e=>{filter=e.target.value;cards();});$('demo')?.addEventListener('change',e=>{demo=e.target.checked;comparison();});cards();comparison();$('footer').textContent=t('footer');window.HUB_READY=true;
 }
 I.onChange(render);render();
})();
