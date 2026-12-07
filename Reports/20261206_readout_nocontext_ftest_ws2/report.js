'use strict';
(() => {
  const {I18N: I, NOCONTEXT_REPORT: data} = window;
  const {t} = I;
  const byId = id => document.getElementById(id);
  const esc = input => String(input).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const link = (url, label) => `<a href="${esc(url)}">${esc(label)}</a>`;
  const paragraph = (key, css = '') => `<p class="${css}">${esc(t(key))}</p>`;
  const panel = (id, body) => `<section class="panel" id="${id}"><h2>${esc(t(id))}</h2>${body}</section>`;
  const caseLabel = c => `${t(c.label)} · ${c.ann}`;
  const groupMap = new Map(data.groups.map(group => [group.id, group]));
  const state = {caseId: data.cases[0].id, seed: data.seeds[1], index: data.steps.indexOf('040')};
  const locale = () => ({zh: 'zh-CN', en: 'en-GB', de: 'de-DE'})[I.lang];

  function number(value, digits) {
    return value == null ? '—' : value.toLocaleString(locale(), {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
  }

  function scrollTable(label, table, css = '') {
    return `<div class="table-scroll ${css}" tabindex="0" role="region" aria-label="${esc(label)}">${table}</div>`;
  }

  function imageLink(url, label, inside = '', extra = '') {
    return `<a href="${esc(url)}" data-image aria-label="${esc(label)}"${extra}>${inside}</a>`;
  }

  function thumb(url, label) {
    return imageLink(url, label, `<img src="${esc(url)}" width="160" height="160"
      alt="${esc(label)}" loading="lazy" decoding="async">`);
  }

  function groupTable() {
    const rows = data.pairs.map(([oldId, newId]) => `<tr>
      <th scope="row">${esc(oldId)}</th><td>${esc(t(oldId))}</td>
      <th class="pilot">${esc(newId)}</th><td>${esc(t(newId))}</td>
    </tr>`).join('');
    return scrollTable(t('groups'), `<table><thead><tr>
      <th scope="col">${esc(t('blackBox'))}</th><th scope="col">${esc(t('spatial'))}</th>
      <th scope="col" class="pilot">${esc(t('allBlack'))}</th><th scope="col">${esc(t('spatial'))}</th>
    </tr></thead><tbody>${rows}</tbody></table>`, 'prose');
  }

  function chart({head, series}) {
    const ticks = head === 'S25a' ? [0.0008, 0.0010, 0.0012, 0.0014, 0.0016]
      : [0.0330, 0.0335, 0.0340, 0.0345, 0.0350, 0.0355];
    const low = ticks[0];
    const high = ticks.at(-1);
    const [left, right, top, bottom] = [66, 538, 14, 170];
    const x = step => left + (step - 1000) * (right - left) / 9000;
    const y = value => bottom - (value - low) * (bottom - top) / (high - low);
    const palette = ['#28667d', '#a04d22', '#775496'];
    const grid = ticks.map(value => `<line class="trace-grid" x1="${left}" y1="${y(value)}" x2="${right}" y2="${y(value)}"/>
      <text class="trace-axis" x="${left - 8}" y="${y(value) + 4}" text-anchor="end">${number(value, 4)}</text>`).join('');
    const steps = [1000, 2000, 4000, 6000, 8000, 10000].map(step =>
      `<text class="trace-axis" x="${x(step)}" y="188" text-anchor="middle">${number(step, 0)}</text>`).join('');
    const curves = series.map(({id, points, ongoing}, i) =>
      `<polyline class="trace-line" stroke="${palette[i]}" ${ongoing ? 'stroke-dasharray="6 4"' : ''}
        points="${points.map(([step, val]) => `${x(step)},${y(val)}`).join(' ')}"/>
      ${points.map(([step, val]) => `<circle cx="${x(step)}" cy="${y(val)}" r="3" fill="${palette[i]}">
        <title>${id} · ${number(step, 0)} · ${number(val, 7)}</title></circle>`).join('')}`).join('');
    const legend = series.map(({id, ongoing, source}, i) =>
      `<a href="${esc(source)}"><span aria-hidden="true" class="key-line${ongoing ? ' dashed' : ''}"
        style="--series-color:${palette[i]}"></span>${id}${ongoing ? ' · ' + esc(t('inProgress')) : ''}</a>`).join('');
    return `<figure class="trace-chart">
      <h3>${head} · ${esc(t('validationScore'))}</h3>
      <svg viewBox="0 0 565 215" role="img" aria-label="${head} · ${esc(t('validationScore'))}">
        ${grid}${steps}${curves}
        <text class="trace-axis" x="302" y="208" text-anchor="middle">${esc(t('trainingSteps'))}</text>
      </svg><figcaption class="legend chart-legend">${legend}</figcaption>
    </figure>`;
  }

  function trainingTable() {
    const rows = data.training.map(({head, series}) => {
      const [[oldId, oldVal], [newId, newVal]] = series.map(({id, points}) => [id, points.at(-1)[1]]);
      const digits = head === 'S25a' ? 6 : 5;
      const difference = head === 'S25a' ? '+' + Math.round(100 * (newVal / oldVal - 1)) + '%' : t('same');
      return `<tr><th scope="row">${head}</th><td>${oldId} · ${number(oldVal, digits)}</td>
        <td>${newId} · ${number(newVal, digits)}</td><td>${esc(difference)}</td></tr>`;
    }).join('');
    return scrollTable(t('step10000'), `<table><caption>${esc(t('step10000'))}</caption><thead><tr>
      ${['family', 'blackBox', 'allBlack', 'change'].map(key => `<th scope="col">${esc(t(key))}</th>`).join('')}
      </tr></thead><tbody>${rows}</tbody></table>`, 'prose');
  }

  function finalBoard(c) {
    const {src, width, height} = c.board;
    const rectStyle = (column, row) => {
      // Tile positions in the source comparison PNG, in source pixels.
      const pct = (pixels, size) => (100 * pixels / size).toFixed(4) + '%';
      return `left:${pct(90 + 268 * column, width)};top:${pct(40 + 268 * row, height)};
        width:${pct(260, width)};height:${pct(260, height)}`;
    };
    const tiles = data.seeds.flatMap((seed, row) => data.groups.map(({id, short}, col) =>
      imageLink(c.runs[id][seed].final, `${caseLabel(c)} · ${short} · Seed ${seed}`, '',
        ` style="${rectStyle(col, row)}"`))).join('');
    const notes = c.label === 'baseball' ? ['baseball100', 'baseball101'] : ['tennisClean', 'tennisArtifacts'];
    return `<figure>
      <figcaption>${esc(caseLabel(c))}</figcaption>
      <div class="board" tabindex="0" role="region" aria-label="${esc(caseLabel(c))}">
        <div class="board-art"><img src="${esc(src)}" width="${width}" height="${height}"
          alt="${esc(t('final') + ' · ' + caseLabel(c))}" loading="lazy" decoding="async">${tiles}</div>
      </div>
      <ul class="final-notes">${notes.map(key => `<li>${esc(t(key))}</li>`).join('')}</ul>
    </figure>`;
  }

  function select(key, label, options) {
    return `<label for="view-${key}">${esc(label)}<select id="view-${key}">${options.map(([value, name]) =>
      `<option value="${esc(value)}"${state[key] === value ? ' selected' : ''}>${esc(name)}</option>`).join('')}
    </select></label>`;
  }

  const channelKeys = ['preview', 'rgb', 'depth'];

  function frameTable() {
    const headers = channelKeys.map(key => `<th scope="col">${esc(t(key))}</th>`).join('');
    return scrollTable(t('readouts'), `<table>
      <thead><tr>
        <th colspan="2" scope="colgroup" class="teacher pair-end">${esc(t('teacher'))}</th>
        <th colspan="3" scope="colgroup" class="pair-end">${esc(t('blackBox'))}</th>
        <th colspan="3" scope="colgroup" class="pilot">${esc(t('allBlack'))}</th>
      </tr><tr>
        <th class="teacher" scope="col">${esc(t('rgb'))}</th>
        <th class="teacher pair-end" scope="col">${esc(t('depth'))}</th>
        ${headers}${headers}
      </tr></thead><tbody id="frame-rows"></tbody>
    </table>`, 'frame-table');
  }

  function renderFrames() {
    const c = data.cases.find(entry => entry.id === state.caseId);
    const step = data.steps[state.index];
    const output = byId('view-step-label');
    output.textContent = step;
    byId('view-step').setAttribute('aria-valuetext', step);
    const teacher = ['rgb', 'depth'].map((key, i) => `<td class="teacher${i ? ' pair-end' : ''}">
      ${thumb(c.teacher[key], `${caseLabel(c)} · ${t('teacher')} · ${t(key)}`)}</td>`).join('');
    byId('frame-rows').innerHTML = data.pairs.map(([oldId, newId]) => `<tr>${teacher}${[oldId, newId].map((id, i) => {
      const run = c.runs[id][state.seed];
      const group = groupMap.get(id);
      return channelKeys.map((key, j) => {
        const prefix = group.channels[key];
        const css = i === 0 && j === 2 ? 'pair-end' : '';
        const label = `${id} · ${caseLabel(c)} · Seed ${state.seed} · ${step} · ${t(key)}`;
        return `<td class="${css}">${prefix ? thumb(`${run.frameRoot}/${prefix}_${step}.png`, label) : ''}
          ${j === 0 ? `<span class="group-name${i ? ' pilot' : ''}">${id}</span>` : ''}</td>`;
      }).join('');
    }).join('')}</tr>`).join('');
  }

  function renderMetrics() {
    const c = data.cases.find(entry => entry.id === state.caseId);
    const headers = data.metricSteps.map(() => data.fields.map(([field, label]) =>
      `<th scope="col">${esc(t(label))}<small class="metric-name">${field}</small></th>`).join('')).join('');
    const rows = data.groups.map(({id, short, pilot}) => {
      const run = c.runs[id][state.seed];
      const values = data.metricSteps.flatMap(step => run.metrics[step].map((n, i) =>
        `<td${n == null ? '' : ` title="${n}"`}>${number(n, data.fields[i][2])}</td>`)).join('');
      return `<tr><th scope="row"${pilot ? ' class="pilot"' : ''}>${esc(short)}</th>${values}</tr>`;
    }).join('');
    byId('readout-metrics').innerHTML = scrollTable(t('diagnostics'), `<table>
      <caption>${esc(caseLabel(c))} · Seed ${state.seed}</caption>
      <thead><tr><th scope="col" rowspan="2">${esc(t('group'))}</th>
        ${data.metricSteps.map(step => `<th scope="colgroup" colspan="3">${step}</th>`).join('')}
      </tr><tr>${headers}</tr></thead><tbody>${rows}</tbody>
    </table>`, 'metric-table');
  }

  function runSources() {
    return `<p class="source technical-sources"><strong>${esc(data.batch)}</strong> · ${data.cases.map(c =>
      `${esc(caseLabel(c))} (${link(c.protocol, 'protocol.json')} · ${link(c.complete, 'complete.json')})`).join(' · ')}</p>`;
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    byId('contents').innerHTML = data.sections.map(key => link('#' + key, t(key))).join('');
    byId('report').innerHTML =
      panel('why', paragraph('background') + paragraph('inputs')) +
      panel('groups', paragraph('setup') + groupTable() + paragraph('controlsNote', 'fine')) +
      panel('training', paragraph('validationNote') + `<div class="charts-grid">${data.training.map(chart).join('')}</div>` +
        trainingTable() + paragraph('prediction')) +
      panel('final', paragraph('boardNote', 'fine') + `<div class="final-cases">${data.cases.map(finalBoard).join('')}</div>`) +
      panel('readouts', paragraph('viewerNote') + `<div class="controls">
        ${select('caseId', t('case'), data.cases.map(c => [c.id, caseLabel(c)]))}
        ${select('seed', 'Seed', data.seeds.map(seed => [seed, seed]))}
        <label class="step-control" for="view-step"><span>${esc(t('step'))} · <output id="view-step-label" for="view-step"></output></span>
          <input type="range" id="view-step" min="0" max="${data.steps.length - 1}" step="1" value="${state.index}">
        </label></div>` + frameTable() + paragraph('interpretation') +
        `<h3 class="subhead">${esc(t('diagnostics'))}</h3>` + paragraph('metricsNote', 'fine') + '<div id="readout-metrics"></div>') +
      panel('conclusion', paragraph('conclusionScope', 'fine') + '<ol class="findings">' +
        [1, 2, 3, 4].map(i => `<li>${esc(t('find' + i))}</li>`).join('') + '</ol>') +
      panel('notes', paragraph('parallel') + paragraph('reuse') + runSources());
    byId('view-caseId').addEventListener('change', ({target}) => {
      state.caseId = target.value;
      renderFrames();
      renderMetrics();
    });
    byId('view-seed').addEventListener('change', ({target}) => {
      state.seed = Number(target.value);
      renderFrames();
      renderMetrics();
    });
    byId('view-step').addEventListener('input', ({target}) => {
      state.index = Number(target.value);
      renderFrames();
    });
    renderFrames();
    renderMetrics();
  }

  byId('report').addEventListener('click', event => {
    const anchor = event.target.closest('a[data-image]');
    if (!anchor || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const dialog = byId('image-dialog');
    if (typeof dialog.showModal !== 'function') return;
    event.preventDefault();
    const url = anchor.getAttribute('href');
    const label = anchor.getAttribute('aria-label');
    const image = byId('dialog-image');
    image.alt = label;
    image.src = url;
    byId('dialog-original').href = url;
    byId('dialog-title').textContent = label;
    dialog.showModal();
  });
  I.onChange(render);
  render();
})();
