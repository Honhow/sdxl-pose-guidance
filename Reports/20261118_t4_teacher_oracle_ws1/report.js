'use strict';
(() => {
  const D = window.T4_DATA, V = window.T4_STEP_DATA, I = window.I18N;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const spec = window.T4_SPEC;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const C = (key, vars = {}) => esc(val(window.T4_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]));
  const name = c => val(c.label) + ' · ' + c.ann;
  const caseName = id => name(D.cases.find(c => c.id === id));
  const a = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
    '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const state = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const stepState = {groups: D.groups.filter(g => ['B0', 'T4a', 'T4b', 'T4c'].includes(g.short)).map(g => g.id), step: 20};
  let viewer;
  const pending = new Map();
  V.loadCase = id => {
    if (V.trajectories[[id, D.seeds[0], D.groups[0].id].join('|')]) return Promise.resolve();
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
    svFocus: ['1–50 步', 'Steps 1–50', 'Schritte 1–50'],
    svTeacherMode: ['红色 3D 老师', 'Red 3D teacher', 'Roter 3D-Lehrer'],
    svTeacherSchedule: [
      '冻结模式显示 T2h 的红色老师快照。二维图层独立切换。',
      'Frozen mode shows T2h’s red teacher snapshot. The 2D layers are independent.',
      'Der eingefrorene Modus zeigt die rote Lehrer-Momentaufnahme von T2h. Die 2D-Ebenen sind unabhängig.'
    ],
    svTeacherNotYet: ['此处无冻结快照。', 'Frozen snapshot unavailable here.', 'Hier liegt keine eingefrorene Momentaufnahme vor.'],
    svTeacherHeldFrom: ['冻结快照来自第 {n} 步', 'Frozen snapshot from step {n}', 'Eingefrorene Momentaufnahme aus Schritt {n}'],
    svTeacherLast: ['第 {n} 步后保持', 'Held after step {n}', 'Seit Schritt {n} gehalten'],
    svTeacherGap: ['到冻结老师的角距 {n}°', 'Angular distance to the frozen teacher {n}°', 'Winkelabstand zum eingefrorenen Lehrer {n}°'],
    svTeacherCurve: ['到冻结老师的角距', 'Angle to frozen teacher', 'Winkel zum eingefrorenen Lehrer'],
    svTeacherCurveHelp: ['T2h 曲线从第 20 步开始。', 'The T2h curve starts at step 20.', 'Die T2h-Kurve beginnt bei Schritt 20.'],
    svHeldLayers: [
      '二维图层独立，红色 3D 快照按当前骨盆对齐。',
      'The 2D layers are independent. The red 3D snapshot aligns to the current pelvis.',
      'Die 2D-Ebenen sind unabhängig. Die rote 3D-Momentaufnahme wird am aktuellen Becken ausgerichtet.'
    ]
  });

  function flow() {
    const rows = [
      [C('input'), 'SDXL · U-Net', C('preview'), 'HybrIK', C('teacher')],
      ['U-Net → ' + esc(I.term('readout')) + ' + ' + C('raster'), C('spatialFlow'), C('latentFlow')],
      ['HybrIK + NRDF', C('directFlow'), C('latentFlow')]
    ];
    return '<figure class="flow-chart" aria-label="' + C('models') + '">' + rows.map(row => '<div class="flow-line">' +
      row.map((item, i) => (i ? '<span class="flow-arrow" aria-hidden="true">→</span>' : '') +
        '<span class="flow-box">' + item + '</span>').join('') + '</div>').join('') +
      '<figcaption>' + C('flowNote') + '</figcaption></figure>';
  }

  function figure(media, title, lazy = true) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(media.path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(media.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + a(media.path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const cards = window.T4_MODELS.map(m => '<article><h3>' + (m.url ? a(m.url, m.name) : esc(m.name)) +
      '</h3><p>' + esc(val(m.text)) + '</p></article>').join('');
    const groups = D.groups.map(g => {
      const steps = V.groups.find(group => group.id === g.id).steps;
      const scheduled = steps[0] === 5 ? '5, 10, …, 50' : steps.join(', ');
      return [esc(g.id), esc(val(g.desc)), scheduled || '—'];
    });
    const sources = D.comparisons.map(record => [a(record.path, caseName(record.case)),
      ...record.angles.map(pair => pair.every(v => v === null) ? '—' : pair.map(v => v?.toFixed(1) ?? '—').join(' / '))]);
    const sourceTable = table([esc(t('image')), 'input', 'b0_final', 'b0_step20', C('b0Pose')], sources, 'teacher-table');
    return flow() + '<div class="model-grid">' + cards + '</div><h3>' + C('setup') + '</h3>' +
      ['prepare', 'selection', 'teacherNote'].map(key => '<p>' + C(key) + '</p>').join('') + sourceTable +
      '<h4>' + C('overlays') + '</h4><div class="gallery-scroll"><div class="four-grid">' +
      D.overlays.map(m => figure(m, caseName(m.case))).join('') + '</div></div>' +
      '<h3>' + C('batch') + '</h3><p>' + C('conditions') + '</p>' +
      table([esc(t('group')), C('method'), C('steps')], groups, 'group-table');
  }

  function finalOverview() {
    const finals = new Map(D.media.filter(m => m.kind === 'final').map(m => [
      [m.case, m.seed, m.group].join('|'), m.path
    ]));
    const rows = D.cases.flatMap(c => {
      const {size: [imageWidth], mask: [left, top, right, bottom]} = D.finalCrops[c.id];
      const width = right - left, height = bottom - top;
      const imageStyle = 'width:' + (100 * imageWidth / width) + '%;left:' +
        (-100 * left / width) + '%;top:' + (-100 * top / height) + '%';
      return D.seeds.map(seed => {
        const label = name(c) + ' · ' + t('seed') + ' ' + seed;
        const cells = D.groups.map(g => {
          const path = esc(finals.get([c.id, seed, g.id].join('|')));
          const title = esc(label + ' · ' + g.short);
          return '<button type="button" class="media-button final-crop" style="--crop-ratio:' + (width / height) +
            '" data-zoom="' + path + '" data-title="' + title + '" aria-label="' + title + ' · ' +
            esc(t('original')) + '"><img src="' + path + '" loading="lazy" alt="" style="' + imageStyle + '"></button>';
        });
        return [esc(name(c)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>', ...cells];
      });
    });
    return '<p>' + C('finalOverviewNote') + '</p>' +
      table([esc(t('image')), ...D.groups.map(g => esc(g.short))], rows, 'final-overview');
  }

  const number = (v, digits, unit, n) => Number.isFinite(v) ?
    v.toFixed(digits) + unit + ' <small>(' + n + ')</small>' : '—';

  function metrics() {
    const head = D.fields.map(f => '<span title="' + esc(val(f.definition)) + '">' + esc(val(f.label)) + '</span>');
    const rows = D.groups.map(g => [
      esc(g.short),
      ...D.fields.map(f => number(g.metrics[f.id], f.digits, f.unit, g.metric_n[f.id])),
      g.angleExclusions.map(a => number(a.mean, 1, '°', a.n)).join(' / ')
    ]);
    return '<p>' + C('metricNote') + '</p>' + table([esc(t('group')), ...head, C('noTennis')], rows, 'metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + D.raw.map(file => a(file, file.split('/').at(-1))).join(' · ') + '</p>';
  }

  function galleryControls() {
    return '<div class="controls">' + select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), state.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), state.seed) +
      select('gallery-mode', t('mode'), ['full', 'nrdf_teacher', 'steps040-060'].map(k => [k, t(k)]), state.mode) +
      '<button id="replay-gifs" type="button">' + t('replay') + '</button></div>';
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const media = D.media.find(m => m.case === state.case && m.seed === Number(state.seed) && m.group === g.id && m.kind === state.mode);
      return figure(media, g.short + ' · ' + t(state.mode), false);
    }).join('');
  }

  function curves() {
    const W = 500, H = 205, L = 65, R = 15, T = 14, B = 46;
    const moments = ['before', 'after'];
    const x = step => L + (step - 1) / 49 * (W - L - R);
    const chart = g => {
      const rows = D.curves[g.id];
      const values = rows.flatMap(p => moments.map(moment => p[moment]));
      const low = Math.min(...values), high = Math.max(...values);
      const pad = (high - low) * .08 || .00001;
      const min = Math.max(0, low - pad), max = high + pad;
      const y = loss => H - B - (loss - min) / (max - min) * (H - T - B);
      const grid = Array.from({length: 5}, (_, i) => {
        const v = min + (max - min) * i / 4;
        return '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) +
          '" stroke="#dfe7ea"/><text x="' + (L - 7) + '" y="' + (y(v) + 4) + '" text-anchor="end">' +
          v.toFixed(4) + '</text>';
      }).join('');
      const lines = moments.map((moment, i) => {
        const color = i ? '#187a6c' : '#476888';
        return '<polyline points="' + rows.map(p => x(p.step) + ',' + y(p[moment])).join(' ') +
          '" stroke="' + color + '" fill="none" stroke-width="2" ' + (i ? '' : 'stroke-dasharray="5 4"') + '/>' +
          rows.map(p => '<circle cx="' + x(p.step) + '" cy="' + y(p[moment]) + '" r="' + (i ? 3 : 4) +
            '" fill="' + (i ? color : 'white') + '" stroke="' + color + '"><title>' + esc(t('denoiseStep')) +
            ' ' + p.step + ' · MSE · ' + C('before') + ' ' + p.before.toFixed(6) + ' · ' +
            C('after') + ' ' + p.after.toFixed(6) + ' · Δ ' + p.drop.toFixed(2) + '%</title></circle>').join('');
      }).join('');
      const ticks = rows.map(({step}, i) => '<text x="' + x(step) + '" y="' + (H - B + (i % 2 ? 28 : 15)) +
        '" text-anchor="middle">' + step + '</text>').join('');
      return '<article class="curve-card"><h4>' + esc(g.short) + ' · MSE</h4><svg viewBox="0 0 ' +
        W + ' ' + H + '" role="img" aria-label="' + esc(g.short) + ' · MSE">' + grid + lines +
        '<path d="M' + L + ' ' + T + 'V' + (H - B) + 'H' + (W - R) + '" fill="none" stroke="#6b7d82"/>' +
        ticks + '<text x="' + W / 2 + '" y="' + (H - 2) + '" text-anchor="middle">' + esc(t('denoiseStep')) +
        '</text></svg></article>';
    };
    return '<p>' + C('curvesNote') + '</p><div class="chart-legend"><span class="line-before">' + C('before') +
      '</span><span class="line-after">' + C('after') + '</span></div><div class="curves">' +
      D.groups.filter(g => D.curves[g.id].length).map(chart).join('') + '</div>';
  }

  function earlyTable() {
    const rows = D.early.map(row => [row.step, ...row.angles.map(a => number(a.median, 1, '°', a.n))]);
    return '<p>' + C('earlyNote') + '</p>' +
      table([esc(t('denoiseStep')), C('angle2d'), C('angleQuat')], rows, 'early-table');
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch + ' · 2× RTX 4090';
    const sections = ['models', 'finalOverview', 'conclusion', 'metrics', 'figures', 'notes'];
    $('page-nav').innerHTML = sections.map(id => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    const figs = '<h3>' + C('gifs') + '</h3>' + galleryControls() +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div><h3>' + C('curves') +
      '</h3>' + curves() + '<h3>' + C('early') + '</h3>' + earlyTable();
    const tennis = D.overlays.find(m => m.case.startsWith('ann_430225/'));
    const notes = '<p class="amber-callout">' + C('tennis') + ' ' + a(tennis.path, 'check_overlay.png') + '</p>' +
      '<p>' + C('joints') + '</p><p>' + C('baseline', {baseline: D.baseline}) + '</p><p>' + C('ws2') + '</p>';
    const wrap = (key, body) => '<section class="panel" id="' + key + '"><h2>' + C(key) + '</h2>' + body + '</section>';
    $('report').innerHTML = wrap('models', models()) + wrap('finalOverview', finalOverview()) +
      wrap('conclusion', D.sentences.map(s => '<p>' + esc(val(s)) + '</p>').join('')) + wrap('metrics', metrics()) +
      wrap('figures', figs) + wrap('notes', notes);
    for (const key of ['case', 'seed', 'mode']) {
      $('gallery-' + key).addEventListener('change', e => { state[key] = e.target.value; gallery(); });
    }
    $('replay-gifs').onclick = () => {
      $('gif-grid').querySelectorAll('img').forEach(img => {
        const src = img.getAttribute('src');
        img.removeAttribute('src');
        img.setAttribute('src', src);
      });
    };
    gallery();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 't4-sv'});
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
