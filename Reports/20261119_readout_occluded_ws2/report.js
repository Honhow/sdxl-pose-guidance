'use strict';
(() => {
  const D = window.READOUT_DATA, V = window.READOUT_STEP_DATA, I = window.I18N;
  const spec = window.READOUT_SPEC;
  const $ = id => document.getElementById(id);
  const t = I.t, val = I.value;
  const esc = value => String(value).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const tr = (key, vars = {}) => esc(val(window.READOUT_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]));
  const name = c => val(c.label) + ' · ' + c.ann;
  const link = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const reportLink = (url, label) => link(I.link(url), label);
  const runKey = (c, seed, g) => [c, seed, g].join('|');
  const state = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const stepState = {groups: D.groups.slice(0, 4).map(g => g.id), step: 1};
  const pending = new Map();
  let viewer;

  V.loadCase = id => {
    if (V.trajectories[runKey(id, D.seeds[0], D.groups[0].id)]) return Promise.resolve();
    if (!pending.has(id)) {
      pending.set(id, new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = V.caseFiles[id];
        script.onload = resolve;
        script.onerror = () => { pending.delete(id); script.remove(); reject(new Error(script.src)); };
        document.head.appendChild(script);
      }));
    }
    return pending.get(id);
  };
  for (const [key, value] of Object.entries({
    chooseGroups: window.READOUT_TEXT.chooseGroups, svFocus: D.focusLabel,
    svCurrentLayers: window.READOUT_TEXT.svLayersNote, svLegend: window.READOUT_TEXT.svLegend
  })) {
    window.REPORT_TEXT[key] = ['zh', 'en', 'de'].map(lang => value[lang]);
  }

  function table(head, rows, className) {
    return '<div class="table-scroll"><table class="' + className + '"><thead><tr>' +
      head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
      rows.map(([label, ...cells]) => '<tr><th scope="row">' + label + '</th>' +
        cells.map(cell => '<td>' + cell + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
  }

  function modelIntro() {
    const cards = [...D.models, ...window.READOUT_METHODS].map(m => '<article><h3>' +
      (m.url ? link(m.url, m.name) : esc(m.name)) + '</h3><p>' + esc(val(m.text)) + '</p></article>');
    const flow = [
      [tr('input'), 'SDXL · U-Net', tr('preview'), 'HybrIK'],
      ['U-Net → ' + esc(I.term('readout')) + ' + ' + tr('raster'), 'Spatial', tr('latent')],
      ['HybrIK + ' + tr('quaternions'), 'Direct', tr('latent')]
    ].map(row => '<div class="flow-line">' +
      row.map(item => '<span class="flow-box">' + item + '</span>')
        .join('<span class="flow-arrow" aria-hidden="true">→</span>') + '</div>').join('');
    return '<div class="model-grid">' + cards.join('') + '</div><figure class="flow-chart" aria-label="' + tr('models') +
      '">' + flow + '</figure><p>' + tr('teachers', {batch: D.targetBatch}) + '</p><p>' +
      tr('steps', {steps: D.steps.join(', ')}) + '</p>' +
      table([esc(t('group')), tr('method')], D.groups.map(g => ['<code>' + esc(g.id) + '</code>', esc(val(g.desc))]), 'group-table');
  }

  function finalOverview() {
    const rows = D.cases.flatMap(c => {
      const {size: [imageWidth], mask: [left, top, right, bottom]} = D.crops[c.id];
      const width = right - left, height = bottom - top;
      const imageStyle = 'width:' + (100 * imageWidth / width) + '%;left:' +
        (-100 * left / width) + '%;top:' + (-100 * top / height) + '%';
      return D.seeds.map(seed => {
        const label = name(c) + ' · ' + t('seed') + ' ' + seed;
        const cells = D.groups.map(g => {
          const file = esc(D.media[runKey(c.id, seed, g.id)].final);
          const title = esc(label + ' · ' + g.short);
          return '<button type="button" class="media-button final-crop" style="--crop-ratio:' + width / height +
            '" data-zoom="' + file + '" data-title="' + title + '" aria-label="' + title + ' · ' +
            esc(t('original')) + '"><img src="' + file + '" loading="lazy" alt="" style="' + imageStyle + '"></button>';
        });
        return [esc(name(c)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>', ...cells];
      });
    });
    return '<p>' + tr('finalNote') + '</p>' +
      table([esc(t('image')), ...D.groups.map(g => esc(g.short))], rows, 'final-overview');
  }

  function findings() {
    const values = Object.fromEntries(D.groups.map(g => [g.short, g.metrics.final_mask_error_diag.toFixed(4)]));
    return '<p>' + tr('visual') + '</p><p>' + tr('error', values) + '</p><p>' + tr('visible') + ' ' +
      reportLink(D.links.split, 'split_spatial · ws2') + '</p><p>' + tr('direct') + '</p><p>' +
      tr('reference', {value: D.reference.toFixed(4)}) + ' ' + reportLink(D.links.t4, 'T4 · ws1') + '</p>';
  }

  function metrics() {
    const head = spec.fields.map(f =>
      '<span title="' + esc(f.id + ' · ' + val(f.definition)) + '">' + esc(val(f.label)) + '</span>');
    const rows = D.groups.map(g => [esc(g.short), ...spec.fields.map(f => {
      const value = g.metrics[f.id];
      return value === null ? '—' : value.toFixed(f.digits) + f.unit + ' <small>(' + g.metric_n[f.id] + ')</small>';
    })]);
    return '<p>' + tr('metricNote') + '</p>' + table([esc(t('group')), ...head], rows, 'metrics');
  }

  function select(key, label, options) {
    const items = options.map(([value, title]) => '<option value="' + esc(value) + '"' +
      (String(value) === String(state[key]) ? ' selected' : '') + '>' + esc(title) + '</option>');
    return '<label>' + esc(label) + '<select id="gallery-' + key + '">' + items.join('') + '</select></label>';
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const file = esc(D.media[runKey(state.case, state.seed, g.id)][state.mode]);
      const title = esc(g.short + ' · ' + t(state.mode));
      return '<figure><button type="button" class="media-button" data-zoom="' + file + '" data-title="' + title +
        '"><img src="' + file + '" alt="' + title + '"></button><figcaption>' + title + ' · ' +
        link(D.media[runKey(state.case, state.seed, g.id)][state.mode], t('original')) + '</figcaption></figure>';
    }).join('');
  }

  function curves() {
    const width = 500, height = 220, left = 65, right = 16, top = 14, bottom = 49;
    const axis = height - bottom;
    const moments = ['before', 'after'];
    const values = Object.values(D.curves).flatMap(rows => rows.flatMap(p => [p.before, p.after]));
    const low = Math.min(...values), high = Math.max(...values);
    const padding = (high - low) * 0.08;
    const min = Math.max(0, low - padding), max = high + padding;
    const x = step => left + (step - 1) / (D.steps.at(-1) - 1) * (width - left - right);
    const y = loss => axis - (loss - min) / (max - min) * (axis - top);
    const grid = Array.from({length: 5}, (_, i) => {
      const value = min + (max - min) * i / 4;
      return '<line x1="' + left + '" x2="' + (width - right) + '" y1="' + y(value) + '" y2="' + y(value) +
        '" stroke="#dfe7ea"/><text x="' + (left - 7) + '" y="' + (y(value) + 4) + '" text-anchor="end">' +
        value.toFixed(4) + '</text>';
    }).join('');
    const ticks = D.steps.map((step, i) => '<text x="' + x(step) + '" y="' + (axis + (i % 2 ? 28 : 15)) +
      '" text-anchor="middle">' + step + '</text>').join('');
    const chart = g => {
      const rows = D.curves[g.id];
      const title = esc(g.short) + ' · MSE';
      const lines = moments.map((moment, i) => {
        const color = i ? '#187a6c' : '#476888';
        const points = rows.map(p => x(p.step) + ',' + y(p[moment])).join(' ');
        return '<polyline points="' + points + '" fill="none" stroke-width="2" stroke="' + color +
          '" ' + (i ? '' : 'stroke-dasharray="5 4"') + '/>' + rows.map(p =>
          '<circle cx="' + x(p.step) + '" cy="' + y(p[moment]) + '" r="' + (i ? 3 : 4) + '" fill="' +
          (i ? color : 'white') + '" stroke="' + color + '"><title>' + esc(t('denoiseStep')) + ' ' + p.step +
          ' · ' + tr(moment) + ' ' + p[moment].toFixed(6) + '</title></circle>').join('');
      }).join('');
      return '<article class="curve-card"><h4>' + title + '</h4><svg viewBox="0 0 ' + width + ' ' + height +
        '" role="img" aria-label="' + title + ' · ' + tr('curves') + '">' + grid + lines +
        '<path d="M' + left + ' ' + top + 'V' + axis + 'H' + (width - right) + '" fill="none" stroke="#6b7d82"/>' +
        ticks + '<text x="' + width / 2 + '" y="' + (height - 2) + '" text-anchor="middle">' +
        esc(t('denoiseStep')) + '</text></svg></article>';
    };
    return '<p>' + tr('curvesNote') + '</p><div class="chart-legend"><span class="line-before">' + tr('before') +
      '</span><span class="line-after">' + tr('after') + '</span></div><div class="curves">' +
      D.groups.filter(g => D.curves[g.id]).map(chart).join('') + '</div>';
  }

  function figures() {
    return '<h3>' + tr('gifs') + '</h3><div class="controls">' +
      select('case', t('image'), D.cases.map(c => [c.id, name(c)])) +
      select('seed', t('seed'), D.seeds.map(seed => [seed, seed])) +
      select('mode', t('mode'), ['full', 'steps040-060'].map(mode => [mode, t(mode)])) +
      '<button id="replay-gifs" type="button">' + t('replay') + '</button></div>' +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div>' +
      '<h3>' + tr('viewer') + '</h3><div id="step-viewer-root"></div><h3>' + tr('curves') + '</h3>' + curves();
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch + ' · ' + val(window.READOUT_TEXT.runs);
    const sections = [
      ['models', modelIntro()], ['finalOverview', finalOverview()], ['conclusion', findings()],
      ['metrics', metrics()], ['figures', figures()], ['notes', '<p>' + tr('joints') + '</p><p>' +
        tr('baseline', {baseline: D.baseline}) + '</p>']
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + tr(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + tr(id) + '</h2>' + body + '</section>').join('');
    for (const key of ['case', 'seed', 'mode']) {
      $('gallery-' + key).addEventListener('change', e => { state[key] = e.target.value; gallery(); });
    }
    $('replay-gifs').addEventListener('click', gallery);
    gallery();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'readout-sv'});
    window.REPORT_READY = true;
  }

  $('report').addEventListener('click', event => {
    const button = event.target.closest('[data-zoom]');
    if (!button) return;
    const {title, zoom} = button.dataset;
    $('dialog-title').textContent = title;
    $('dialog-image').alt = title;
    $('dialog-image').src = zoom;
    $('dialog-original').href = zoom;
    $('image-dialog').showModal();
  });
  $('close-dialog').addEventListener('click', () => $('image-dialog').close());
  $('image-dialog').addEventListener('close', () => $('dialog-image').removeAttribute('src'));
  I.onChange(render);
  render();
})();
