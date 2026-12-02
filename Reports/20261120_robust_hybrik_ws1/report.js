'use strict';
(() => {
  const D = window.ROBUST_DATA, V = window.ROBUST_STEP_DATA, I = window.I18N;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const spec = window.ROBUST_SPEC;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const copy = (key, vars = {}) => val(window.ROBUST_TEXT[key]).replace(/\{(\w+)\}/g, (_, name) => vars[name]);
  const C = (key, vars) => esc(copy(key, vars));
  const name = c => val(c.label) + ' · ' + c.ann;
  const a = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
    '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const state = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const stepState = {groups: D.groups.filter(g => ['B0', 'T4a', 'F34', 'D2'].includes(g.short)).map(g => g.id), step: 20};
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
    svFocus: ['5–50 步', 'Steps 5–50', 'Schritte 5–50']
  });
  const formats = {
    full: ['生成图 · OpenPose · readout', 'Image · OpenPose · readout', 'Bild · OpenPose · Readout'],
    nrdf_teacher: ['NRDF 老师', 'NRDF teacher', 'NRDF-Lehrer'],
    'steps040-060': ['第 40–60 步', 'Steps 40–60', 'Schritte 40–60']
  };

  function flow() {
    const rows = [
      [C('input'), 'SDXL · U-Net', C('preview'), 'HybrIK', C('teacher')],
      ['U-Net → ' + esc(I.term('readout')) + ' + ' + C('raster'), C('spatialFlow'), C('latentFlow')],
      ['HybrIK + NRDF', C('directFlow'), C('latentFlow')]
    ];
    return '<figure class="flow-chart" aria-label="' + C('models') + '">' + rows.map(row => '<div class="flow-line">' +
      row.map((item, i) => (i ? '<span class="flow-arrow" aria-hidden="true">→</span>' : '') +
        '<span class="flow-box">' + item + '</span>').join('') + '</div>').join('') + '</figure>';
  }

  function figure(media, title, lazy = true) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(media.path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(media.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + a(media.path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const cards = window.ROBUST_MODELS.map(m => '<article><h3>' + esc(m.name) + '</h3><p>' + esc(val(m.text)) +
      (m.url ? ' ' + a(m.url, m.name) : '') + '</p></article>').join('');
    const groups = D.groups.map(g => {
      const schedule = V.groups.find(group => group.id === g.id).steps;
      return [esc(g.id), esc(val(g.desc)), schedule.length ? '5, 10, …, 50' : '—'];
    });
    const deviations = D.overlays[0].deviations.map(({rotation, flip}, i) => [
      rotation + '°', esc(t(flip ? 'yes' : 'no')),
      ...D.overlays.map(o => {
        const px = o.deviations[i].px.toFixed(1);
        return o.selected === i ? '<strong>' + px + '</strong>' : px;
      })
    ]);
    return flow() + '<div class="model-grid">' + cards + '</div><h3>' + C('setup') + '</h3>' +
      '<p>' + C('prepare') + '</p><p>' + C('anchor') + '</p>' +
      '<h4>' + C('overlays') + '</h4><div class="gallery-scroll"><div class="three-grid four-grid">' +
      D.overlays.map((o, i) => figure(o, name(D.cases[i]))).join('') + '</div></div>' +
      '<h4>' + C('deviation') + '</h4>' +
      table([C('transform'), C('flip'), ...D.cases.map(c => esc(name(c)))], deviations, 'teacher-table') +
      '<p>' + C('selected') + '</p><p class="source-path">' +
      D.overlays.map((o, i) => esc(name(D.cases[i])) + ' · ' + a(o.consensusFile, 'consensus_hybrik.json') +
        ' · ' + a(o.compareFile, 'teacher_compare.json')).join('<br>') + '</p>' +
      '<h3>' + C('batch') + '</h3><p>' + C('conditions') + '</p><p>' + C('design') + '</p>' +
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

  function metrics() {
    const angle = 'hybrik_to_fixed_target_deg';
    const heading = f => '<span title="' + esc(f.id + ' · ' + val(f.definition)) + '">' + esc(val(f.label)) + '</span>' +
      (f.id === angle ? '<br><small>' + C('populations') + '</small>' : '');
    const number = (mean, n, f) => {
      if (!Number.isFinite(mean)) return '—';
      const value = f.id === 'trusted_fraction' ? (mean * 100).toFixed(1) + '%' : mean.toFixed(f.digits) + f.unit;
      return value + ' <small>(' + n + ')</small>';
    };
    const rows = D.groups.map(g => [esc(g.short), ...D.fields.map(f => {
      const all = number(g.metrics[f.id], g.metric_n[f.id], f);
      return f.id === angle ? all + ' / ' + number(g.angleExclusion.mean, g.angleExclusion.n, f) : all;
    })]);
    return '<p>' + C('metricNote') + '</p>' + table([esc(t('group')), ...D.fields.map(heading)], rows, 'metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + D.raw.map(file => a(file, file.split('/').at(-1))).join(' · ') + '</p>';
  }

  function galleryControls() {
    return '<div class="controls">' + select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), state.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), state.seed) +
      select('gallery-mode', t('mode'), Object.entries(formats).map(([k, text]) => [k, val(text)]), state.mode) +
      '<button id="replay-gifs" type="button">' + t('replay') + '</button></div>';
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const media = D.media.find(m => m.case === state.case && m.seed === Number(state.seed) && m.group === g.id && m.kind === state.mode);
      return figure(media, g.short + ' · ' + val(formats[state.mode]), false);
    }).join('');
  }

  function readoutBadge(trajectory, step) {
    const check = trajectory.readoutCheck[step];
    return check
      ? {text: copy(check.trusted ? 'trusted' : 'untrusted', {px: check.px.toFixed(2)}), tone: check.trusted ? 'pass' : 'fail'}
      : {text: copy('noTrustRecord')};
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
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div>';
    const notes = '<p>' + C('sample') + '</p><p class="amber-callout">' + C('tennis') +
      '</p><p>' + C('reuse', D) + '</p>';
    const wrap = (key, body) => '<section class="panel" id="' + key + '"><h2>' + C(key) + '</h2>' + body + '</section>';
    $('report').innerHTML = wrap('models', models()) + wrap('finalOverview', finalOverview()) +
      wrap('conclusion', D.sentences.map(s => '<p>' + esc(val(s)) + '</p>').join('')) +
      wrap('metrics', metrics()) + wrap('figures', figs) + wrap('notes', notes);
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
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {
      state: stepState, idPrefix: 'robust-sv', stepBadge: readoutBadge
    });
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
