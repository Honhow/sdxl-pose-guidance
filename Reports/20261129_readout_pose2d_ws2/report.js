'use strict';
(() => {
  const {I18N: I, POSE2D_REPORT: data} = window;
  const {t} = I;
  const byId = id => document.getElementById(id);
  const escape = value => String(value).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const locale = () => ({zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang]);
  function number(value, digits = 0) {
    return value == null ? '—' :
      value.toLocaleString(locale(), {minimumFractionDigits: digits, maximumFractionDigits: digits});
  }
  const percent = value => value.toLocaleString(locale(), {
    style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1,
  });
  const label = head => head === 'official' ? t(head) : head;
  const paragraph = (key, vars, cls = '') => `<p class="${cls}">${escape(t(key, vars))}</p>`;
  const heading = key => `<h3>${escape(t(key))}</h3>`;
  const section = (key, body) => `<section class="panel" id="${key}"><h2>${escape(t(key))}</h2>${body}</section>`;
  const link = (url, name) => `<a href="${escape(url)}">${escape(name)}</a>`;
  const sources = (...keys) => `<p class="source">${escape(t('sources'))} · ` +
    keys.flatMap(key => [data.files[key]].flat().map(url =>
      link(url, url.split('/').slice(Array.isArray(data.files[key]) ? -2 : -1).join('/')))).join(' · ') + '</p>';
  const list = (tag, keys) => `<${tag}>${keys.map(key => `<li>${escape(t(key))}</li>`).join('')}</${tag}>`;
  const sections = ['why', 'heads', 'offline', 'guidance', 'results', 'metrics', 'conclusion', 'exceptions'];
  const groupHeaders = data.groups.map(g => g.short);
  const gallery = {case: data.cases[1].id, seed: data.seeds[0]};
  const colours = ['#18766a', '#974b24', '#405a7c'];

  function table(title, headers, rows, css = '') {
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${escape(title)}"><table>` +
      `<caption class="sr-only">${escape(title)}</caption><thead><tr>` +
      headers.map(header => `<th scope="col">${escape(header)}</th>`).join('') + '</tr></thead><tbody>' +
      rows.map(([first, ...cells]) => `<tr><th scope="row">${escape(first)}</th>` +
        cells.map(v => `<td>${escape(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>';
  }

  function heads() {
    return table(t('heads'), [t('item'), 'P2b', 'P2f'], [[t('input'), t('inputP2b'), t('inputP2f')]], 'prose-table') +
      heading('shared') + '<dl class="setup">' + ['output', 'labels', 'training'].map(key =>
        `<dt>${escape(t(key))}</dt><dd>${escape(t(key + 'Value'))}</dd>`).join('') + '</dl>' +
      paragraph('validation', {b: number(data.validation[0], 4), f: number(data.validation[1], 4)}) +
      sources('configs', 'training');
  }

  function offline() {
    const models = data.heads.map(label);
    const sparse = Object.entries(data.sparseTables).map(([input, {average, byStep}]) =>
      heading(input) + table(t(input) + ' · ' + t('sparse'), [t('step'), ...models], [
        [t('average'), ...average.map(v => number(v, 4))],
        ...byStep.map((row, i) => [data.steps[i], ...row.map(v => number(v, 4))]),
      ], 'scores')).join('');
    const [b, f, off] = data.sparseTables.rectangular.average;
    const pixels = data.pixels.map(({input, scope, values}) => [
      t(input) + ' · ' + t(scope), ...values.map(([px, recall]) => number(px, 1) + ' px / ' + percent(recall)),
    ]);
    return paragraph('coco', {people: number(data.people)}) + sparse +
      paragraph('sparseNote', {b: percent(1 - b / off), f: percent(1 - f / off)}, 'callout') + sources('sparse', 'protocol') +
      heading('pixels') + paragraph('parser') + table(t('pixels'), [t('input'), ...models], pixels) +
      paragraph('pixelCaveat') + sources('pixels', 'protocol') +
      heading('swap') + paragraph('swapMethod', {pairs: number(data.swapPairs)}) + chart() + sources('swap', 'pairs');
  }

  function chart() {
    const [b, f, official] = data.swapCurves.map(curve => curve.crossings.map(step => number(step, 1)));
    const legend = data.heads.map((head, i) =>
      `<span><i class="swatch line-${i}" style="--group-color:${colours[i]}" aria-hidden="true"></i>${escape(label(head))}</span>`).join('');
    const details = data.steps.map((step, i) => [step, ...data.swapCurves.map(curve => number(curve.values[i], 2))]);
    return '<figure><div class="legend">' + legend + '</div>' +
      '<div class="chart-scroll" tabindex="0" role="region" aria-label="' + escape(t('swap')) + '">' +
      '<canvas id="swap-chart" width="900" height="294" role="img" aria-label="' + escape(t('swapAxis')) +
      '" aria-describedby="swap-result"></canvas></div>' +
      `<figcaption id="swap-result">${escape(t('swapResult', {b: b[0], f: f[0], o1: official[0], o2: official[1]}))}</figcaption></figure>` +
      `<details><summary>${escape(t('swapAxis'))}</summary>` +
      table(t('swapAxis'), [t('step'), ...data.heads.map(label)], details) + '</details>';
  }

  function drawChart() {
    const ctx = byId('swap-chart').getContext?.('2d');
    if (!ctx) return;
    const x = step => 55 + (step - 5) * 820 / 55;
    const y = delta => 96 - delta * 6.4;
    ctx.font = '15px system-ui, sans-serif';
    ctx.fillStyle = '#36485b';
    ctx.fillText(t('swapAxis'), 55, 24);
    ctx.textAlign = 'right';
    for (const tick of [5, 0, -5, -10, -15, -20]) {
      ctx.strokeStyle = tick === 0 ? '#63748a' : '#d8e1e9';
      ctx.lineWidth = tick === 0 ? 1.6 : 1;
      ctx.beginPath();
      ctx.moveTo(55, y(tick));
      ctx.lineTo(875, y(tick));
      ctx.stroke();
      ctx.fillText(number(tick), 44, y(tick) + 5);
    }
    ctx.textAlign = 'center';
    data.steps.forEach(step => ctx.fillText(number(step), x(step), 247));
    ctx.fillText(t('step'), 465, 276);
    data.swapCurves.forEach(({values}, i) => {
      ctx.strokeStyle = ctx.fillStyle = colours[i];
      ctx.lineWidth = 2.5;
      ctx.setLineDash([[], [8, 4], [2, 4]][i]);
      ctx.beginPath();
      ctx.moveTo(x(data.steps[0]), y(values[0]));
      values.slice(1).forEach((value, j) => ctx.lineTo(x(data.steps[j + 1]), y(value)));
      ctx.stroke();
      ctx.setLineDash([]);
      values.forEach((value, j) => {
        ctx.beginPath();
        ctx.arc(x(data.steps[j]), y(value), 3.3, 0, 2 * Math.PI);
        ctx.fill();
      });
    });
  }

  function setup() {
    return paragraph('guidanceSetup') + paragraph('provenance', {reference: data.referenceBatch}) +
      table(t('guidance'), [t('group'), t('item'), t('batch')],
        data.groups.map(g => [g.short, I.value(g.desc), g.source_batch]), 'prose-table') + sources('cases');
  }

  function select(id, title, values, active) {
    return `<label for="${id}">${escape(title)}<select id="${id}">` +
      values.map(([value, name]) =>
        `<option value="${escape(value)}"${value === active ? ' selected' : ''}>${escape(name)}</option>`).join('') +
      '</select></label>';
  }

  function figures() {
    const finals = [...data.cases].reverse().map(c => {
      const url = escape(c.final);
      return heading(c.label) + `<figure class="final-board"><a href="${url}">` +
        `<img src="${url}" width="1440" height="772" loading="lazy" decoding="async" alt="${escape(t(c.label) + ' · ' + t('finalNote'))}">` +
        '</a></figure>' + paragraph(c.label + 'Look');
    }).join('');
    return paragraph('finalNote') + finals + heading('gif') + paragraph('gifNote') +
      '<div class="controls">' +
      select('gif-case', t('case'), data.cases.map(c => [c.id, t(c.label)]), gallery.case) +
      select('gif-seed', 'Seed', data.seeds.map(seed => [seed, seed]), gallery.seed) +
      `<button id="gif-replay" type="button">${escape(t('replay'))}</button></div>` +
      '<div class="gif-grid" id="gif-grid"></div>';
  }

  function renderGifs() {
    const selected = data.samples.find(sample => sample.case === gallery.case && sample.seed === gallery.seed);
    const caseLabel = t(data.cases.find(c => c.id === selected.case).label);
    byId('gif-grid').innerHTML = selected.runs.map((run, i) => {
      const url = escape(run.gif);
      const description = escape(caseLabel + ' · Seed ' + gallery.seed + ' · ' + groupHeaders[i]);
      return `<figure><figcaption>${escape(groupHeaders[i])}</figcaption><a href="${url}">` +
        `<img src="${url}" loading="lazy" decoding="async" alt="${description}"></a></figure>`;
    }).join('');
  }

  function metrics() {
    const perSeed = [...data.cases].reverse().flatMap(c => {
      const runs = data.samples.filter(sample => sample.case === c.id).map(sample => sample.runs);
      const values = (field, digits, unit = '') => data.groups.map((_, i) => runs.map(sample =>
        sample[i][field] == null ? '—' : number(sample[i][field], digits) + unit).join(' / '));
      return [[t(c.label) + ' · ' + t('finalError'), ...values('error', 3)],
        [t(c.label) + ' · ' + t('finalAngle'), ...values('angle', 1, '°')]];
    });
    const means = Object.entries(data.metricDefs).map(([key, def]) => [
      I.value(def), ...data.groups.map(g => number(g.metrics[key], def.digits) + ' (' + g.metric_n[key] + '/' + g.n + ')'),
    ]);
    return paragraph('metricNote') + heading('sample') + table(t('sample'), [t('item'), ...groupHeaders], perSeed) +
      heading('groupMean') + paragraph('groupNote') + table(t('groupMean'), [t('item'), ...groupHeaders], means) +
      sources('groups', 'trajectories', 'steps', 'guidance');
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    byId('contents').setAttribute('aria-label', t('contents'));
    byId('contents').innerHTML = sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML = section('why', paragraph('motivation')) + section('heads', heads()) +
      section('offline', offline()) + section('guidance', setup()) + section('results', figures()) +
      section('metrics', metrics()) + section('conclusion', list('ol', ['conclusion1', 'conclusion2', 'conclusion3', 'conclusion4'])) +
      section('exceptions', list('ul', ['gpuFailure', 'parallel', 'cacheFailure', 'prefix']) +
        sources('launch', 'resume', 'failure', 'prefix'));
    byId('gif-case').addEventListener('change', event => {
      gallery.case = event.target.value;
      renderGifs();
    });
    byId('gif-seed').addEventListener('change', event => {
      gallery.seed = Number(event.target.value);
      renderGifs();
    });
    byId('gif-replay').addEventListener('click', renderGifs);
    drawChart();
    renderGifs();
  }

  I.onChange(render);
  render();
})();
