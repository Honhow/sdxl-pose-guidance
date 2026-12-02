'use strict';
(() => {
  const D = window.NRDF_DATA, V = window.NRDF_STEP_DATA, I = window.I18N;
  const spec = window.NRDF_SPEC, text = window.NRDF_TEXT;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);
  const C = key => esc(val(text[key]));
  const name = c => val(c.label) + ' · ' + c.ann;
  const link = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const key = (...parts) => parts.join('|');
  const table = (head, rows, cls) => '<div class="table-scroll"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
      '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const number = (n, digits) => new Intl.NumberFormat(I.lang, {
    minimumFractionDigits: digits, maximumFractionDigits: digits
  }).format(n);
  const gifState = {case: D.cases[0].id, seed: D.seeds[0]};
  const stepState = {groups: [D.groups[0].id, 'T4r', 'T4min2', 'H3m5'], step: 25, layerDefaults: {guidanceTarget: true}};
  const media = new Map(D.media.map(m => [key(m.case, m.seed, m.group), m]));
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

  function figure(path, title, cls = '', lazy = true) {
    return '<figure class="' + cls + '"><button type="button" class="media-button" data-zoom="' + esc(path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + link(path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const rows = D.groups.map(g => [esc(g.short), ...spec.models[g.short].map(cell => esc(val(cell)))]);
    return '<p>' + C('setup') + '</p>' + table(['group', 'source', 'scope', 'order'].map(C), rows, 'group-table');
  }

  function groundTruth() {
    const rows = D.mappingRows.map((row, i) => [
      esc(val(D.cases[i].label)), row.image, row.ann, row.inliers, number(row.residual, 3)
    ]);
    return '<p>' + C('mapping') + '</p>' +
      table([esc(t('image')), ...['cocoImage', 'annotation', 'inliers', 'rms'].map(C)], rows, 'coco-mapping') +
      '<p class="source-path">' + link(D.mappingFile, 'coco_case_mapping.json') + '</p>' +
      figure(D.groundTruth, val(text.groundTruth), 'coco-figure');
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
          const path = esc(media.get(key(c.id, seed, g.id)).final);
          const title = esc(label + ' · ' + g.short);
          return '<button type="button" class="media-button final-crop" style="--crop-ratio:' + width / height +
            '" data-zoom="' + path + '" data-title="' + title + '" aria-label="' + title + ' · ' +
            esc(t('original')) + '"><img src="' + path + '" loading="lazy" alt="" style="' + imageStyle + '"></button>';
        });
        return [esc(name(c)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>', ...cells];
      });
    });
    return '<p>' + C('finalNote') + '</p>' + table([esc(t('image')), ...D.groups.map(g => esc(g.short))], rows, 'final-overview');
  }

  function angleTable(groups, showCoverage) {
    const columns = D.cases.flatMap(c => D.seeds.map(seed =>
      esc(val(c.label)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>'));
    const rows = groups.map(g => [esc(g.short), ...g.samples.map(sample => {
      const degrees = sample?.degrees == null ? '—' : number(sample.degrees, 1) + '°';
      return degrees + (showCoverage && sample ? ' <small>(' + sample.matched + '/' + sample.wanted + ')</small>' : '');
    })]);
    return table([C('group'), ...columns], rows, 'angle-table');
  }

  function metrics() {
    const error = stat => number(stat.mean, 4) + ' <small>(' + stat.n + '/' + stat.total + ')</small>';
    const rows = D.groups.map(g => [esc(g.short), error(g.all), error(g.withoutTennis)]);
    const files = D.metricFiles.map(file => {
      const name = file.split('/').at(-1);
      return link(file, file.includes('/1125/') && name === 'dose_trajectories.csv' ? '1125 · ' + name : name);
    }).join(' · ');
    return '<h3>' + C('finalError') + '</h3><p>' + esc(val(spec.error)) + (I.lang === 'zh' ? '。' : '. ') + C('errorNote') + '</p>' +
      table(['group', 'all', 'withoutTennis'].map(C), rows, 'error-table') +
      '<h3>' + C('targetAngles') + '</h3><p>' + C('targetNote') + '</p>' + angleTable(D.targetAngles, false) +
      '<h3>' + C('finalAngles') + '</h3><p>' + C('finalAnglesNote') + '</p>' + angleTable(D.finalAngles, true) +
      '<p class="source-path">' + C('raw') + ' · ' + files + '</p>';
  }

  function gallery() {
    const c = D.cases.find(c => c.id === gifState.case);
    $('gif-grid').innerHTML = figure(D.comparisons[c.id][gifState.seed],
      name(c) + ' · ' + t('seed') + ' ' + gifState.seed + ' · T4mn1 / T4mn2 / T4mi / T4min1 / T4min2 / H3m5', '', false);
  }

  function updateLabel(step, start) {
    return val(text.update).replaceAll('{step}', step).replace('{start}', start);
  }

  function figures() {
    const updates = V.groups.find(g => g.id === 'H3m5').steps;
    return '<h3>' + C('gifs') + '</h3><div class="controls">' +
      select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), gifState.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), gifState.seed) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div><div id="gif-grid"></div>' +
      '<h3>' + C('viewer') + '</h3><p>' + C('viewerNote') + '</p><div class="controls teacher-updates"><strong>H3m5</strong>' +
      updates.map(step => {
        const label = esc(updateLabel(step, step - 4));
        return '<button type="button" data-teacher-update="' + step + '" title="' + label + '" aria-label="' +
          label + '">' + step + '</button>';
      }).join('') + '</div><div id="step-viewer-root"></div>' +
      '<h3>' + C('check') + '</h3>' + figure(D.check, val(text.check), 'target-check');
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const why = '<p>' + C('motivation') + '</p><p>' + link(I.link(D.previous), val(text.previous)) + '</p>';
    const findings = spec.findings.map(item => '<li>' + esc(val(item)) + '</li>').join('');
    const issues = ['stations', 'missing'].map(id => '<li>' + C(id) + '</li>').join('');
    const sections = [
      ['why', why], ['models', models()], ['coco', groundTruth()], ['finalOverview', finalOverview()],
      ['conclusion', '<ol class="findings">' + findings + '</ol>'], ['metrics', metrics()],
      ['figures', figures()], ['notes', '<ul>' + issues + '</ul>']
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + C(id) + '</h2>' + body + '</section>').join('');
    for (const k of ['case', 'seed']) $('gallery-' + k).addEventListener('change', event => {
      gifState[k] = event.target.value;
      gallery();
    });
    $('replay-gifs').onclick = () => {
      const img = $('gif-grid').querySelectorAll('img')[0];
      const src = img.getAttribute('src');
      img.removeAttribute('src');
      img.setAttribute('src', src);
    };
    gallery();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {
      state: stepState, idPrefix: 'nrdf-sv',
      stepBadge: (trajectory, step) => {
        const sources = trajectory.targetUpdates?.[step];
        return sources && {text: updateLabel(step, sources[0]), tone: 'active'};
      }
    });
    window.REPORT_READY = true;
  }

  $('report').addEventListener('click', event => {
    const update = event.target.closest('[data-teacher-update]');
    if (update) {
      viewer.setStep(Number(update.dataset.teacherUpdate));
      return;
    }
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
