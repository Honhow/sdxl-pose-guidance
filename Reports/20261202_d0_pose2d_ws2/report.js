'use strict';
(() => {
  const {I18N: I, D0_POSE2D_REPORT: data} = window;
  const {t, value} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const p = (key, css = '') => `<p class="${css}">${esc(t(key))}</p>`;
  const h3 = key => `<h3>${esc(t(key))}</h3>`;
  const panel = (id, body) => `<section class="panel" id="${id}"><h2>${esc(t(id))}</h2>${body}</section>`;
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const baseline = data.groups[0].id;
  const orderedCases = [...data.cases].reverse();
  const state = Object.fromEntries(data.sections.map(({id, key}) =>
    [id, {caseId: orderedCases[0].id, seed: 101, left: key[0], right: key[1]}]));
  const digits = {final_mask_error_diag: 3, hybrik_final_to_fixed_target_deg: 1,
    mean_gradient_cosine: 2, sum_step_sizes: 3, wall_minutes: 1};

  function number(n, places) {
    const locale = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang];
    return n == null ? '—' : n.toLocaleString(locale, {
      minimumFractionDigits: places, maximumFractionDigits: places,
    });
  }

  function table(title, headers, rows, css = '') {
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${esc(title)}"><table>
      <caption class="sr-only">${esc(title)}</caption><thead><tr>${headers.map(h =>
        `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(([group, ...cells]) =>
        `<tr><th scope="row">${esc(group)}</th>${cells.map(cell => `<td>${cell}</td>`).join('')}</tr>`
      ).join('')}</tbody></table></div>`;
  }

  function board(url, label, css = '') {
    return `<figure><figcaption>${esc(label)}</figcaption><div class="board ${css}" tabindex="0"
        role="region" aria-label="${esc(label)}">
      <a href="${esc(url)}"><img src="${esc(url)}" alt="${esc(label)}" loading="lazy" decoding="async"></a>
      </div></figure>`;
  }

  function method() {
    const label = t('schedule');
    const segments = data.weightSegments.map(({start, end}) => esc(start + '–' + end));
    const weights = ['SX', 'SX10'].map((name, i) => [name,
      ...data.weightSegments.map(({weights}) => esc(number(weights[i], weights[i] % 1 ? 1 : 0)))]);
    return p('whyAnneal') + '<p class="source">' +
      link('https://github.com/vchoutas/smplify-x/blob/master/cfg_files/fit_smplx.yaml', 'fit_smplx.yaml') + ' · ' +
      link('https://github.com/vchoutas/smplify-x/blob/master/smplifyx/fit_single_frame.py', 'fit_single_frame.py') +
      '</p><div class="formula">' + p('spatial') + p('direct') + `
      <div class="equations">
        <code>ĝₛ = gₛ / RMS(gₛ)</code><code>ĝ_d = g_d / RMS(g_d)</code>
        <code>d = ĝₛ + w_d · ĝ_d</code><code>d̂ = d / RMS(d)</code>
        <code>z ← z − (c/s) · d̂</code>
      </div>` + p('formulaNote') + '</div>' + p('scheduleNote') +
      board(data.schedule, label, 'schedule') + table(label, ['w_d', ...segments], weights);
  }

  function select(id, label, options, current) {
    return `<label for="${id}">${esc(label)}<select id="${id}">${options.map(([key, text]) =>
      `<option value="${esc(key)}"${key === current ? ' selected' : ''}>${esc(text)}</option>`).join('')}</select></label>`;
  }

  function gallery(section) {
    const {id} = section;
    const s = state[id];
    const options = section.groups.map(group => [group, groups.get(group).short]);
    return h3('gif') + '<div class="controls">' +
      select(id + '-caseId', t('case'), orderedCases.map(c => [c.id, value(c.label)]), s.caseId) +
      select(id + '-seed', 'Seed', data.seeds.map(seed => [seed, seed]), s.seed) +
      select(id + '-left', t('comparison') + ' A', options, s.left) +
      select(id + '-right', t('comparison') + ' B', options, s.right) +
      `<button id="${id}-replay" type="button">${esc(t('replay'))}</button></div><div class="gif-grid" id="${id}-gifs"></div>`;
  }

  function renderGallery(id) {
    const {caseId, seed, left, right} = state[id];
    const caseLabel = value(data.cases.find(c => c.id === caseId).label);
    byId(id + '-gifs').innerHTML = [...new Set([baseline, left, right])].map(groupId => {
      const {short, runs} = groups.get(groupId);
      const run = runs.find(r => r.case === caseId && r.seed === seed);
      const label = `${short} · ${caseLabel} · Seed ${seed}`;
      return `<figure><a href="${esc(run.gif)}"><img src="${esc(run.gif)}"
        width="1000" height="470" loading="lazy" decoding="async" alt="${esc(label)}"></a>
        <figcaption><strong>${esc(label)}</strong>${link(run.final, t('finalFrame'))}</figcaption></figure>`;
    }).join('');
  }

  function visualTable(section) {
    return table(t('visual'), ['group', 'baseball', 'tennis'].map(k => esc(t(k))),
      section.groups.map(id => {
        const {short, look} = groups.get(id);
        return [short, esc(value(look.baseball)), esc(value(look.tennis))];
      }), 'prose visual');
  }

  function groupTable(section) {
    const headers = ['group', 'idea', 'head', 'frequency', 'sum', 'directTarget', 'lineSearch', 'status'].map(k => esc(t(k)));
    const rows = section.groups.map(id => {
      const g = groups.get(id);
      const every = g.every === 0 ? '—' : g.every === 1 ? t('everyOne') : t('every', {n: g.every});
      const idea = {baseline: 'B0', t4a: 'T4a', d0: 'Idea 3', sx: 'SX', idea2: 'Idea 2'}[g.idea];
      return [g.short, esc(idea), esc(g.head === 'official' ? t('official') : g.head ?? '—'), esc(every),
        esc(number(g.metrics.sum_step_sizes, 3)), esc(t(g.direct)), esc(t(g.search ? 'yes' : 'no')),
        esc(value(g.status)) + '<small>' + esc(g.source) + '</small>'];
    });
    return table(t('groups'), headers, rows, 'prose group-sources');
  }

  function metricTable(section) {
    const columns = [['final_mask_error_diag', orderedCases[0]], ['sum_step_sizes']];
    for (const field of ['hybrik_final_to_fixed_target_deg', 'mean_gradient_cosine', 'wall_minutes']) {
      for (const c of orderedCases) columns.push([field, c]);
    }
    return table(t('metrics'), [esc(t('group')), ...columns.map(([field, c]) =>
      esc(t(field)) + (c ? '<small class="metric-name">' + esc(value(c.label)) + '</small>' : '')
    )], section.groups.map(id => {
      const g = groups.get(id);
      return [g.short, ...columns.map(([field, c]) => {
        const sample = c ? data.seeds.map(seed => g.runs.find(r => r.case === c.id && r.seed === seed)[field])
          : [g.metrics[field]];
        return esc(sample.map(n => number(n, digits[field])).join(' / '));
      })];
    }), 'metrics');
  }

  function phase(section) {
    const figures = [...section.figures].reverse();
    const finals = figures.map(c => board(c.final, value(c.label) + ' ' + c.ann + ' · ' + t('final'))).join('');
    const refs = section.id === 'sx' ? '<details><summary>' + esc(t('reference')) +
      '</summary><div class="reference-pair">' + figures.map(c =>
        board(c.reference, value(c.label) + ' ' + c.ann + ' · ' + t('reference'), 'reference')).join('') +
      '</div></details>' : '';
    const evidence = '<p class="source evidence">' + esc(t('files')) + ' · ' +
      Object.values(section.files).map(url => link(url, url.split('/').at(-1))).join(' · ') + '</p>';
    return panel(section.id, p(section.id + 'Setup') + p('controlsFinal', 'fine') +
      '<div class="boards">' + finals + '</div>' + refs + gallery(section) +
      h3('visual') + (section.id === 't4a' ? p('visualNote', 'fine') : '') + visualTable(section) +
      h3('groups') + groupTable(section) + h3('metrics') + metricTable(section) + evidence);
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', {zh: '报告语言', en: 'Report language', de: 'Berichtssprache'}[I.lang]);
    const sections = ['why', 'method', ...data.sections.map(s => s.id), 'conclusion', 'exceptions'];
    byId('contents').innerHTML = sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML = panel('why', p('whyHeads') + p('whyDose') +
      '<p class="source">' + link(I.link('../20261129_readout_pose2d_ws2/index.html'), '20261129 · T4a / P2b / P2f') + '</p>') +
      panel('method', method() + p('originNote', 'fine') + p('metricsNote', 'fine')) +
      data.sections.map(phase).join('') +
      panel('conclusion', '<ol class="findings">' + [1, 2, 3, 4, 5, 6].map(n =>
        '<li>' + esc(t('find' + n)) + '</li>').join('') + '</ol>') +
      panel('exceptions', p('exceptionNote'));
    for (const {id} of data.sections) {
      for (const key of ['caseId', 'seed', 'left', 'right']) {
        byId(id + '-' + key).addEventListener('change', event => {
          state[id][key] = key === 'seed' ? Number(event.target.value) : event.target.value;
          renderGallery(id);
        });
      }
      byId(id + '-replay').addEventListener('click', () => renderGallery(id));
      renderGallery(id);
    }
  }

  I.onChange(render);
  render();
})();
