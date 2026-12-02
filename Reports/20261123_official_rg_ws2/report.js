'use strict';
(() => {
  const D = window.RG_DATA, V = window.RG_STEP_DATA, I = window.I18N;
  const spec = window.RG_SPEC;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);
  const copy = (key, vars = {}) => val(window.RG_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]);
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
  const chartState = {...first, range: 'full', expanded: false};
  const viewerGroups = new Set(['B0', 'T4a', 'Z1n', 'O1', 'U1']);
  const stepState = {groups: D.groups.filter(g => viewerGroups.has(g.short)).map(g => g.id), step: 20};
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
    svFocus: ['1–50 步', 'Steps 1–50', 'Schritte 1–50']
  });

  function figure(item, title, lazy = true) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(item.path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(item.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + a(item.path, t('original')) + '</figcaption></figure>';
  }

  const machine = D.machine[2];
  const workstationKey = D.machine === 'ws1' ? 'Ws1' : 'Ws2';
  const sources = key => window.RG_SOURCES[key].map(([label, url]) => a(url, label)).join(' · ');

  function models() {
    const flow = [
      [C('input'), 'HybrIK', C('teacher'), C('raster') + ' / ' + C('depthMap')],
      ['SDXL · U-Net → ' + esc(I.term('readout')), 'Spatial · MSE', C('latentFlow')]
    ].map(row => '<div class="flow-line">' + row.map(item => '<span class="flow-box">' + item + '</span>')
      .join('<span class="flow-arrow" aria-hidden="true">→</span>') + '</div>').join('');
    const cards = window.RG_MODELS.map(m => '<article><h3>' + esc(m.name) + '</h3><p>' + esc(val(m.text)) +
      (m.url ? ' ' + a(m.url, m.name) : '') + '</p></article>').join('');
    const groups = D.groups.map(g => {
      const {target, update, step} = spec.groups[g.short];
      return [g.short, esc(val(target)), esc(val(update)), esc(step)];
    });
    return '<figure class="flow-chart" aria-label="' + C('models') + '">' + flow + '</figure><div class="model-grid">' +
      cards + '</div><h3>' + C('setup') + '</h3><p>' + C('prepare') + '</p><p>' + C('probe') + '</p><p>' + C('align') +
      '</p><h3>' + C('updates') + '</h3><p>' + C('adam') + ' ' + sources('adam') + '</p><p>' + C('normalization') +
      '</p><p>' + C('recurrence') + ' ' + sources('recurrence') + '</p><p>' + C('conditions', {machine}) + '</p>' +
      table([esc(t('group')), C('target'), C('updates'), C('steps')], groups, 'group-table') + '<p>' + C('indexing') + '</p>';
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
    const byShort = new Map(D.groups.map(g => [g.short, g]));
    const fmt = (group, field, digits, unit = '') =>
      byShort.get(group).withoutTennis[field].mean.toFixed(digits) + unit;
    const final = group => fmt(group, 'final_mask_error_diag', 4);
    const angle = (group, dimension) => fmt(group, 'step100_bone_' + dimension + '_deg', 1, '°');
    const values = {
      b0: final('B0'), o1: final('O1'), o1s: final('O1s'), o1s2d: angle('O1s', '2d'), o1s3d: angle('O1s', '3d'),
      t4a: final('T4a'), u1: final('U1'), u12d: angle('U1', '2d'), u13d: angle('U1', '3d'),
      u1rms: byShort.get('U1').metrics.total_guidance_update_rms.toFixed(2)
    };
    const visual = ['adamVisual', 'baseball' + workstationKey, 'recurseVisual'];
    return '<ul>' + visual.map(k => '<li>' + C(k) + '</li>').join('') + '</ul><p>' +
      C('adamNumbers' + workstationKey, values) + '</p><p>' + C('adamHypothesis') + '</p><p>' +
      C('recurseNumbers', values) + '</p>' + (D.machine === 'ws1' ? '<p>' + C('machineObservation') + '</p>' : '') +
      '<p class="report-lead"><strong>' + C('takeaway') + '</strong></p>';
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
      '<p class="source-path">' + C('raw') + ' · ' + D.raw.map(file => a(file, file.split('/').at(-1))).join(' · ') + '</p>';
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

  function drawUpdateChart() {
    const traces = D.groups.map(g => D.traces[key(chartState.case, chartState.seed, g.id)]);
    const detail = chartState.range === 'detail';
    const yMax = detail ? 0.025 : 0.6;
    const xLeft = 78, xRight = 768, yTop = 38, yBottom = 258;
    const x = step => xLeft + 9 + (step - 1) / 49 * (xRight - xLeft - 18);
    const y = rms => yBottom - Math.min(rms, yMax) / yMax * (yBottom - yTop);
    const ticks = Array.from({length: detail ? 6 : 7}, (_, i) => i * (detail ? 0.005 : 0.1));
    const grid = ticks.map(value => {
      const ty = y(value);
      const label = value === 0 ? '0' : value.toFixed(detail ? 3 : 1);
      return '<line class="grid-line" x1="' + xLeft + '" x2="' + xRight + '" y1="' + ty + '" y2="' + ty +
        '"></line><text text-anchor="end" x="' + (xLeft - 9) + '" y="' + (ty + 4) + '">' + label + '</text>';
    }).join('');
    const labels = [1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50].map(step =>
      '<text text-anchor="middle" x="' + x(step) + '" y="' + (yBottom + 20) + '">' + step + '</text>').join('');
    const series = D.groups.map((group, i) => {
      if (group.short === 'B0') {
        return '<line class="baseline" x1="' + xLeft + '" x2="' + xRight + '" y1="' + yBottom +
          '" y2="' + yBottom + '" stroke="' + group.color + '"></line>';
      }
      const trace = traces[i].filter(row => row.total <= yMax + 1e-6);
      const hollow = ['T4a', 'U1'].includes(group.short);
      const dense = ['O1', 'O1s', 'O2'].includes(group.short);
      const line = dense ? '<polyline class="update-line" stroke="' + group.color +
        '" points="' + trace.map(row => x(row.step) + ',' + y(row.total)).join(' ') + '"></polyline>' : '';
      const dots = trace.map(row => {
        const title = group.short + ' · ' + C('step') + ' ' + row.step + ' · ' + row.total.toFixed(5) +
          (row.passes.length === 1 ? '' : ' · ' + C('passes') + ' ' + row.passes.map(v => v.toFixed(5)).join(' + '));
        const radius = hollow ? 6 : dense ? 2.5 : 3;
        return '<circle class="update-point" cx="' + x(row.step) + '" cy="' + y(row.total) + '" r="' + radius +
          '" fill="' + (hollow ? 'none' : group.color) + '" stroke="' + group.color + '"><title>' + title + '</title></circle>';
      }).join('');
      return line + dots;
    }).join('');
    const legend = D.groups.map(g => '<span style="color:' + g.color + '">' + g.short + '</span>').join('');
    const indexed = traces.map(trace => new Map(trace.map(row => [row.step, row])));
    const rows = Array.from({length: 50}, (_, i) => {
      const step = i + 1;
      return [step, ...indexed.map((items, j) => {
        if (j === 0) return '0';
        const row = items.get(step);
        if (!row) return '—';
        const individual = row.passes.length > 1
          ? '<small>' + row.passes.map(value => value.toFixed(5)).join(' + ') + '</small>' : '';
        return row.total.toFixed(5) + individual;
      })];
    });
    $('update-chart-root').innerHTML = '<div class="update-key">' + legend + '</div><div class="update-scroll">' +
      '<svg class="update-chart" viewBox="0 0 800 311" role="img" aria-label="' + C('chart') + '">' +
      '<text x="16" y="21">' + C('axis') + '</text>' + grid + labels + series +
      '<text text-anchor="middle" x="423" y="301">' + C('step') + '</text></svg></div>' +
      '<details id="update-values" class="update-values"' + (chartState.expanded ? ' open' : '') + '><summary>' +
      C('values') + '</summary>' + table([C('step'), ...D.groups.map(g => g.short)], rows, 'metrics') + '</details>';
    $('update-values').addEventListener('toggle', event => { chartState.expanded = event.target.open; });
  }

  function figures() {
    const ranges = [['full', copy('allUpdates')], ['detail', copy('zoomUpdates')]];
    return '<h3>' + C('gifs') + '</h3><div class="controls">' + imageControls('gallery', gifState) +
      select('gallery-mode', t('mode'), Object.entries(formats).map(([id, label]) => [id, copy(label)]), gifState.mode) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div>' +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div><h3>' + C('chart') +
      '</h3><p>' + C('chartHelp') + '</p><div class="controls">' + imageControls('update', chartState) +
      select('update-range', copy('range'), ranges, chartState.range) + '</div><div id="update-chart-root"></div>';
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(D.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const sections = [
      ['models', models()], ['finalOverview', finalOverview()], ['conclusion', conclusion()], ['metrics', metrics()],
      ['figures', figures()], ['notes', '<p>' + C('sample') + '</p><p>' + C('reuse', D.provenance) + ' ' +
        C('reuse' + workstationKey) + '</p><p>' + C('tennisNote') + '</p>']
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + C(id) + '</h2>' + body + '</section>').join('');
    for (const [prefix, keys, state, update] of [
      ['gallery', ['case', 'seed', 'mode'], gifState, gallery], ['update', ['case', 'seed', 'range'], chartState, drawUpdateChart]
    ]) {
      for (const k of keys) $(prefix + '-' + k).addEventListener('change', event => {
        state[k] = event.target.value;
        update();
      });
    }
    $('replay-gifs').onclick = () => {
      $('gif-grid').querySelectorAll('img').forEach(img => {
        const src = img.getAttribute('src');
        img.removeAttribute('src');
        img.setAttribute('src', src);
      });
    };
    gallery();
    drawUpdateChart();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'rg-sv'});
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
