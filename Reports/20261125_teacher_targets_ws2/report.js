'use strict';
(() => {
  const D = window.TARGETS_DATA, V = window.TARGETS_STEP_DATA, I = window.I18N;
  const spec = window.TARGETS_SPEC, text = window.TARGETS_TEXT;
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
  const stepState = {groups: D.groups.map(g => g.id), step: 25};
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
    const rows = D.groups.map(g => [esc(g.short), esc(val(g.desc)), esc(g.station)]);
    return '<p>' + C('setup') + '</p>' + table([C('group'), C('source'), C('station')], rows, 'group-table') +
      figure(D.check, val(text.check), 'target-check');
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

  function metrics() {
    const groupMetrics = ['all', 'withoutTennis'].map(subset => {
      const rows = spec.fields.map(field => [
        '<code>' + esc(field.id) + '</code><small>' + esc(val(field.definition)) + '</small>',
        ...D.groups.map(g => {
          const {mean, n} = g[subset][field.id];
          return mean === null ? '—' : number(mean, field.digits) + field.unit + ' <small>(n=' + n + ')</small>';
        })
      ]);
      return '<h3>' + C(subset) + '</h3>' + table([C('metrics'), ...D.groups.map(g => esc(g.short))], rows, 'metrics');
    }).join('');
    const differences = ['csv', 'source'].flatMap(reference => D.cases.map(c => [
      esc(name(c)) + '<small>' + C(reference === 'csv' ? 'toT4a' : 'toSource') + '</small>',
      ...D.differences[c.id].map(values => values[reference] === null ? '—' : number(values[reference], 1))
    ]));
    const files = D.metricFiles.map(file => link(file, file.split('/').at(-1))).join(' · ');
    return '<p>' + C('metricNote') + '</p>' + groupMetrics + '<h3>' + C('differences') + '</h3><p>' +
      C('differencesNote') + '</p>' + table([esc(t('image')), ...D.groups.slice(2).map(g => esc(g.short))], differences, 'metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + files + '</p>';
  }

  function gallery() {
    const c = D.cases.find(c => c.id === gifState.case);
    $('gif-grid').innerHTML = figure(D.comparisons[c.id][gifState.seed],
      name(c) + ' · ' + t('seed') + ' ' + gifState.seed + ' · T4r / T4m / T4h / T4d', '', false);
  }

  function figures() {
    return '<h3>' + C('gifs') + '</h3><div class="controls">' +
      select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), gifState.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), gifState.seed) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div><div id="gif-grid"></div>' +
      '<h3>' + C('viewer') + '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div>';
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const why = '<p>' + C('benchmark') + '</p><p>' + link(I.link(D.benchmark), val(text.benchmarkLink)) + '</p>';
    const findings = ['best', 'median', 'hypotheses', 'implication'].map(id => '<li>' + C(id) + '</li>').join('');
    const issues = ['stations', 'comparability'].map(id => '<li>' + C(id) + '</li>').join('');
    const sections = [
      ['why', why], ['models', models()], ['finalOverview', finalOverview()],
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
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 'targets-sv'});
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
