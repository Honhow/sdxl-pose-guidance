'use strict';
(() => {
 const languages=['zh','en','de'], key='report-hub.lang'; let lang='zh';
 try {const saved=localStorage.getItem(key);if(languages.includes(saved))lang=saved;}catch{}
 const query=new URLSearchParams(location.search).get('lang');if(languages.includes(query))lang=query;
 const listeners=[];
 const value=o=>typeof o==='string'?o:Array.isArray(o)?o[languages.indexOf(lang)]:o?.[lang];
 const t=(k,vars={})=>{const template=value(window.REPORT_TEXT[k]);if(!template)throw Error('Missing text '+k);return template.replace(/\{(\w+)\}/g,(_,name)=>vars[name]??'{'+name+'}');};
 const link=p=>{const u=new URL(p,location.href);u.searchParams.set('lang',lang);return u.href;};
 function update(){
  document.documentElement.lang=lang==='zh'?'zh-CN':lang;
  document.querySelectorAll('[data-lang]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.lang===lang)));
  document.querySelectorAll('[data-i18n]').forEach(e=>e.textContent=t(e.dataset.i18n));
  document.querySelectorAll('[data-lang-link]').forEach(a=>a.href=link(a.dataset.langLink));
  try{localStorage.setItem(key,lang);}catch{}
 }
 function set(next){if(!languages.includes(next))return;lang=next;try{const u=new URL(location.href);u.searchParams.set('lang',lang);history.replaceState(null,'',u);}catch{}update();listeners.forEach(fn=>fn());}
 window.I18N={get lang(){return lang;},t,value,link,set,onChange:fn=>listeners.push(fn),term:id=>value(window.REPORT_GLOSSARY[id])};
 document.querySelectorAll('[data-lang]').forEach(b=>b.addEventListener('click',()=>set(b.dataset.lang)));
 update();
})();
