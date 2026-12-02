'use strict';
(() => {
  const D = window.HIDDEN_DATA, V = window.HIDDEN_STEP_DATA, I = window.I18N;
  const spec = window.HIDDEN_SPEC, text = window.HIDDEN_TEXT;
  const $ = id => document.getElementById(id), t = I.t, val = I.value;
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);
  const C = key => esc(val(text[key]));
  const name = c => val(c.label) + ' · ' + c.ann;
  const link = (url, label) => '<a href="' + esc(url) + '">' + esc(label) + '</a>';
  const key = (...parts) => parts.join('|');
  const table = (head, rows, cls) => '<div class="table-scroll" tabindex="0"><table class="' + cls + '"><thead><tr>' +
    head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map((cell, i) => i ? '<td>' + cell + '</td>' : '<th scope="row">' + cell + '</th>').join('') +
      '</tr>').join('') + '</tbody></table></div>';
  const select = (id, label, options, value) => '<label>' + esc(label) + '<select id="' + id + '">' +
    options.map(([v, label]) => '<option value="' + esc(v) + '"' + (String(value) === String(v) ? ' selected' : '') +
      '>' + esc(label) + '</option>').join('') + '</select></label>';
  const gifState = {case: D.cases[1].id, seed: D.seeds[0], group: 'all'};
  const stepState = {case: D.cases[1].id, groups: [D.groups[0].id, 'P1', 'S1'], step: 5,
    layerDefaults: {teacher: true, guidanceTarget: true}};
  const media = new Map(D.media.map(m => [key(m.case, m.seed, m.group), m]));
  let viewer;

  Object.assign(window.REPORT_TEXT, {
    chooseGroups: ['选择组别', 'Choose groups', 'Gruppen wählen'],
    svFocus: ['5–50 步', 'Steps 5–50', 'Schritte 5–50']
  });

  function zoomButton(path, title, cls = '', style = '', imageStyle = '', lazy = true) {
    return '<button type="button" class="media-button ' + cls + '"' + (style ? ' style="' + style + '"' : '') +
      ' data-zoom="' + esc(path) + '" data-title="' + esc(title) + '" aria-label="' + esc(title) + '">' +
      '<img ' + (lazy ? 'loading="lazy" ' : '') + 'src="' + esc(path) + '" alt=""' +
      (imageStyle ? ' style="' + imageStyle + '"' : '') + '></button>';
  }

  function figure(path, title, cls = '', lazy = true) {
    return '<figure class="' + cls + '">' + zoomButton(path, title, '', '', '', lazy) + '<figcaption>' +
      esc(title) + ' · ' + link(path, t('original')) + '</figcaption></figure>';
  }

  function models() {
    const flow = (title, items) => '<h3>' + esc(val(title)) + '</h3><ol class="teacher-flow" role="list">' +
      items.map(item => '<li>' + esc(val(item)) + '</li>').join('') + '</ol>';
    const rules = spec.rules.map((rule, i) => ['r' + i, 'P' + i + ' / S' + i, esc(val(rule))]);
    return '<p>' + C('setup') + '</p>' + flow(spec.parallel, text.parallelFlow) + flow(spec.sequential, text.sequentialFlow) +
      table(['rule', 'group', 'rotation'].map(C), rules, 'rule-table') +
      '<p>' + Object.entries(spec.controls).map(([code, desc]) => '<strong>' + code + '</strong> ' + esc(val(desc))).join(' · ') + '</p>';
  }

  function finalOverview() {
    const rows = D.cases.flatMap(c => {
      const {size: [imageWidth], mask: [left, top, right, bottom]} = D.finalCrops[c.id];
      const width = right - left, height = bottom - top;
      const cropStyle = 'width:' + 100 * imageWidth / width + '%;left:' +
        -100 * left / width + '%;top:' + -100 * top / height + '%';
      return D.seeds.map(seed => {
        const rowLabel = name(c) + ' · ' + t('seed') + ' ' + seed;
        const cells = D.groups.map(g => zoomButton(media.get(key(c.id, seed, g.id)).final,
          rowLabel + ' · ' + g.short, 'final-crop', '--crop-ratio:' + width / height, cropStyle));
        return [esc(name(c)) + '<small>' + esc(t('seed')) + ' ' + seed + '</small>', ...cells];
      });
    });
    return '<p>' + C('finalNote') + '</p>' + table([esc(t('image')), ...D.groups.map(g => esc(g.short))], rows, 'final-overview') +
      '<p class="source-path">' + link(D.compare, C('finalOverview') + ' PNG') + '</p>' +
      figure(D.zoom, val(text.zoom), 'figure-wide');
  }

  function metrics() {
    const format = (value, field, digits) => value == null ? '—' : new Intl.NumberFormat(I.lang, {
      style: field === 'direct_acceptance_rate' ? 'percent' : 'decimal',
      minimumFractionDigits: digits, maximumFractionDigits: digits
    }).format(value);
    const fields = Object.keys(spec.metrics);
    const rows = D.groups.map(g => [esc(g.short), ...fields.map(field =>
      format(g.metrics[field], field, spec.metrics[field].digits))]);
    return '<p>' + C('metricNote') + '</p>' + table([C('group'), ...fields.map(f => esc(val(spec.metrics[f])))], rows, 'metrics-table') +
      '<p class="source-path">' + D.metricFiles.map(file => link(file, file.split('/').at(-1))).join(' · ') + '</p>';
  }

  function gallery() {
    const c = D.cases.find(c => c.id === gifState.case);
    const label = name(c) + ' · ' + t('seed') + ' ' + gifState.seed + ' · ';
    const all = gifState.group === 'all';
    if (all) {
      $('gif-grid').innerHTML = figure(D.comparisons[c.id][gifState.seed], label + val(text.gifComparison), 'figure-wide', false);
      return;
    }
    const g = D.groups.find(g => g.id === gifState.group);
    const item = media.get(key(c.id, gifState.seed, g.id));
    $('gif-grid').innerHTML = '<div class="gif-pair">' +
      figure(item.gif, label + g.short + ' · ' + val(text.gifFull), '', false) +
      figure(item.teacherGif, label + g.short + ' · ' + val(text.gifTeacher), '', false) + '</div>';
  }

  function figures() {
    const previewRows = D.previewRows.map(({group, samples}) => [group, ...samples.map(({step, image, metadata}) =>
      zoomButton(image, group + ' · ' + val(text.step) + ' ' + step) + '<small>' + link(metadata, 'JSON') + '</small>')]);
    return '<h3>' + C('gifs') + '</h3><p>' + C('gifNote') + '</p><div class="controls">' +
      select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), gifState.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), gifState.seed) +
      select('gallery-group', val(text.group), [['all', val(text.gifComparison)], ...D.groups.map(g => [g.id, g.short])], gifState.group) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div><div id="gif-grid"></div>' +
      '<h3>' + C('viewer') + '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div>' +
      '<h3>' + C('preview') + '</h3><p>' + C('previewNote') + '</p>' +
      table([C('group'), ...D.previewRows[0].samples.map(s => C('step') + ' ' + s.step)], previewRows, 'preview-grid');
  }

  function notes() {
    const refs = D.groups.filter(g => g.station === 'ws1');
    const archives = [...new Set(refs.map(g => g.source_batch))].map(batch =>
      '<li>' + refs.filter(g => g.source_batch === batch).map(g => g.short).join(' / ') + ' · <code>' + esc(batch) + '</code></li>').join('');
    return '<ul><li>' + C('missingCase') + ' ' +
      link(D.casesFile, 'cases.json') + ' · ' + link(D.fullCasesFile, 'cases_full.json') + '</li><li>' +
      C('stations') + '<ul>' + archives + '</ul></li><li>' + C('retry') + ' ' +
      link(D.retryLog, 'gpu_retry_history') + '</li><li>' + C('missingError') + '</li></ul>';
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const findings = spec.findings.map(item => '<li>' + esc(val(item)) + '</li>').join('');
    const sections = [
      ['why', '<p>' + C('motivation') + '</p>'], ['models', models()], ['finalOverview', finalOverview()],
      ['conclusion', '<ol class="findings">' + findings + '</ol>'], ['metrics', metrics()], ['figures', figures()], ['notes', notes()]
    ];
    $('page-nav').innerHTML = sections.map(([id]) => '<a href="#' + id + '">' + C(id) + '</a>').join('');
    $('report').innerHTML = sections.map(([id, body]) =>
      '<section class="panel" id="' + id + '"><h2>' + C(id) + '</h2>' + body + '</section>').join('');
    for (const k of ['case', 'seed', 'group']) $('gallery-' + k).addEventListener('change', event => {
      gifState[k] = event.target.value;
      gallery();
    });
    $('replay-gifs').onclick = gallery;
    gallery();
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {
      state: stepState, idPrefix: 'hidden-sv',
      stepBadge: (trajectory, step) => {
        const source = trajectory.spatialTeacherSteps[step];
        return source == null ? null : {text: val(text.spatialFrom).replace('{step}', source), tone: 'active'};
      }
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
