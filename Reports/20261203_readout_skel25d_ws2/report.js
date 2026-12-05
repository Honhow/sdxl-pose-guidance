'use strict';
(() => {
  const {I18N: I, SKEL25D_REPORT: data} = window;
  const {t, value} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const sources = (...names) => '<p class="source">' +
    names.map(name => link(data.files[name], name)).join(' · ') + '</p>';
  const paragraph = (key, css = '') => `<p class="${css}">${esc(t(key))}</p>`;
  const heading = key => `<h3 class="subhead">${esc(t(key))}</h3>`;
  const panel = (id, body) => `<section class="panel" id="${id}"><h2>${esc(t(id))}</h2>${body}</section>`;
  const caseLabel = c => value(c.label) + ' · ' + c.ann;
  const headLabel = head => ({official: t('official'), kp25d_v2: 'kp25d v2'})[head] ?? head;
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const baseline = data.groups[0].id;
  const state = {caseId: data.cases[0].id, seed: 100, left: 'T4o_off', right: 'S25a', mode: 'full'};

  function number(n, digits) {
    const locale = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang];
    return n == null ? '—' : n.toLocaleString(locale, {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
  }

  function table(title, headers, rows, css = '') {
    const label = esc(t(title));
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${label}"><table>
      <caption class="sr-only">${label}</caption><thead><tr>${headers.map(h =>
        `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(([name, ...cells]) =>
        `<tr><th scope="row">${esc(name)}</th>${cells.map(cell => `<td>${cell}</td>`).join('')}</tr>`
      ).join('')}</tbody></table></div>`;
  }

  function image(url, title, wide = false) {
    const label = esc(title);
    const button = `<button class="media-button" type="button" aria-label="${label}" data-image="${esc(url)}"${wide ? ' data-wide' : ''}>
      <img src="${esc(url)}" ${wide ? 'width="2700" height="648"' : 'width="128" height="128"'} alt="${label}" loading="lazy" decoding="async">
    </button>`;
    return `<figure class="${wide ? '' : 'depth-target'}"><figcaption>${label}</figcaption>${wide
      ? `<div class="board" tabindex="0" role="region" aria-label="${label}">${button}</div>` : button}</figure>`;
  }

  function groupTable() {
    return table('groups', ['group', 'spatial', 'batch'].map(k => esc(t(k))), data.groups.map(g => [
      g.short + (g.reused ? ' (' + t('reused') + ')' : ''), esc(t(g.id)), esc(g.source),
    ]), 'prose group-sources');
  }

  function select(key, label, options) {
    const id = 'gif-' + key;
    return `<label for="${id}">${esc(label)}<select id="${id}">${options.map(([option, name]) =>
      `<option value="${esc(option)}"${option === state[key] ? ' selected' : ''}>${esc(name)}</option>`
    ).join('')}</select></label>`;
  }

  function gallery() {
    const options = data.groups.filter(g => g.id !== baseline).map(g => [g.id, g.short]);
    return heading('gif') + '<div class="controls">' +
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
      return `<figure><a href="${esc(run[mode])}"><img src="${esc(run[mode])}"
        loading="lazy" decoding="async" alt="${esc(label)}"></a>
        <figcaption><strong>${esc(label)}</strong>${link(run.final, t('finalFrame'))}</figcaption></figure>`;
    }).join('');
  }

  function visualTable() {
    return table('visual', ['group', 'baseball', 'tennis'].map(key => esc(t(key))),
      data.groups.map(g => {
        const [baseball, tennis] = data.visual[g.id];
        return [g.short, esc(value(baseball)), tennis ? esc(value(tennis)) : ''];
      }), 'prose visual');
  }

  function metricTable(appendix = false) {
    const [baseball, tennis] = data.cases;
    const columns = appendix ? [['oracleError', data.error, tennis, 3]] : [
      ['oracleError', data.error, baseball, 3],
      ['angle', data.angle, baseball, 0],
      ['angle', data.angle, tennis, 1],
    ];
    const headers = [esc(t('group')), ...columns.map(([label, field, c]) =>
      esc(value(c.label)) + '<br>' + esc(t(label)) + `<small class="metric-name">${field}</small>`)];
    const rows = data.groups.map(g => [g.short, ...columns.map(([label, field, c, digits]) => {
      const runs = g.runs.filter(run => run.case === c.id);
      return esc(runs.map(run => number(run[field], digits)).join(' / ') + (label === 'angle' ? '°' : ''));
    })]);
    return table(appendix ? 'appendix' : 'metrics', headers, rows, 'metrics');
  }

  function scoreTable(title, columns, scores, digits, unit = '') {
    return table(title, ['head', ...columns].map(key => esc(t(key))), scores.map(([head, values]) =>
      [headLabel(head), ...values.map(n => esc(number(n, typeof digits === 'function' ? digits(head) : digits) + unit))]));
  }

  function swapTable() {
    return table('swap', ['swapMetric', 'condition', 'donor', 'recipient'].map(key => esc(t(key))),
      data.swap.map(({head, input, unit, values}) => [
        headLabel(head) + ' · ' + (unit === '°' ? t('angle') : t('xy')), esc(t(input)),
        ...values.map(n => esc(number(n, 1) + (unit === '°' ? '°' : ' px'))),
      ]), 'prose');
  }

  function afterTable() {
    const rows = data.groups.filter(g => g.id === 'K25o' || g.id.startsWith('S25')).map(g => {
      const isKp = g.id === 'K25o';
      const field = isKp ? 'hidden_mean_xy_error_px' : 'hidden_readout_bone_deg';
      const unit = isKp ? ' px' : '°';
      return [g.short, esc(t(isKp ? 'xy' : 'boneReadout')), ...g.runs
        .filter(run => run.case === data.cases[0].id)
        .map(run => esc(run.traces[field].map(n => number(n, isKp ? 0 : 1) + unit).join(' → ')))];
    });
    return table('after', [esc(t('group')), esc(t('readoutMetric')), ...data.seeds.map(seed =>
      `Seed ${seed}<br><small class="metric-name">${esc(t('afterSeed'))}</small>`)], rows);
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    byId('contents').innerHTML = data.sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML =
      panel('why', paragraph('background')) +
      panel('method', '<div class="method-grid"><div>' + paragraph('raster') + paragraph('loss') +
        paragraph('heads') + '</div>' + image(data.target, t('target')) + '</div>' + paragraph('training') +
        scoreTable('validation', ['all', 'rectangular', 'all_black'], data.validation, head => head === 'S25a' ? 5 : 4)) +
      panel('groups', paragraph('common') + groupTable()) +
      panel('final', paragraph('boardNote', 'fine') + '<div class="boards">' +
        data.cases.map(c => image(c.final, caseLabel(c), true)).join('') + '</div>' + gallery() +
        heading('visual') + paragraph('tennisVisual') + visualTable()) +
      panel('metrics', paragraph('seeds', 'fine') + metricTable() + sources('trajectories.csv')) +
      panel('offline', paragraph('coco') + heading('rgb') +
        scoreTable('rgb', ['rectangular', 'all_black'], data.cocoRgb, 4) + paragraph('cocoRgb') +
        heading('depth') + scoreTable('depth', ['rectangular', 'all_black'], data.cocoDepth, 1, '°') +
        paragraph('cocoDepth') + sources('coco_sparse_mse.csv', 'coco_depth.csv', 'coco_protocol.json') +
        heading('swap') + paragraph('swapMethod') + swapTable() + paragraph('swapFinding') +
        sources('latent_swap_depth.csv', 'latent_swap_rgb.csv', 'latent_swap_pairs.csv') +
        heading('after') + afterTable() + paragraph('afterFinding')) +
      panel('conclusion', '<ol class="findings">' + [1, 2, 3, 4, 5].map(i =>
        '<li>' + esc(t('find' + i)) + '</li>').join('') + '</ol>') +
      panel('exceptions', paragraph('exceptionNote')) +
      panel('appendix', paragraph('appendixNote') + metricTable(true));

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
      const url = button.dataset.image;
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
