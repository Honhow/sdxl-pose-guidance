'use strict';
window.ReportComparison={
 metrics(reports){const per=reports.map(r=>Object.keys(r.metric_defs).filter(k=>r.groups.every(g=>Object.hasOwn(g.metrics,k))));const union=[...new Set(per.flat())];return {common:union.filter(k=>per.every(keys=>keys.includes(k))),uncommon:union.filter(k=>!per.every(keys=>keys.includes(k)))};},
 columns(reports){return reports.flatMap(report=>report.groups.map(group=>({report,group})));},
 references(reports,metric){
  const seen=new Set(),references=[];
  for(const report of reports){
   const reference=report.references?.[metric];if(!reference)continue;
   const key=JSON.stringify([reference.value,...['zh','en','de'].map(lang=>reference.source[lang])]);
   if(!seen.has(key)){seen.add(key);references.push(reference);}
  }
  return references;
 },
 sort(columns,metric,ascending=true){return [...columns].sort((a,b)=>{const x=a.group.metrics[metric],y=b.group.metrics[metric];if(x==null)return y==null?0:1;if(y==null)return -1;return ascending?x-y:y-x;});}
};
