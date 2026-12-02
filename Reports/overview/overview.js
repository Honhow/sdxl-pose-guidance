
const root = document.getElementById('overview-root');
const variants = new Map([
  ['zh', root.innerHTML],
  ['en', document.getElementById('overview-en').innerHTML],
  ['de', document.getElementById('overview-de').innerHTML],
]);
const key = 'report-hub.lang';
const query = new URL(location.href).searchParams.get('lang');
let saved;
try { saved = localStorage.getItem(key); } catch {}
let lang = 'zh';
const filter = {family:'',study:'',module:''};
let sortColumn = null;
let ascending = true;

function setLanguage(next, updateUrl = false) {
  if (!variants.has(next)) return;
  const changed = next !== lang;
  if (changed) root.innerHTML = variants.get(next);
  lang = next;
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang;
  document.title = root.querySelectorAll('h1')[0].textContent;
  if (updateUrl) {
    const url = new URL(location.href);
    url.searchParams.set('lang', lang);
    try { history.replaceState(null, '', url); } catch {}
  }
  try { localStorage.setItem(key, lang); } catch {}
  if (changed) updateTable();
}

function updateTable() {
  const table = root.querySelector('.summary-table');
  const buttons = [...table.querySelectorAll('[data-sort]')];
  for (const [key,value] of Object.entries(filter)) root.querySelector('[data-filter="'+key+'"]').value = value;
  for (const button of buttons) {
    const active = sortColumn===Number(button.dataset.sort);
    if (active) button.parentElement.setAttribute('aria-sort',ascending?'ascending':'descending');
    else button.parentElement.removeAttribute('aria-sort');
    button.querySelector('span').textContent = active ? (ascending?'↑':'↓') : '↕';
  }
  const sortButton = buttons.find(button=>Number(button.dataset.sort)===sortColumn);
  const numeric = sortButton?.dataset.numeric==='true';
  const collator = new Intl.Collator(lang,{numeric:true,sensitivity:'base'});
  let visible = 0;
  for (const body of table.tBodies) {
    const rows = [...body.rows].slice(1);
    if (sortButton) {
      rows.sort((a,b)=>{
        const l = a.cells[sortColumn].dataset.value, r = b.cells[sortColumn].dataset.value;
        if (!l || !r) return Number(!l)-Number(!r);
        return (numeric?Number(l)-Number(r):collator.compare(l,r))*(ascending?1:-1);
      });
      body.append(...rows);
    }
    let count = 0;
    for (const row of rows) {
      row.hidden = Boolean((filter.study && row.dataset.study!==filter.study) ||
        (filter.module && !row.dataset.modules.split(' ').includes(filter.module)));
      if (!row.hidden) count++;
    }
    body.hidden = Boolean((filter.family && body.dataset.family!==filter.family) || !count);
    if (!body.hidden) visible += count;
  }
  root.querySelector('[data-no-rows]').hidden = visible>0;
}

root.addEventListener('click',event=>{
  const language = event.target.closest('[data-lang]');
  const sort = event.target.closest('[data-sort]');
  if (language) {
    setLanguage(language.dataset.lang,true);
    root.querySelector('[data-lang="'+lang+'"]').focus({preventScroll:true});
  }
  if (sort) {
    const next = Number(sort.dataset.sort);
    ascending = next===sortColumn ? !ascending : true;
    sortColumn = next;
    updateTable();
  }
});
root.addEventListener('change',event=>{
  if (!event.target.dataset.filter) return;
  filter[event.target.dataset.filter] = event.target.value;
  updateTable();
});
setLanguage(variants.has(query) ? query : variants.has(saved) ? saved : 'zh');
