'use strict';
(() => {
  const {t, onChange} = window.I18N;
  const data = window.TEACHER_BENCHMARK;
  const locales = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'};
  const chartIndex = {zh: 0, en: 1, de: 2};
  const methods = {input: 'input', b0_final: 'b0_final', dposer: 'DPoser-X', humr: 'HuMR'};
  const poses = {hybrik: 'HybrIK', nrdf: 'NRDF', t4: 'T4'};
  const papers = {
    dposer: ['DPoser-X', 'https://dposer.github.io/'],
    humr: ['HuMR', 'https://arxiv.org/abs/2411.16289'],
    hybrik: ['HybrIK', 'https://github.com/jeffffffli/HybrIK'],
    nrdf: ['NRDF', 'https://virtualhumans.mpi-inf.mpg.de/nrdf/']
  };
  const escape = value => String(value).replace(/[&<>"']/g,
    char => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char]);
  const href = (path, label) => '<a href="' + escape(path) + '">' + escape(label) + '</a>';
  const p = key => '<p>' + escape(t(key)) + '</p>';
  const section = (id, title, body) => '<section class="benchmark-section" id="' + id + '"><h2>' +
    escape(t(title)) + '</h2>' + body + '</section>';
  const evidence = (key, label = 'csv') => '<p class="note">' + href(data.evidence[key], t(label)) + '</p>';

  function table(id, label, rows) {
    const head = label.map((cell, i) => '<th scope="col"' + (i ? ' class="numeric"' : '') + '>' + escape(cell) + '</th>').join('');
    const body = rows.map(([row, ...cells]) => '<tr><th scope="row">' + escape(row) + '</th>' +
      cells.map(cell => '<td class="numeric">' + escape(cell) + '</td>').join('') + '</tr>').join('');
    return '<div class="table-scroll" tabindex="0"><table id="' + id + '" aria-label="' + escape(label[0]) +
      '"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
  }

  function figure(path, key, isChart = false) {
    const caption = t(key);
    return '<figure' + (isChart ? ' class="chart"' : '') + '><a href="' + escape(path) + '" aria-label="' +
      escape(t('openImage') + ' · ' + caption) + '"><img loading="lazy" src="' + escape(path) + '" alt="' +
      escape(caption) + '"></a><figcaption>' + escape(caption) + '</figcaption></figure>';
  }

  function sourceLabel(source, pose, estimate, seed) {
    const parts = [methods[source], poses[pose]];
    if (source !== 'input' || estimate !== 'single') parts.push(t(estimate));
    if (seed) parts.push(seed);
    return parts.filter(Boolean).join(' · ');
  }

  function render() {
    const lang = window.I18N.lang;
    const locale = locales[lang];
    const number = (value, digits) => new Intl.NumberFormat(locale, {
      minimumFractionDigits: digits, maximumFractionDigits: digits
    }).format(value);
    const fraction = value => number(value * 100, 1) + '%';
    const angle = value => number(value, 1) + '°';
    const metric = ({median, fraction: share}) => angle(median) + ' / ' + fraction(share);
    const armsLegs = ['all', 'arm', 'leg'].map(key => t(key));
    const teachers = data.teacher.map(({source, pose, estimate, stats}) =>
      [sourceLabel(source, pose, estimate), ...stats.map(metric)]);
    const binMetric = stats => stats.n + ' · ' + metric(stats);
    const bins = data.agreement.map(({range, raw, nrdf}) => [range, binMetric(raw), binMetric(nrdf)]);
    const rules = data.rules.map(({rule, stats}) => [t(rule), ...stats.map(metric)]);
    const swap = data.swap.map(({key, cases, flaggedCases, observations, flaggedObservations}) => {
      const [source, pose, estimate, seed] = key.split('|');
      return [sourceLabel(source, pose, estimate, seed), flaggedCases.length + ' / ' + cases,
        estimate === 'hypothesis' ? number(flaggedObservations, 0) + ' / ' + number(observations, 0) : '—'];
    });
    const model = key => '<p><strong>' + papers[key][0] + '</strong> ' + escape(t(key)) +
      ' ' + href(papers[key][1], papers[key][0]) + '</p>';

    document.title = t('title') + ' · PoseGuidance';
    document.getElementById('title').textContent = t('title');
    document.getElementById('subtitle').textContent = t('subtitle');
    document.getElementById('report').innerHTML =
      section('why', 'whyTitle', p('why')) +
      section('setup', 'methodTitle', p('setup') + p('protocol') + figure(data.media.overview, 'overviewCaption')) +
      section('models', 'modelTitle', ['dposer', 'humr', 'hybrik', 'nrdf'].map(model).join('')) +
      section('findings', 'resultsTitle', '<ol>' + ['accuracy', 'reliability', 'alternatives'].map(
        key => '<li>' + escape(t(key)) + '</li>').join('') + '</ol>' + p('workflow') + p('swapConclusion') +
        evidence('dispersion', 'dispersionCsv')) +
      section('metrics', 'metricsTitle', p('metricNote') + table('teacher-metrics', [t('teacher'), ...armsLegs], teachers) +
        evidence('teacher') + '<h3>' + escape(t('agreementTitle')) + '</h3>' +
        p('agreementNote') + table('seed-bins', [t('bin'), t('raw'), 'NRDF'], bins) +
        evidence('agreement') + figure(data.media.charts[chartIndex[lang]], 'chartCaption', true) + evidence('chart', 'pointsCsv') +
        '<h3>' + escape(t('ruleTitle')) + '</h3>' + table('rules', [t('rule'), ...armsLegs], rules) + evidence('rules')) +
      section('left-right', 'leftTitle', p('leftMethod') + table('swap', [t('teacher'), t('instanceCount'), t('hypothesisCount')], swap) +
        '<p class="note">' + href('left-right-audit.csv', t('auditLink')) + '</p>' + p('leftFindings') +
        p('leftReviewNote') + figure(data.media.leftReview, 'leftReviewCaption')) +
      section('examples', 'examplesTitle', data.media.examples.map(example => figure(example.path, example.id.replace('_', ''))).join(''));
  }
  render();
  onChange(render);
})();
