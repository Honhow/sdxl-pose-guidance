'use strict';
(() => {
  const {I18N: I, NOCONTEXT_FINAL: data} = window;
  const {t} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const text = key => esc(t(key));
  const paragraph = (key, css = '') => `<p class="${css}">${text(key)}</p>`;
  const heading = key => `<h3 class="subhead">${text(key)}</h3>`;
  const panel = (key, body) => `<section class="panel" id="${key}"><h2>${text(key)}</h2>${body}</section>`;
  const sources = (...names) => '<p class="source">' +
    names.map(name => link(data.files[name], name)).join(' · ') + '</p>';
  const caseLabel = c => t(c.label) + ' · ' + c.ann;
  const headLabel = head => ({official: t('official'), kp25d_v2: 'kp25d v2'})[head] ?? head;
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const [baseball, tennis] = data.cases;
  const [baseline] = data.controls;
  const state = {caseId: baseball.id, seed: 100, left: 'S25bF_rgb', right: 'S25bB_rgb', mode: 'full'};

  function number(n, digits) {
    const locale = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang];
    return n == null ? '—' : n.toLocaleString(locale, {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
  }

  function table(label, headers, rows, css = '') {
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${esc(label)}"><table>
      <caption class="sr-only">${esc(label)}</caption><thead><tr>${headers.map(h =>
        `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(([name, ...cells]) =>
        `<tr><th scope="row">${esc(name)}</th>${cells.map(cell => `<td>${cell}</td>`).join('')}</tr>`
      ).join('')}</tbody></table></div>`;
  }

  function comparisonRows(renderCell) {
    return data.comparison.map(([row, ...ids]) => [t(row), ...ids.map(id => id ? renderCell(id) : '—')]);
  }

  function groupCell(id, description) {
    return `<strong class="group-code">${esc(groups.get(id).short)}</strong>${description}`;
  }

  function comparisonHeaders() {
    return ['family', 'blackBox', 'blackF', 'baseB'].map(text);
  }

  function groupTables() {
    const batches = new Map();
    for (const {short, source} of data.groups) {
      if (!batches.has(source)) batches.set(source, []);
      batches.get(source).push(short);
    }
    return table(t('controls'), ['controls', 'spatial'].map(text),
      data.controls.map(id => [groups.get(id).short, text(id)]), 'prose') +
      table(t('groups'), comparisonHeaders(), comparisonRows(id => groupCell(id, text(id))), 'prose comparison') +
      heading('batch') + '<ul class="group-sources">' + [...batches].map(([source, names]) =>
        `<li>${esc(names.join(', '))} · <code>${esc(source)}</code>${source === data.batch ? '' : ' · ' + text('reused')}</li>`
      ).join('') + '</ul>';
  }

  function validationTable() {
    return table(t('validation'), ['head', 'validationInput', 'validation'].map(text), data.validation.map(({head, input, mse, source}) =>
      [head, text(input === 'all_black' ? 'blackF' : 'baseB'), link(source, number(mse, head.startsWith('S25a') ? 6 : 5))]));
  }

  function finalBoard(c) {
    const title = esc(caseLabel(c));
    const [width, height] = c.size;
    return `<figure>
      <h3>${title}</h3>
      <div class="board" tabindex="0" role="region" aria-label="${title}">
        <button type="button" class="media-button" data-image="${esc(c.final)}" aria-label="${title}">
          <img src="${esc(c.final)}" width="${width}" height="${height}" alt="${title}" loading="lazy" decoding="async">
        </button>
      </div>
      <figcaption>
        <div class="captions">${c.captions.map((key, i) =>
          `<p><strong>Seed ${data.seeds[i]}</strong>${text(key)}</p>`).join('')}</div>
        ${link(c.teacher, t('teacherImage'))}
      </figcaption>
    </figure>`;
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
      `<button id="gif-replay" type="button">${text('replay')}</button></div><div class="gif-grid" id="gifs"></div>`;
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

  function metricTables(c, field) {
    const isAngle = field === data.angle;
    const metric = t(isAngle ? 'angle' : 'oracleError');
    const title = caseLabel(c) + ' · ' + metric;
    function values(id) {
      const runs = groups.get(id).runs.filter(run => run.case === c.id);
      return esc(runs.map(run => number(run[field], isAngle ? 1 : 3)).join(' / ') + (isAngle ? '°' : ''));
    }
    return `<h3 class="subhead">${esc(title)} <small class="metric-name">${field}</small></h3>` +
      table(title, [text('controls'), 'Seed 100 / 101'],
        data.controls.map(id => [groups.get(id).short, values(id)])) +
      table(title, comparisonHeaders(), comparisonRows(id => groupCell(id, values(id))), 'comparison');
  }

  function scoreTable(title, scores, digits, unit = '') {
    return table(t(title), ['head', 'rectangular', 'all_black'].map(text), scores.map(([head, values]) =>
      [headLabel(head), ...values.map(n => esc(number(n, digits) + unit))]));
  }

  function swapTable() {
    const pair = text('donor') + ' / ' + text('recipient');
    const headers = [text('swapMetric'), ...['swapped', 'control', 'pooled'].map(key =>
      text(key) + '<br><small>' + pair + '</small>'), text('shift')];
    return table(t('swap'), headers, data.swap.map(({head, unit, swapped, control, pooled, shift}) => {
      const suffix = unit === '°' ? '°' : ' px';
      return [headLabel(head) + ' · ' + unit, ...[swapped, control, pooled].map(values =>
        esc(values.map(n => number(n, 1)).join(' / ') + suffix)), esc((shift > 0 ? '+' : '') + number(shift, 1) + suffix)];
    }), 'swap-values');
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    byId('contents').innerHTML = data.sections.map(key => link('#' + key, t(key))).join(' ');
    byId('report').innerHTML =
      panel('why', paragraph('background')) +
      panel('method', paragraph('training') + paragraph('validationNote') + heading('validation') +
        validationTable() + `<p>${link(data.pilot + '?lang=' + I.lang, t('pilotLink'))}</p>`) +
      panel('groups', paragraph('common') + groupTables() + sources('guidance_steps.json')) +
      panel('final', paragraph('boardNote', 'fine') + '<div class="boards">' +
        data.cases.map(finalBoard).join('') + '</div>' + paragraph('pilotCheck') + gallery()) +
      panel('metrics', paragraph('seeds', 'fine') + metricTables(baseball, data.error) +
        metricTables(baseball, data.angle) + metricTables(tennis, data.angle) + paragraph('tennisAngleNote') +
        sources('trajectories.csv')) +
      panel('offline', paragraph('coco') + heading('rgb') + scoreTable('rgb', data.cocoRgb, 4) + paragraph('cocoRgb') +
        heading('depth') + scoreTable('depth', data.cocoDepth, 1, '°') + paragraph('cocoDepth') +
        sources('coco_sparse_mse.csv', 'coco_depth.csv', 'coco_protocol.json') +
        heading('swap') + paragraph('swapMethod') + swapTable() + paragraph('shiftDefinition') + paragraph('swapFinding') +
        sources('latent_swap_depth.csv', 'latent_swap_rgb.csv', 'latent_swap_pairs.csv', 'latent_swap_donor_preference.csv') +
        `<p>${link(I.link('../20261207_readout_gallery_ws2/index.html#viewer'), t('galleryLink'))}</p>`) +
      panel('conclusion', '<ol class="findings">' + [1, 2, 3, 4, 5, 6].map(i =>
        '<li>' + text('find' + i) + '</li>').join('') + '</ol>') +
      panel('exceptions', paragraph('baseRun') + paragraph('parallelRun') + paragraph('monitorRun') +
        '<p class="source">' + data.exceptionFiles.map(url => link(url, url.split('/').at(-1))).join(' · ') + '</p>') +
      panel('appendix', paragraph('appendixNote') + metricTables(tennis, data.error));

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
      image.setAttribute('class', 'wide');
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
