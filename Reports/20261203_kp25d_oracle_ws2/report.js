'use strict';
(() => {
  const {I18N: I, KP25D_ORACLE_REPORT: data} = window;
  const {t, value} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const p = (key, css = '') => `<p class="${css}">${esc(t(key))}</p>`;
  const panel = (id, body) => `<section class="panel" id="${id}"><h2>${esc(t(id))}</h2>${body}</section>`;
  const caseLabel = c => value(c.label) + ' · ' + c.ann;
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const baseline = data.groups[0].id;
  const state = {caseId: data.cases[0].id, seed: 100, left: 'T4a_off', right: 'T4o_off', mode: 'full'};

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
    const headers = ['group', 'head', 'target', 'update', 'source'].map(k => esc(t(k)));
    const rows = data.groups.map(g => [
      g.short + (g.reused ? ' (' + t('reused') + ')' : ''),
      esc(g.head === 'official' ? t('official') : g.head ?? '—'),
      esc(g.target ? t(g.target) : '—'), esc(t(g.update)), esc(g.source),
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
      Object.entries(data.visual).map(([id, notes]) => [id, ...notes.map(note => esc(value(note)))]), 'prose visual');
  }

  function traceChart(c) {
    const max = c.ann === 477320 ? 60 : 350;
    const x = step => 52 + (step - 1) * 416 / (c.trace.length - 1);
    const y = distance => 164 - distance * 139 / max;
    const points = c.trace.map((distance, i) => `${x(i + 1).toFixed(2)},${y(distance).toFixed(2)}`).join(' ');
    const endpoints = `${number(c.trace[0], 0)} → ${number(c.trace.at(-1), 0)} px`;
    const label = caseLabel(c) + ' · ' + endpoints;
    const ticks = c.ann === 477320 ? [0, 20, 40, 60] : [0, 100, 200, 300];
    return `<figure class="trace-chart"><h3>${esc(label)}</h3>
      <svg viewBox="0 0 500 204" role="img" aria-label="${esc(t('traceTitle') + ' · ' + label)}">
        <text class="trace-axis" x="52" y="12">px</text>
        ${ticks.map(d => `<line class="trace-grid" x1="52" y1="${y(d)}" x2="468" y2="${y(d)}"></line>
          <text class="trace-axis" x="45" y="${y(d) + 4}" text-anchor="end">${d}</text>`).join('')}
        ${[1, 10, 20, 30, 40, 50].map(s => `<text class="trace-axis" x="${x(s)}" y="181" text-anchor="middle">${s}</text>`).join('')}
        <text class="trace-axis" x="260" y="199" text-anchor="middle">${esc(t('step'))}</text>
        <polyline class="trace-line" points="${points}"></polyline>
        <circle class="endpoint" cx="${x(1)}" cy="${y(c.trace[0])}" r="3.5"></circle>
        <circle class="endpoint" cx="${x(c.trace.length)}" cy="${y(c.trace.at(-1))}" r="3.5"></circle>
      </svg></figure>`;
  }

  function metricTable() {
    const [baseball, tennis] = data.cases;
    const columns = [
      ['error', 'final_mask_error_diag', baseball, 3],
      ['angle', 'hybrik_hidden_to_oracle_deg', baseball, 1],
      ['angle', 'hybrik_hidden_to_oracle_deg', tennis, 1],
      ['oracleError', 'oracle_final_mask_error_diag', tennis, 3],
    ];
    const headers = [esc(t('group')), ...columns.map(([label, field, c]) =>
      esc(t(label)) + (label === 'angle' ? '<br>' + esc(value(c.label)) : '') +
      `<small class="metric-name">${field}</small>`)];
    const rows = data.groups.map(g => [g.short, ...columns.map(([label, field, c, digits]) => {
      const runs = data.seeds.map(seed => g.runs.find(run => run.case === c.id && run.seed === seed));
      const scores = runs.map(run => number(run[field], digits) + (label === 'angle' ? '°' : '')).join(' / ');
      const counts = runs.map(run => run.oracle_matched_joints + '/' + run.oracle_source_joints).join(' · ');
      return esc(scores) + (label === 'oracleError' ? '<small>' + esc(t('matches', {counts})) + '</small>' : '');
    })]);
    return table('metrics', headers, rows, 'metrics');
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    const sections = ['why', 'teachers', 'groups', 'final', 'heatmaps', 'metrics', 'conclusion', 'exceptions'];
    byId('contents').innerHTML = sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML =
      panel('why', p('background') + p('setup') + '<p class="source">' +
        link(I.link('../20261129_readout_kp25d_ws2/index.html'), '20261129 · kp25d v2') + '</p>') +
      panel('teachers', p('depth') + '<div class="pair">' + data.cases.map(c =>
        '<div>' + image(c.teacher, caseLabel(c) + ' · ' + t('teacherImage')) +
        '<p class="source">' + link(c.pose, t('poseImage')) + '</p></div>').join('') + '</div>') +
      panel('groups', groupTable()) +
      panel('final', p('boardNote', 'fine') + '<div class="boards">' +
        data.cases.map(c => image(c.final, caseLabel(c), true)).join('') + '</div>' + gallery() +
        `<h3 class="subhead">${esc(t('visual'))}</h3>` + visualTable()) +
      panel('heatmaps', p('heatNote', 'fine') + '<div class="pair">' +
        data.cases.map(c => image(c.heatmaps, caseLabel(c))).join('') + '</div>' +
        `<h3 class="subhead">${esc(t('traceTitle'))}</h3>` + p('traceNote', 'fine') +
        '<div class="charts-grid">' + data.cases.map(traceChart).join('') + '</div>' +
        '<p class="source">' + link(data.files.steps, 'kp25d_steps.json') + '</p>') +
      panel('metrics', p('metricsNote', 'fine') + metricTable() + p('metricHint', 'fine') +
        '<p class="source">' + link(data.files.trajectories, 'trajectories.csv') + '</p>') +
      panel('conclusion', '<ol class="findings">' + ['find1', 'find2', 'find3', 'find4'].map(key =>
        '<li>' + esc(t(key)) + '</li>').join('') + '</ol>') +
      panel('exceptions', p('exceptionNote'));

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
