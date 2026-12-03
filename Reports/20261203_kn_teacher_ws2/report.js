'use strict';
(() => {
  const {I18N: I, KN_TEACHER_REPORT: data} = window;
  const {t, value} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const source = (url, label) => `<p class="source">${link(url, label)}</p>`;
  const p = (key, css = '') => `<p class="${css}">${esc(t(key))}</p>`;
  const panel = (id, body) => `<section class="panel" id="${id}"><h2>${esc(t(id))}</h2>${body}</section>`;
  const caseLabel = c => value(c.label) + ' · ' + c.ann;
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const baseline = data.groups[0].id;
  const state = {caseId: data.cases[0].id, seed: 100, left: 'KN_off', right: 'T4o_off', mode: 'full'};

  function number(n, places) {
    const locale = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang];
    return n == null ? '—' : n.toLocaleString(locale, {
      minimumFractionDigits: places, maximumFractionDigits: places,
    });
  }

  function table(title, headers, rows, css = '') {
    const label = esc(t(title));
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${label}"><table>
      <caption class="sr-only">${label}</caption><thead><tr>${headers.map(h =>
        `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(([group, ...cells]) =>
        `<tr><th scope="row">${esc(group)}</th>${cells.map(cell => `<td>${cell}</td>`).join('')}</tr>`
      ).join('')}</tbody></table></div>`;
  }

  function image(url, title, wide = false) {
    const label = esc(title);
    const button = `<button class="media-button" type="button" aria-label="${label}" data-image="${esc(url)}"${wide ? ' data-wide' : ''}>
      <img src="${esc(url)}" ${wide ? 'width="3000" height="648"' : ''} alt="${label}" loading="lazy" decoding="async">
    </button>`;
    return `<figure><figcaption>${label}</figcaption>${wide
      ? `<div class="board" tabindex="0" role="region" aria-label="${label}">${button}</div>` : button}</figure>`;
  }

  function groupTable() {
    const headers = ['group', 'spatial', 'direct', 'dose', 'source'].map(k => esc(t(k)));
    const rows = data.groups.map(g => [
      g.short + (g.reused ? ' (' + t('reused') + ')' : ''),
      esc(g.spatial ? t(g.spatial) : '—'), esc(g.direct ? t(g.direct) : '—'),
      esc(number(g.dose, g.dose === 1 ? 1 : 3) + (g.scale ? ' (c = ' + number(g.scale, 3) + ')' : '')),
      esc(g.source),
    ]);
    return table('groups', headers, rows, 'prose group-sources');
  }

  function select(key, label, options) {
    const id = 'gif-' + key;
    return `<label for="${id}">${esc(label)}<select id="${id}">${options.map(([option, name]) =>
      `<option value="${esc(option)}"${option === state[key] ? ' selected' : ''}>${esc(name)}</option>`
    ).join('')}</select></label>`;
  }

  function gallery() {
    const options = data.groups.filter(g => g.id !== baseline).map(g => [g.id, g.short]);
    return `<h3 class="subhead">${esc(t('gif'))}</h3><div class="controls">` +
      select('caseId', t('case'), data.cases.map(c => [c.id, caseLabel(c)])) +
      select('seed', 'Seed', data.seeds.map(seed => [seed, seed])) +
      select('left', t('comparison') + ' A', options) + select('right', t('comparison') + ' B', options) +
      select('mode', t('gifMode'), ['full', 'focus'].map(key => [key, t(key)])) +
      `<button id="gif-replay" type="button">${esc(t('replay'))}</button></div><div class="gif-grid" id="gifs"></div>`;
  }

  function renderGallery() {
    const {caseId, seed, left, right, mode} = state;
    const name = caseLabel(data.cases.find(c => c.id === caseId));
    byId('gifs').innerHTML = [...new Set([baseline, left, right])].map(id => {
      const {short, runs} = groups.get(id);
      const run = runs.find(r => r.case === caseId && r.seed === seed);
      const label = `${short} · ${name} · Seed ${seed}`;
      return `<figure><a href="${esc(run[mode])}"><img src="${esc(run[mode])}" loading="lazy" decoding="async"
        alt="${esc(label)}"></a><figcaption><strong>${esc(label)}</strong>${link(run.final, t('finalFrame'))}</figcaption></figure>`;
    }).join('');
  }

  function visualTable() {
    return table('visual', ['group', 'baseball', 'tennis'].map(key => esc(t(key))),
      Object.entries(data.visual).map(([id, notes]) => [id, ...notes.map(note => esc(note ? value(note) : '—'))]),
      'prose visual');
  }

  const seedPair = (values, digits, unit = '') =>
    esc(values.map(n => number(n, digits)).join(' / ') + unit);

  function teacherTable() {
    const headers = [esc(t('teacher')), ...data.cases.map(c => esc(caseLabel(c)))];
    const rows = data.teachers.map(row => [t(row.id), ...row.angles.map(values => seedPair(values, 1, '°'))]);
    return table('teachers', headers, rows, 'metrics');
  }

  function directTable() {
    const headers = ['group', 'accepted', 'drop', 'distance'].map(key => esc(t(key)));
    headers[3] += '<small class="metric-name">5 → 50</small>';
    return table('diagnostics', headers, data.direct.map(row => [
      row.id, `${row.accepted} / ${row.total}`, number(row.drop, 1) + '%',
      `${number(row.start, 0)} → ${number(row.end, 0)} px`,
    ]), 'metrics');
  }

  function metricTable(appendix = false) {
    const [baseball, tennis] = data.cases;
    const columns = appendix ? [['oracleError', 'oracle_final_mask_error_diag', tennis, 3]] : [
      ['oracleError', 'oracle_final_mask_error_diag', baseball, 3],
      ['sourceError', 'final_mask_error_diag', baseball, 3],
      ['angle', 'hidden_bone_deg', baseball, 1],
      ['angle', 'hidden_bone_deg', tennis, 1],
    ];
    const headers = [esc(t('group')), ...columns.map(([label, field, c]) =>
      esc(value(c.label)) + '<br>' + esc(t(label)) + `<small class="metric-name">${field}</small>`)];
    const rows = data.groups.map(g => [g.short, ...columns.map(([label, field, c, digits]) => {
      const runs = data.seeds.map(seed => g.runs.find(run => run.case === c.id && run.seed === seed));
      return seedPair(runs.map(run => run[field]), digits, label === 'angle' ? '°' : '');
    })]);
    return table(appendix ? 'appendix' : 'metrics', headers, rows, 'metrics');
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    const sections = ['teachers', 'why', 'method', 'groups', 'final', 'diagnostics', 'metrics', 'conclusion', 'exceptions', 'appendix'];
    byId('contents').innerHTML = sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML =
      panel('teachers', p('teacherMetric', 'fine') +
        '<div class="teacher-evidence">' + teacherTable() +
        image(data.files.teacherImage, t('teacherImage')) + '</div>' + p('teacherFinding') +
        source(data.files.teacher, 'teacher_check.csv')) +
      panel('why', p('background') +
        source(I.link('../20261203_kp25d_oracle_ws2/index.html'), t('previous'))) +
      panel('method', p('read') + p('fit') + p('evaluationOnly')) +
      panel('groups', p('groupNote', 'fine') + groupTable()) +
      panel('final', p('boardNote', 'fine') + '<div class="boards">' +
        data.cases.map(c => image(c.final, caseLabel(c), true)).join('') + '</div>' + gallery() +
        `<h3 class="subhead">${esc(t('visual'))}</h3>` + visualTable()) +
      panel('diagnostics', '<div class="pair">' +
        data.cases.map(c => image(c.direct, caseLabel(c))).join('') + '</div>' +
        p('directNote', 'fine') + directTable() + source(data.files.direct, 'direct_steps.csv')) +
      panel('metrics', p('metricsNote', 'fine') + metricTable() +
        source(data.files.trajectories, 'trajectories.csv')) +
      panel('conclusion', '<ol class="findings">' + ['find1', 'find2', 'find3', 'find4'].map(key =>
        '<li>' + esc(t(key)) + '</li>').join('') + '</ol>') +
      panel('exceptions', p('exceptionNote') + source(data.files.failure, 'worker.generate.gpu0.log')) +
      panel('appendix', p('appendixNote', 'fine') + metricTable(true));

    for (const key of Object.keys(state)) {
      byId('gif-' + key).addEventListener('change', ({target}) => {
        state[key] = key === 'seed' ? Number(target.value) : target.value;
        renderGallery();
      });
    }
    byId('gif-replay').addEventListener('click', renderGallery);
    renderGallery();
    byId('report').querySelectorAll('[data-image]').forEach(button => button.addEventListener('click', () => {
      const image = byId('dialog-image');
      const label = button.getAttribute('aria-label');
      const {image: url} = button.dataset;
      image.setAttribute('class', button.getAttribute('data-wide') === null ? '' : 'wide');
      image.alt = label;
      image.src = url;
      byId('dialog-original').href = url;
      byId('dialog-title').textContent = label;
      byId('image-dialog').showModal();
    }));
  }

  I.onChange(render);
  render();
})();
