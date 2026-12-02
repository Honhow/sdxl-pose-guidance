'use strict';
(() => {
  const D = window.PROJECTION_DATA, V = window.PROJECTION_STEP_DATA, I = window.I18N;
  const spec = window.PROJECTION_SPEC, text = window.PROJECTION_TEXT;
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
  const gifState = {case: D.cases[0].id, seed: D.seeds[0], mode: 'full'};
  const stepState = {groups: D.groups.map(g => g.id), step: 25};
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

  function figure(item, title, {lazy = true, sources = []} = {}) {
    return '<figure><button type="button" class="media-button" data-zoom="' + esc(item.path) +
      '" data-title="' + esc(title) + '"><img ' + (lazy ? 'loading="lazy" ' : '') +
      'src="' + esc(item.path) + '" alt="' + esc(title) + '"></button><figcaption>' +
      esc(title) + ' · ' + link(item.path, t('original')) +
      (sources.length ? '<br>' + sources.map(([url, label]) => link(url, label)).join(' · ') : '') +
      '</figcaption></figure>';
  }

  function models() {
    const flow = [C('input'), 'HybrIK', 'NRDF', C('output')].map(item =>
      '<span class="flow-box">' + item + '</span>').join('<span class="flow-arrow" aria-hidden="true">→</span>');
    const cards = [['stitched', 'stitchModel'], ['projected', 'projectModel']].map(([title, body]) =>
      '<article><h3>' + C(title) + '</h3><p>' + C(body) + '</p></article>').join('');
    const matrix = [[C('fixed'), 'T4a', 'T4p'], [C('moving'), 'H3', 'H3p']];
    return '<figure class="flow-chart" aria-label="' + C('models') + '"><div class="flow-line">' + flow +
      '</div></figure><div class="model-grid">' + cards + '</div><p>' + C('setup') + '</p>' +
      table([C('target'), C('stitched'), C('projected')], matrix, 'group-table');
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
    return '<p>' + ['visualFixed', 'visualMoving', 'visualC4'].map(C).join(' ') +
      '</p><p><strong>' + esc(val(spec.conclusion)) + '</strong></p>';
  }

  function metrics() {
    const rows = spec.fields.map(field => {
      const number = new Intl.NumberFormat(I.lang, {minimumFractionDigits: field.digits, maximumFractionDigits: field.digits});
      return ['<code>' + esc(field.id) + '</code><small>' + esc(val(field.definition)) + '</small>',
        ...D.groups.map(g => {
          const mean = g.withoutTennis[field.id].mean;
          return mean === null ? '—' : number.format(mean) + field.unit;
        })];
    });
    const links = D.metricFiles.map(file => {
      const filename = file.split('/').at(-1);
      return link(file, file.includes('/dose_study_') ? 'C4 · ' + filename : filename);
    }).join(' · ');
    return '<p>' + C('metricNote') + '</p>' + table([C('metrics'), ...D.groups.map(g => g.short)], rows, 'metrics') +
      '<p class="source-path">' + C('raw') + ' · ' + links + '</p>';
  }

  function gallery() {
    $('gif-grid').innerHTML = D.groups.map(g => {
      const item = media.get(key(gifState.case, gifState.seed, g.id, gifState.mode));
      return figure(item, g.short + ' · ' + val(text[formats[gifState.mode]]), {lazy: false});
    }).join('');
  }

  function targetOverlays() {
    const pixels = new Intl.NumberFormat(I.lang, {minimumFractionDigits: 1, maximumFractionDigits: 1});
    const images = D.overlays.map(item => {
      const title = name(cases.get(item.case)) + ' · ' + val(text.median) + ' ' + pixels.format(item.median) + ' px';
      return figure(item, title, {sources: [[item.stitched, val(text.stitched)], [item.projected, val(text.projected)]]});
    }).join('');
    return '<h3>' + C('overlay') + '</h3><p>' + C('overlayNote') +
      '</p><div class="target-overlays">' + images + '</div>';
  }

  function figures() {
    return '<h3>' + C('gifs') + '</h3><div class="controls">' +
      select('gallery-case', t('image'), D.cases.map(c => [c.id, name(c)]), gifState.case) +
      select('gallery-seed', t('seed'), D.seeds.map(seed => [seed, seed]), gifState.seed) +
      select('gallery-mode', t('mode'), Object.entries(formats).map(([id, label]) => [id, val(text[label])]), gifState.mode) +
      '<button id="replay-gifs" type="button">' + esc(t('replay')) + '</button></div>' +
      '<div class="gallery-scroll"><div id="gif-grid" class="four-grid gif-strip"></div></div><h3>' + C('viewer') +
      '</h3><p>' + C('viewerNote') + '</p><div id="step-viewer-root"></div>' + targetOverlays();
  }

  function render() {
    viewer?.destroy();
    document.title = $('page-title').textContent = val(spec.title);
    $('page-lead').textContent = val(spec.question);
    $('page-meta').textContent = D.date + ' · ' + D.batch;
    const issues = ['stations', 'older'].map(id => '<li>' + C(id) + '</li>').join('');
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
    viewer = window.StepViewer.mount($('step-viewer-root'), V, {state: stepState, idPrefix: 't4p-sv'});
    window.REPORT_READY = true;
  }

  $('report').addEventListener('click', event => {
    const button = event.target.closest('[data-zoom]');
    if (!button) return;
    $('dialog-title').textContent = button.dataset.title;
    $('dialog-image').alt = button.dataset.title;
    $('dialog-image').classList.toggle('target-overlay', button.dataset.zoom.startsWith('data/targets-'));
    $('dialog-image').src = button.dataset.zoom;
    $('dialog-original').href = button.dataset.zoom;
    $('image-dialog').showModal();
  });
  $('close-dialog').addEventListener('click', () => $('image-dialog').close());
  $('image-dialog').addEventListener('close', () => $('dialog-image').removeAttribute('src'));
  I.onChange(render);
  render();
})();
