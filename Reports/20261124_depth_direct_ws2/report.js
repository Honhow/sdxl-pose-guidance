'use strict';
(() => {
  const D = window.DIRECT_DATA, V = window.DIRECT_STEP_DATA, I = window.I18N;
  const spec = window.DIRECT_SPEC;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);
  const copy = (key, vars = {}) => val(window.DIRECT_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]);
  const C = (key, vars) => esc(copy(key, vars));
  const name = c => val(c.label) + ' · ' + c.ann;
  const link = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const csvLinks = files => files.map(file => {
    const parts = file.split('/');
    return link(file, parts.at(-1) === 'probe_steps.csv' ? parts.slice(-2).join('/') : parts.at(-1));
  }).join(' · ');
  const key = (...parts) => parts.join('|');
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
      '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const gifState = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const defaultGroups = new Set(['B0', 'Z1n', 'ZD1n_seq', 'ZD1n_joint', 'ZM1n_moving']);
  const stepState = {groups: D.groups.filter(g => defaultGroups.has(g.short)).map(g => g.id), step: 25};
  const formats = {full: 'full', nrdf_teacher: 'teacherGif', 'steps040-060': 'middle'};
  const media = new Map(D.media.map(m => [key(m.case, m.seed, m.group, m.kind), m]));
  const cases = new Map(D.cases.map(c => [c.id, c]));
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
      esc(title) + ' · ' + link(item.path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const flow = [
      [C('input'), 'HybrIK', 'NRDF', C('teacher')],
      [C('denoise'), C('readouts'), C('spatial')],
      [C('denoise'), C('rgb'), 'HybrIK', C('direct')],
      [C('denoise'), C('kpProbe'), C('fit')],
      [C('finalRgb'), C('evaluation')]
    ].map(row => '<div class="flow-line">' + row.map(item => '<span class="flow-box">' + item + '</span>')
      .join('<span class="flow-arrow" aria-hidden="true">→</span>') + '</div>').join('');
    const cards = window.DIRECT_MODELS.map(([title, body]) =>
      '<article><h3>' + esc(typeof title === 'string' ? title : val(title)) + '</h3><p>' + esc(val(body)) + '</p></article>').join('');
    const groups = D.groups.map(g => {
      const {target, update} = spec.groups[g.short];
      const batch = '<small>' + esc(g.source_batch) + '</small>';
      return [g.short, esc(val(target)), esc(val(update)), esc(g.station) + batch];
    });
    return '<figure class="flow-chart" aria-label="' + C('models') + '">' + flow + '</figure><div class="model-grid">' +
      cards + '</div><p>' + C('setup') + '</p>' +
      table([esc(t('group')), C('target'), C('update'), C('source')], groups, 'group-table');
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
    return '<p>' + C('finalNote') + '</p>' + table([esc(t('image')), ...D.groups.map(g => g.short)], rows, 'final-overview');
  }

  function conclusion() {
    const byShort = new Map(D.groups.map(g => [g.short, g]));
    const fmt = (group, field, digits) => byShort.get(group).withoutTennis[field].mean.toFixed(digits);
    const values = {
      z3: fmt('Z1n', 'step100_bone_3d_deg', 1), seq3: fmt('ZD1n_seq', 'step100_bone_3d_deg', 1),
      jointFinal: fmt('ZD1n_joint', 'final_mask_error_diag', 4), moving2: fmt('ZM1n_moving', 'step100_bone_2d_deg', 1)
    };
    return '<p>' + ['seqResult', 'jointResult', 'movingResult'].map(id => C(id, values)).join(' ') +
      '</p><p>' + C('probeResult') + ' ' + C('nextResult') + '</p>';
  }

  function metrics() {
    const rows = spec.fields.map(field => [
      '<span title="' + esc(field.id + ' · ' + val(field.definition)) + '">' + esc(val(field.label)) + '</span>',
      ...D.groups.map(g => g.withoutTennis[field.id].mean.toFixed(field.digits) + field.unit)
    ]);
    return '<p>' + C('metricNote') + '</p>' + table([C('metrics'), ...D.groups.map(g => g.short)], rows, 'metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + csvLinks(D.metricFiles) + '</p>';
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const item = media.get(key(gifState.case, gifState.seed, g.id, gifState.mode));
      return figure(item, g.short + ' · ' + copy(formats[gifState.mode]), false);
    }).join('');
  }

  function rawReadouts() {
    const grids = D.readoutGrids.map(grid =>
      figure(grid, [name(cases.get(grid.case)), 'B0', t('seed') + ' ' + grid.seed].join(' · '))).join('');
    const observations = ['rawPose', 'rawDepth', 'rawKeypoints'].map(id => C(id)).join(' ');
    const training = ['keypointTraining', 'keypointTiming', 'keypointPeaks', 'keypointDomain'].map(id => C(id)).join(' ');
    return '<h3 id="raw-readouts">' + C('rawReadouts') + '</h3><p>' + C('rawGridKey') + '</p>' +
      '<div class="probe-grid readout-grids">' + grids + '</div><p>' + observations + '</p><p>' + C('rawTakeaway') + '</p>' +
      '<h3 id="keypoint-failure">' + C('keypointFailure') + '</h3><p>' + training + '</p><p>' + C('keypointTakeaway') + '</p>';
  }

  function renderFittingResults() {
    const degrees = new Intl.NumberFormat(I.lang, {maximumFractionDigits: 1});
    const rows = [
      ['P, I2', 5, 50, [2.1, 18, 30, 54]],
      ['P, I2', 55, 100, [1.9, 17, 13, 42]],
      ['PD, I1', 5, 50, [2.4, 7, null, 75]]
    ].map(([variant, first, last, angles]) => [variant + ' · ' + C('renderStepRange', {first, last}),
      ...angles.map(angle => angle === null ? '—' : degrees.format(angle) + '°')]);
    const head = ['renderVariant', 'visible2d', 'visible3d', 'occluded2d', 'occluded3d'].map(id => C(id));
    const compare = '<a class="readout-3d-link" href="' + esc(D.viewer3d) +
      '" target="_blank" rel="noopener">' + C('open3d') + '</a>';
    return '<h3 id="render-fitting">' + C('renderResults') + '</h3><p>' + C('renderTableNote') + '</p>' +
      table(head, rows, 'metrics probe-metrics') + '<p>' + C('renderSensitivity') + '</p><p>' +
      ['renderVisible', 'renderOccluded', 'renderDepth'].map(id => C(id)).join(' ') + '</p>' +
      '<p class="source-path">' + C('raw') + ' · ' + csvLinks(D.renderFiles) + '</p>' +
      '<p>' + compare + ' · ' + C('help3d') + '</p>';
  }

  function probeChecks() {
    const panels = D.probes.map(p => figure(p, copy('probeCaption', {
      source: copy(p.source), image: name(cases.get(p.case)), seed: p.seed, step: p.step
    }))).join('');
    const head = D.probeCases.flatMap(id => ['kp', 'r3'].map(source => esc(val(cases.get(id).label)) + '<small>' + C(source) + '</small>'));
    const pixels = new Intl.NumberFormat(I.lang, {minimumFractionDigits: 1, maximumFractionDigits: 1});
    const rows = D.probeBands.map(band => [band.label, ...band.results.flatMap(pair => pair.map(({median, n, total}) =>
      '<span title="' + n + ' / ' + total + '">' + pixels.format(median) + '</span>'))]);
    return '<h3>' + C('probes') + '</h3><p>' + C('probeNote') + '</p><div class="probe-grid">' + panels +
      '</div><p>' + C('probeObservation') + '</p><h3>' + C('probeComparison') + '</h3><p>' + C('probeTableNote') + '</p>' +
      table([C('steps'), ...head], rows, 'metrics probe-metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + csvLinks(D.probeFiles) + '</p>' + rawReadouts() + renderFittingResults();
  }

  function figures() {
    return '<h3>' + C('gifs') + '</h3><div class="controls">' +
      select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), gifState.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), gifState.seed) +
      select('gallery-mode', t('mode'), Object.entries(formats).map(([id, label]) => [id, copy(label)]), gifState.mode) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div>' +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div>' + probeChecks();
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const issues = ['memoryIssue', 'probeIssue', 'downloadIssue'].map(id => '<li>' + C(id) + '</li>').join('');
    const sections = [
      ['models', models()], ['finalOverview', finalOverview()], ['conclusion', conclusion()], ['metrics', metrics()],
      ['figures', figures()], ['notes', '<ul>' + issues + '</ul>']
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + C(id) + '</h2>' + body + '</section>').join('');
    for (const k of ['case', 'seed', 'mode']) $('gallery-' + k).addEventListener('change', event => {
      gifState[k] = event.target.value;
      gallery();
    });
    $('replay-gifs').onclick = () => {
      $('gif-grid').querySelectorAll('img').forEach(img => {
        const src = img.getAttribute('src');
        img.removeAttribute('src');
        img.setAttribute('src', src);
      });
    };
    gallery();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'dd-sv'});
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
