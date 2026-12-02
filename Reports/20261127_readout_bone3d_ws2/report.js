'use strict';
(() => {
  const {I18N: I, BONE3D_REPORT: data} = window;
  const {t} = I;
  const element = id => document.getElementById(id);
  const escape = value => String(value).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const locale = () => ({zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang]);
  const integer = value => value.toLocaleString(locale());
  const decimal = value => value.toLocaleString(locale(), {minimumFractionDigits: 1, maximumFractionDigits: 1});
  const angle = value => value == null ? '—' : decimal(value) + '°';
  const sections = ['why', 'method', 'training', 'coco', 'swap', 'cases', 'conclusion', 'exceptions'];
  const paragraph = (key, vars, style = '') => `<p${style ? ` class="${style}"` : ''}>${escape(t(key, vars))}</p>`;
  const section = (key, body) => `<section class="panel" id="${key}"><h2>${escape(t(key))}</h2>${body}</section>`;
  const sourceLinks = keys => `<p class="source">${escape(t('sources'))} · ${keys.map(key => {
    const url = data.sources[key];
    return `<a href="${escape(url)}">${escape(url.split('/').at(-1))}</a>`;
  }).join(' · ')}</p>`;
  const list = (tag, lines) => `<${tag}>${lines.map(line => `<li>${escape(line)}</li>`).join('')}</${tag}>`;

  function table(label, headers, rows, className = '') {
    const labelText = escape(t(label));
    return `<div class="table-scroll ${className}" tabindex="0" role="region" aria-label="${labelText}">` +
      `<table><caption class="sr-only">${labelText}</caption><thead><tr>` +
      headers.map(key => `<th scope="col">${escape(t(key))}</th>`).join('') + '</tr></thead><tbody>' +
      rows.map(([label, ...cells]) => `<tr><th scope="row">${escape(label)}</th>` +
        cells.map(cell => `<td>${escape(cell)}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>';
  }

  function model() {
    const flow = ['flowInput', 'flowUNet', 'flowHead', 'flowOutput'];
    const counts = Object.fromEntries(Object.entries(data.counts).map(([key, number]) => [key, integer(number)]));
    const projection = Object.fromEntries(Object.entries(data.projection).map(([key, number]) => [key, decimal(number)]));
    const details = [['data', counts], ['projection', projection], ['labels'], ['input'], ['head'], ['optimizer']];
    return `<ol class="training-flow" aria-label="${escape(t('flowLabel'))}">` +
      flow.map(key => `<li>${escape(t(key))}</li>`).join('') + '</ol>' +
      table('method', ['item', 'setup'], details.map(([key, vars]) => [t(key), t(key + 'Detail', vars)]), 'method-table') +
      sourceLinks(['data', 'config', 'projection', 'boxes']);
  }

  function validation() {
    const rows = data.validation.map(({step, rect, black}) => [
      integer(step) + (step === data.best ? ` · ${t('best')}` : ''), angle(rect), angle(black),
    ]);
    rows.push([t('meanPose'), angle(data.validationFixed.rect), angle(data.validationFixed.black)]);
    return paragraph('trainingNote', {best: integer(data.best)}) +
      table('training', ['update', 'rectHidden', 'black'], rows) + sourceLinks(['training']);
  }

  function test() {
    const {byStep, rectAll, blackMean, blackFixed, clean, byArea} = data.coco;
    const steps = byStep.map(({step, rect, black}) => [step, angle(rect), angle(black)]);
    steps.push([t('across'), angle(rectAll.mean), angle(blackMean)], [t('meanPose'), angle(rectAll.fixed), angle(blackFixed)]);
    return paragraph('cocoNote') + table('coco', ['step', 'rectHidden', 'black'], steps) +
      paragraph('cleanNote', {error: angle(clean.mean)}, 'callout') +
      table('byArea', ['byArea', 'angle', 'readings'], byArea.map(({start, end, mean, bones}) =>
        [`${start}–${end}%`, angle(mean), integer(bones)])) + sourceLinks(['test', 'distribution']);
  }

  function chart() {
    const {series, pairs, bones} = data.swap;
    const colors = ['#855018', '#17675e', '#57687a'];
    const x = step => 67 + (step - 5) * 13.5;
    const y = mean => 224 - (mean - 20) * 7;
    const grid = [20, 25, 30, 35, 40, 45, 50].map(tick =>
      `<line x1="67" x2="810" y1="${y(tick)}" y2="${y(tick)}"/>` +
      `<text x="55" y="${y(tick) + 5}" text-anchor="end">${tick}°</text>`).join('');
    const ticks = series[0].points.map(({step}) => `<text x="${x(step)}" y="247" text-anchor="middle">${step}</text>`).join('');
    const lines = series.map(({key, points}, i) => {
      const color = colors[i];
      const coordinates = points.map(({step, mean}) => `${x(step)},${y(mean)}`).join(' ');
      return `<polyline points="${coordinates}" fill="none" stroke="${color}" stroke-width="3"` +
        (key === 'control' ? ' stroke-dasharray="8 5"' : '') + '/>' +
        points.map(({step, mean}) => `<circle cx="${x(step)}" cy="${y(mean)}" r="3.5" fill="${color}">` +
          `<title>${escape(t(key))} · ${step} · ${angle(mean)}</title></circle>`).join('');
    }).join('');
    const legend = series.map(({key}, i) => `<span><i class="swatch${key === 'control' ? ' dashed' : ''}" ` +
      `style="--group-color:${colors[i]}" aria-hidden="true"></i>${escape(t(key))}</span>`).join('');
    return paragraph('swapMethod', {pairs: integer(pairs), bones: integer(bones)}) +
      `<figure><div class="legend">${legend}</div><div class="trace-chart" tabindex="0">` +
      '<svg viewBox="0 0 840 290" role="img" aria-labelledby="swap-title" aria-describedby="swap-desc">' +
      `<title id="swap-title">${escape(t('swap'))}</title><desc id="swap-desc">${escape(t('swapResult'))}</desc>` +
      `<text x="67" y="13">${escape(t('angle'))}</text><g class="chart-grid">${grid}${ticks}</g>` +
      lines + `<text x="438" y="276" text-anchor="middle">${escape(t('step'))}</text></svg></div>` +
      `<figcaption>${escape(t('swapResult'))}</figcaption></figure>` + sourceLinks(['swaps']);
  }

  function caseStudies() {
    const image = escape(data.sources.skeletons);
    const keys = ['caseInput', 'casePrediction', 'caseHybrik'];
    const labels = keys.map(key => `<span>${escape(t(key))}</span>`).join('');
    const figures = data.caseFigures.map(({key, y}) => {
      const name = escape(t(key));
      const description = escape([t(key), ...keys.map(label => t(label))].join(' · '));
      return `<figure class="case"><h3>${name}</h3><div class="case-labels" aria-hidden="true">${labels}</div>` +
        `<div class="case-strip"><img src="${image}" width="1152" height="1242" loading="lazy" ` +
        `alt="${description}" style="top:${-100 * y / 384}%"></div>` +
        `<figcaption>${escape(t(key + 'Note'))}</figcaption></figure>`;
    }).join('');
    return paragraph('drawing') + figures + `<p class="source"><a href="${image}">${escape(t('caseImage'))}</a></p>` +
      sourceLinks(['cases']);
  }

  function render() {
    document.title = t('title');
    element('language').setAttribute('aria-label', t('language'));
    element('meta').textContent = `${t('scope')} · ${data.batch}`;
    element('contents').innerHTML = sections.map(key => `<a href="#${key}">${escape(t(key))}</a>`).join('');
    element('report').innerHTML = section('why', paragraph('previous') + paragraph('official')) +
      section('method', model()) + section('training', validation()) + section('coco', test()) +
      section('swap', chart()) + section('cases', caseStudies()) +
      section('conclusion', list('ol', [t('conclusion1'), t('conclusion2'), t('conclusion3'),
        t('conclusion4', {next: '20261128_readout_kp25d'})])) +
      section('exceptions', list('ul', ['deployment', 'archive', 'testChange'].map(key => t(key))));
  }

  I.onChange(render);
  render();
})();
