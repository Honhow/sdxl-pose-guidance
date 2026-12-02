'use strict';
(() => {
  const D = window.SPLIT_DATA, V = window.SPLIT_STEP_DATA, I = window.I18N;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const spec = window.SPLIT_SPEC;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const C = (key, vars = {}) => esc(val(window.SPLIT_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]));
  const name = c => val(c.label) + ' · ' + c.ann;
  const a = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') + '</tr>').join('') +
    '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const state = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const stepState = {groups: D.groups.map(g => g.id), step: 20};
  let viewer;
  const pending = new Map();
  V.loadCase = id => {
    if (V.trajectories[id + '|' + D.seeds[0] + '|' + D.groups[0].id]) return Promise.resolve();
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
    svLegend: [
      '浅色带为引导所在的步数范围，标记为实际记录和引导步。',
      'The band covers the guidance window. Ticks mark actual records and guidance steps.',
      'Das Band umfasst das Guidance-Fenster. Marken zeigen tatsächliche Aufzeichnungen und Guidance-Schritte.'
    ],
    svTeacherMode: ['红色 3D 老师', 'Red 3D teacher', 'Roter 3D-Lehrer'],
    svTeacherSchedule: [
      '冻结模式只显示 V4 的红色老师快照。二维图层独立切换。',
      'Frozen mode shows the red teacher snapshot for V4 only. The 2D layers are independent.',
      'Der eingefrorene Modus zeigt die rote Lehrer-Momentaufnahme nur für V4. Die 2D-Ebenen sind unabhängig.'
    ],
    svTeacherNotYet: ['此处无冻结快照。', 'No frozen snapshot here.', 'Hier liegt keine eingefrorene Momentaufnahme vor.'],
    svTeacherHeldFrom: ['冻结快照来自第 {n} 步', 'Frozen snapshot from step {n}', 'Eingefrorene Momentaufnahme aus Schritt {n}'],
    svTeacherLast: ['第 {n} 步后保持', 'Held after step {n}', 'Seit Schritt {n} gehalten'],
    svTeacherGap: ['到冻结老师的角距 {n}°', 'Angular distance to the frozen teacher {n}°', 'Winkelabstand zum eingefrorenen Lehrer {n}°'],
    svTeacherCurve: ['到冻结老师的角距', 'Angle to frozen teacher', 'Winkel zum eingefrorenen Lehrer'],
    svTeacherCurveHelp: ['V4 曲线从第 20 步开始。', 'The V4 curve starts at step 20.', 'Die V4-Kurve beginnt bei Schritt 20.'],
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

  function models() {
    const cards = window.SPLIT_MODELS.map(m => '<article><h3>' + (m.url ? a(m.url, m.name) : esc(m.name)) +
      '</h3><p>' + esc(val(m.text)) + '</p></article>').join('');
    const groups = D.groups.map(g => {
      const steps = V.groups.find(group => group.id === g.id).steps;
      const scheduled = g.short === 'V4' ? '5, 10, …, 50' : steps.join(', ');
      return [esc(g.id), esc(val(g.desc)), scheduled || '—'];
    });
    return flow() + '<div class="model-grid">' + cards + '</div><h3>' + C('batch') + '</h3>' +
      ['conditions', 'support', 'targetSource'].map(key => '<p>' + C(key) + '</p>').join('') +
      '<h3>' + C('groups') + '</h3>' + table([t('group'), C('method'), C('steps')], groups, 'group-table');
  }

  function metrics() {
    const rows = D.fields.map(field => [esc(val(field.label)) + '<small>' + esc(val(field.definition)) + '</small>',
      ...D.groups.map(g => {
        const v = g.metrics[field.id];
        return Number.isFinite(v) ? '<span title="n=' + g.metric_n[field.id] + '">' + v.toFixed(field.digits) + field.unit + '</span>' : '—';
      })]);
    const [t1, t2] = D.historicErrors.map(v => v.toFixed(4));
    return '<p>' + C('metricNote') + '</p>' + table([t('metric'), ...D.groups.map(g => esc(g.short))], rows, 'metrics') +
      '<p>' + C('independent') + '</p><p>' + C('runtime') + '</p><p>' + C('reference', {t1, t2}) + ' ' +
      a(D.referenceCSV, 'T1/T2 · dose_groups.csv') + '</p><p>' + C('raw') + ' · ' +
      D.raw.map(file => a(file, file.split('/').at(-1))).join(' · ') + '</p>';
  }

  function galleryControls() {
    return '<div class="controls">' + select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), state.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), state.seed) +
      select('gallery-mode', t('mode'), ['full', 'nrdf_teacher', 'steps040-060'].map(k => [k, t(k)]), state.mode) +
      '<button id="replay-gifs" type="button">' + t('replay') + '</button></div>';
  }

  function figure(media, title) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(media.path) +
      '" data-title="' + esc(title) + '"><img ' + (media.kind === 'gif' ? '' : 'loading="lazy" ') +
      'src="' + esc(media.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + a(media.path, t('original')) + '</figcaption></figure>';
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

  function gallery() {
    for (const [id, kind] of [['gif-grid', state.mode], ['final-grid', 'final']]) {
      $(id).innerHTML = D.groups.map(g => {
        const media = D.media.find(m => m.case === state.case && m.seed === Number(state.seed) && m.group === g.id && m.kind === kind);
        return figure({...media, kind: kind === 'final' ? 'final' : 'gif'}, g.short + ' · ' + (kind === 'final' ? val(window.SPLIT_TEXT.final) : t(kind)));
      }).join('');
    }
    $('final-selection').textContent = name(D.cases.find(c => c.id === state.case)) + ' · ' + t('seed') + ' ' + state.seed;
  }

  function curves() {
    const W = 500, H = 205, L = 58, R = 12, T = 14, B = 46;
    const parts = ['visible', 'hidden'], moments = ['before', 'after'];
    const groups = D.groups.filter(g => D.curves[g.id].length);
    const all = groups.flatMap(g => D.curves[g.id]);
    const yMax = Object.fromEntries(parts.map(part => [part,
      Math.ceil(Math.max(...all.flatMap(p => moments.map(moment => p[part][moment]))) / .004) * .004]));
    const x = step => L + (step - 1) / 49 * (W - L - R);
    const chart = (g, part) => {
      const rows = D.curves[g.id], ymax = yMax[part];
      const y = loss => H - B - (loss / ymax) * (H - T - B);
      const grid = Array.from({length: 5}, (_, i) => {
        const v = ymax * i / 4;
        return '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) +
          '" stroke="#dfe7ea"/><text x="' + (L - 7) + '" y="' + (y(v) + 4) + '" text-anchor="end">' +
          v.toFixed(3) + '</text>';
      }).join('');
      const lines = moments.map((moment, i) => {
        const color = i ? '#187a6c' : '#476888';
        return '<polyline points="' + rows.map(p => x(p.step) + ',' + y(p[part][moment])).join(' ') +
          '" stroke="' + color + '" fill="none" stroke-width="2" ' + (i ? '' : 'stroke-dasharray="5 4"') + '/>' +
          rows.map(p => '<circle cx="' + x(p.step) + '" cy="' + y(p[part][moment]) + '" r="3" fill="' + color +
            '"><title>' + C(moment) + ' · ' + esc(t('denoiseStep')) + ' ' + p.step + ' · MSE ' +
            p[part][moment].toFixed(6) + (moment === 'after' ? ' · Δ ' + p[part].drop_pct.toFixed(2) + '%' : '') +
            '</title></circle>').join('');
      }).join('');
      const ticks = rows.map(({step}, i) => '<text x="' + x(step) + '" y="' + (H - B + (i % 2 ? 28 : 15)) +
        '" text-anchor="middle">' + step + '</text>').join('');
      return '<div><h5>' + C(part) + '</h5><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' +
        esc(g.short) + ' · ' + C(part) + ' · MSE">' + grid + lines +
        '<path d="M' + L + ' ' + T + 'V' + (H - B) + 'H' + (W - R) + '" fill="none" stroke="#6b7d82"/>' +
        ticks + '<text x="' + W / 2 + '" y="' + (H - 2) + '" text-anchor="middle">' + esc(t('denoiseStep')) + '</text></svg></div>';
    };
    return '<p>' + C('curvesNote') + '</p><div class="chart-legend"><span class="line-before">' + C('before') +
      '</span><span class="line-after">' + C('after') + '</span></div><div class="split-curves">' +
      groups.map(g => '<article class="curve-card"><h4>' + esc(g.short) + ' · MSE</h4><div class="curve-parts">' +
        parts.map(part => chart(g, part)).join('') + '</div></article>').join('') + '</div>';
  }

  function render() {
    viewer?.destroy();
    const title = val(spec.title).replace('{host}', D.host);
    document.title = $('page-title').textContent = title;
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = '2026-11-19 · ' + D.batch + (D.host === 'ws1' ? ' · 2× RTX 4090' : '');
    const sections = ['models', 'finalOverview', 'conclusion', 'metrics', 'figures', 'notes'];
    $('page-nav').innerHTML = sections.map(id => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    const figs = '<h3>' + C('gifs') + '</h3>' + galleryControls() +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div><h3>' + C('final') +
      '</h3><p id="final-selection" class="fine"></p><div class="gallery-scroll"><div id="final-grid" class="four-grid"></div></div><h3>' +
      C('curves') + '</h3>' + curves() + '<h3>' + C('overlays') + '</h3><div class="gallery-scroll"><div class="four-grid">' +
      D.overlays.map(m => figure(m, name(D.cases.find(c => c.id === m.case)))).join('') + '</div></div>';
    const wrap = (key, body) => '<section class="panel" id="' + key + '"><h2>' + C(key) + '</h2>' + body + '</section>';
    $('report').innerHTML = wrap('models', models()) + wrap('finalOverview', finalOverview()) +
      wrap('conclusion', D.sentences.map(s => '<p>' + esc(val(s)) + '</p>').join('')) + wrap('metrics', metrics()) +
      wrap('figures', figs) + wrap('notes', '<p class="amber-callout">' + C('tennis') + '</p><p class="amber-callout">' + C('noteJoint') + '</p><p>' +
        C('noteHistory', {baseline: D.baseline, reference: D.reference}) + ' ' + C('noteT4') + '</p>');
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
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'split-sv'});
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
