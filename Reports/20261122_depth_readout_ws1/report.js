'use strict';
(() => {
  const D = window.DEPTH_DATA, V = window.DEPTH_STEP_DATA, I = window.I18N;
  const spec = window.DEPTH_SPEC;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);
  const copy = (key, vars = {}) => val(window.DEPTH_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]);
  const C = (key, vars) => esc(copy(key, vars));
  const name = c => val(c.label) + ' · ' + c.ann;
  const a = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const key = (...parts) => parts.join('|');
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
      '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const first = {case: D.cases[0].id, seed: D.seeds[0]};
  const gifState = {...first, mode: 'full'};
  const lossState = {...first, group: D.groups.find(g => g.short === 'Z1n').id, expanded: false};
  const stepState = {groups: D.groups.map(g => g.id), step: 20};
  const formats = {full: 'full', nrdf_teacher: 'teacherGif', 'steps040-060': 'middle'};
  const media = new Map(D.media.map(m => [key(m.case, m.seed, m.group, m.kind), m]));
  const pending = new Map();
  let viewer;

  V.loadCase = id => {
    if (V.trajectories[key(id, D.seeds[0], D.groups[0].id)]) return Promise.resolve();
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
  Object.assign(window.REPORT_TEXT, {
    chooseGroups: ['选择组别', 'Choose groups', 'Gruppen wählen'],
    svFocus: ['5–50 步', 'Steps 5–50', 'Schritte 5–50']
  });

  function figure(item, title, lazy = true) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(item.path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(item.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + a(item.path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const flow = [
      [C('input'), 'HybrIK', C('teacher'), C('raster') + ' / ' + C('depthMap')],
      ['SDXL · U-Net → ' + esc(I.term('readout')), 'Spatial · MSE', C('latentFlow')]
    ].map(row => '<div class="flow-line">' + row.map(item => '<span class="flow-box">' + item + '</span>')
      .join('<span class="flow-arrow" aria-hidden="true">→</span>') + '</div>').join('');
    const cards = window.DEPTH_MODELS.map(m => '<article><h3>' + esc(m.name) + '</h3><p>' + esc(val(m.text)) +
      (m.url ? ' ' + a(m.url, m.name) : '') + '</p></article>').join('');
    const checks = D.checks.map(item => figure(item, name(D.cases.find(c => c.id === item.case)) +
      ' · ' + t('seed') + ' ' + item.seed)).join('');
    const groups = D.groups.map(g => [esc(g.short), esc(val(g.desc)),
      V.groups.find(group => group.id === g.id).steps.length ? '5, 10, …, 50' : '—']);
    return '<figure class="flow-chart" aria-label="' + C('models') + '">' + flow + '</figure><div class="model-grid">' +
      cards + '</div><h3>' + C('setup') + '</h3><p>' + C('prepare') + '</p><p>' + C('probe') + '</p><p>' + C('align') + '</p>' +
      '<h4>' + C('checks') + '</h4><p>' + C('checksNote') + '</p><div class="gallery-scroll"><div class="four-grid three-grid">' +
      checks + '</div></div><h3>' + C('batch') + '</h3><p>' + C('conditions') + '</p>' +
      table([esc(t('group')), C('method'), C('steps')], groups, 'group-table') +
      '<p>' + C('normalization') + '</p>';
  }

  function finalOverview() {
    const rows = D.cases.flatMap(c => {
      const {size: [imageWidth], mask: [left, top, right, bottom]} = D.finalCrops[c.id];
      const width = right - left, height = bottom - top;
      const imageStyle = 'width:' + 100 * imageWidth / width + '%;left:' +
        -100 * left / width + '%;top:' + -100 * top / height + '%';
      return D.seeds.map(seed => {
        const label = name(c) + ' · ' + t('seed') + ' ' + seed;
        const cells = D.groups.map(g => {
          const path = esc(media.get(key(c.id, seed, g.id, 'final')).path);
          const title = esc(label + ' · ' + g.short);
          return '<button type="button" class="media-button final-crop" style="--crop-ratio:' + width / height +
            '" data-zoom="' + path + '" data-title="' + title + '" aria-label="' + title + ' · ' +
            esc(t('original')) + '"><img src="' + path + '" loading="lazy" alt="" style="' + imageStyle + '"></button>';
        });
        return [esc(name(c)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>', ...cells];
      });
    });
    return '<p>' + C('finalOverviewNote') + '</p>' +
      table([esc(t('image')), ...D.groups.map(g => g.short)], rows, 'final-overview');
  }

  function conclusion() {
    return '<p class="depth-lead"><strong>' + C('equivalent') + '</strong></p><p>' +
      C('dominance', D.findings.checked) + '</p><ul>' +
      ['baseball', 'womensTennis', 'tennis'].map(k => '<li>' + C(k) + '</li>').join('') +
      '</ul><p>' + C('why') + '</p><p>' + C('tennisReadout') + '</p><p>' + C('numbers', D.findings.numbers) +
      '</p><p><strong>' + C('takeaway') + '</strong></p><p>' + C('updates', D.findings.numbers) + '</p>';
  }

  function metrics() {
    const number = (value, n, field) => Number.isFinite(value)
      ? value.toFixed(field.digits) + field.unit + ' <small>(' + n + ')</small>' : '—';
    const rows = spec.fields.map(f => {
      const label = '<span title="' + esc(f.id + ' · ' + val(f.definition)) + '">' + esc(val(f.label)) + '</span>';
      const cells = D.groups.map(g => {
        const all = number(g.metrics[f.id], g.metric_n[f.id], f);
        if (!f.subsets) return all;
        const part = g.withoutTennis[f.id];
        return all + '<span class="subset">/ ' + number(part.mean, part.n, f) + '</span>';
      });
      return [label, ...cells];
    });
    return '<p>' + C('metricNote') + '</p>' +
      table([C('metrics'), ...D.groups.map(g => g.short)], rows, 'metrics') +
      D.raw.map((files, i) => '<p class="source-path">' + C('raw', {round: i + 1}) + ' · ' +
        files.map(file => a(file, file.split('/').at(-1))).join(' · ') + '</p>').join('');
  }

  function imageControls(prefix, state) {
    return select(prefix + '-case', t('image'), D.cases.map(c => [c.id, name(c)]), state.case) +
      select(prefix + '-seed', t('seed'), D.seeds.map(seed => [seed, seed]), state.seed);
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const item = media.get(key(gifState.case, gifState.seed, g.id, gifState.mode));
      return figure(item, g.short + ' · ' + copy(formats[gifState.mode]), false);
    }).join('');
  }

  const terms = [
    {id: 'pose', label: 'poseLoss', color: '#6744a0'},
    {id: 'depth', label: 'depthLoss', color: '#16736a'}
  ];

  function drawLossChart() {
    const trace = D.traces[key(lossState.case, lossState.seed, lossState.group)];
    const series = terms.filter(term => Number.isFinite(trace[0][term.id + '_before']));
    const values = series.flatMap(term => trace.flatMap(row => [row[term.id + '_before'], row[term.id + '_after']]));
    const xLeft = 84, xRight = 784, yTop = 42, yBottom = 248;
    const lo = Math.floor(Math.log10(Math.min(...values)));
    const hi = Math.max(lo + 1, Math.ceil(Math.log10(Math.max(...values))));
    const y = value => yTop + (hi - Math.log10(value)) / (hi - lo) * (yBottom - yTop);
    const x = i => xLeft + (i + 0.5) / trace.length * (xRight - xLeft);
    const grid = Array.from({length: hi - lo + 1}, (_, i) => {
      const exponent = hi - i, tick = 10 ** exponent, ty = y(tick);
      return '<line class="grid-line" x1="' + xLeft + '" x2="' + xRight + '" y1="' + ty + '" y2="' + ty +
        '"></line><text text-anchor="end" x="' + (xLeft - 9) + '" y="' + (ty + 4) + '">' + tick + '</text>';
    }).join('');
    const ticks = trace.map((r, i) => '<line class="step-tick" x1="' + x(i) + '" x2="' + x(i) + '" y1="' +
      yBottom + '" y2="' + (yBottom + 5) + '"></line><text text-anchor="middle" x="' + x(i) +
      '" y="' + (yBottom + 21) + '">' + r.step + '</text>').join('');
    const lines = series.map(term => {
      const points = trace.flatMap((row, i) => ['before', 'after'].map((phase, p) => ({
        x: x(i) + (p ? 7 : -7), value: row[term.id + '_' + phase], phase, step: row.step
      })));
      const line = points.map(p => p.x + ',' + y(p.value)).join(' ');
      const markers = points.map(p => '<circle class="loss-marker" cx="' + p.x + '" cy="' + y(p.value) +
        '" r="4" stroke="' + term.color + '" fill="' + (p.phase === 'before' ? '#fff' : term.color) +
        '"><title>' + C(term.label) + ' · ' + p.step + ' · ' + C(p.phase) + ' · ' + p.value.toPrecision(5) + '</title></circle>').join('');
      return '<polyline class="loss-line" stroke="' + term.color + '" points="' + line + '"></polyline>' + markers;
    }).join('');
    const legend = series.map(term => '<span style="color:' + term.color + '">' + C(term.label) + '</span>').join('');
    const lossValue = value => Number.isFinite(value) ? value.toPrecision(5) : '—';
    const rows = trace.map(r => [r.step, ...series.flatMap(term => [lossValue(r[term.id + '_before']), lossValue(r[term.id + '_after'])])]);
    const head = [C('step'), ...series.flatMap(term => ['before', 'after'].map(phase => C(term.label) + ' · ' + C(phase)))];
    $('loss-chart-root').innerHTML = '<div class="loss-key">' + legend + '</div><div class="loss-scroll">' +
      '<svg class="loss-chart" viewBox="0 0 820 302" role="img" aria-label="' + C('losses') + '">' +
      '<text x="16" y="21">' + C('logAxis') + '</text>' + grid + ticks + lines +
      '<text text-anchor="middle" x="434" y="294">' + C('step') + '</text></svg></div>' +
      '<details id="loss-values" class="loss-values"' + (lossState.expanded ? ' open' : '') + '><summary>' +
      C('values') + '</summary>' + table(head, rows, 'metrics') + '</details>';
    $('loss-values').addEventListener('toggle', event => { lossState.expanded = event.target.open; });
  }

  function figures() {
    return '<h3>' + C('gifs') + '</h3><div class="controls">' + imageControls('gallery', gifState) +
      select('gallery-mode', t('mode'), Object.entries(formats).map(([id, label]) => [id, copy(label)]), gifState.mode) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div>' +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div><h3>' + C('losses') +
      '</h3><p>' + C('lossHelp') + '</p><div class="controls">' + imageControls('loss', lossState) +
      select('loss-group', t('group'), D.groups.slice(1).map(g => [g.id, g.short]), lossState.group) +
      '</div><div id="loss-chart-root"></div>';
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch + ' · 2× RTX 4090';
    const sections = [
      ['models', models()], ['finalOverview', finalOverview()], ['conclusion', conclusion()], ['metrics', metrics()],
      ['figures', figures()], ['notes', '<p>' + C('sample') + '</p><p>' + C('reuse', D.provenance) +
        '</p><p>' + C('transfer', D.findings.checked) + '</p>']
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + C(id) + '</h2>' + body + '</section>').join('');
    for (const [prefix, keys, state, update] of [
      ['gallery', ['case', 'seed', 'mode'], gifState, gallery], ['loss', ['case', 'seed', 'group'], lossState, drawLossChart]
    ]) {
      for (const k of keys) $(prefix + '-' + k).addEventListener('change', e => { state[k] = e.target.value; update(); });
    }
    $('replay-gifs').onclick = () => {
      $('gif-grid').querySelectorAll('img').forEach(img => {
        const src = img.getAttribute('src');
        img.removeAttribute('src');
        img.setAttribute('src', src);
      });
    };
    gallery();
    drawLossChart();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'depth-sv'});
    window.REPORT_READY = true;
  }

  $('report').addEventListener('click', event => {
    const button = event.target.closest('[data-zoom]');
    if (!button) return;
    $('dialog-title').textContent = button.dataset.title;
    $('dialog-image').alt = button.dataset.title;
    $('dialog-image').src = button.dataset.zoom;
    $('dialog-original').href = button.dataset.zoom;
    $('image-dialog').showModal();
  });
  $('close-dialog').addEventListener('click', () => $('image-dialog').close());
  $('image-dialog').addEventListener('close', () => $('dialog-image').removeAttribute('src'));
  I.onChange(render);
  render();
})();
