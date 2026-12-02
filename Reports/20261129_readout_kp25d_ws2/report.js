'use strict';
(() => {
  const {I18N: I, KP25D_REPORT: data} = window;
  const {t} = I;
  const element = id => document.getElementById(id);
  const escape = value => String(value).replace(/[&<>"']/g, c =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const locale = () => ({zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang]);
  function number(value, digits = 0) {
    return value.toLocaleString(locale(), {minimumFractionDigits: digits, maximumFractionDigits: digits});
  }
  const angle = (value, digits = 1) => number(value, digits) + '°';
  const px = (value, digits = 1) => number(value, digits) + ' px';
  const sections = ['why', 'method', 'training', 'coco', 'pixels', 'cases', 'swap', 'conclusion', 'exceptions'];
  const models = ['v2', 'v1', 'bone3d', 'meanPose', 'hybrik'];
  const versions = ['v1', 'v2'];
  const paragraph = (key, vars, style = '') => `<p${style ? ` class="${style}"` : ''}>${escape(t(key, vars))}</p>`;
  const section = (key, body) => `<section class="panel" id="${key}"><h2>${escape(t(key))}</h2>${body}</section>`;
  const heading = key => `<h3>${escape(t(key))}</h3>`;
  const list = (tag, lines) => `<${tag}>${lines.map(line => `<li>${escape(line)}</li>`).join('')}</${tag}>`;

  function sourceLinks(entries) {
    const links = entries.map(([model, key]) => {
      const url = data.sources[model][key];
      return `<a href="${escape(url)}">${escape(t(model))} · ${escape(url.split('/').at(-1))}</a>`;
    });
    return `<p class="source">${escape(t('sources'))} · ${links.join(' · ')}</p>`;
  }

  function table(label, headers, rows, className = '') {
    const title = escape(t(label));
    return `<div class="table-scroll ${className}" tabindex="0" role="region" aria-label="${title}">` +
      `<table><caption class="sr-only">${title}</caption><thead><tr>` +
      headers.map(key => `<th scope="col">${escape(t(key))}</th>`).join('') + '</tr></thead><tbody>' +
      rows.map(([label, ...cells]) => `<tr><th scope="row">${escape(label)}</th>` +
        cells.map(cell => `<td>${escape(cell)}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>';
  }

  function model() {
    const flow = ['flowInput', 'flowUNet', 'flowHead', 'flowOutput'];
    const counts = Object.fromEntries(Object.entries(data.counts).map(([key, value]) => [key, number(value)]));
    const details = ['head', 'loss', 'decoder', 'augment', 'schedule'];
    return paragraph('sharedSetup', counts) +
      `<ol class="training-flow" aria-label="${escape(t('flowLabel'))}">` +
      flow.map(key => `<li>${escape(t(key))}</li>`).join('') + '</ol>' +
      table('method', ['item', ...versions],
        details.map(key => [t(key), t(key + 'V1'), t(key + 'V2')]), 'method-table') +
      sourceLinks(versions.map(key => [key, 'config']));
  }

  function chart(id, label, caption, series, {xTicks, yTicks, xLabel, tickLabel = number}) {
    const x = step => 61 + (step - xTicks[0]) * 753 / (xTicks.at(-1) - xTicks[0]);
    const y = mean => 234 - (mean - yTicks[0]) * 203 / (yTicks.at(-1) - yTicks[0]);
    const grid = yTicks.map(tick => `<line x1="61" x2="814" y1="${y(tick)}" y2="${y(tick)}"/>` +
      `<text x="50" y="${y(tick) + 5}" text-anchor="end">${number(tick)}</text>`).join('');
    const ticks = xTicks.map(step => `<text x="${x(step)}" y="257" text-anchor="middle">${tickLabel(step)}</text>`).join('');
    const lines = series.map(({label, points, color, dashed, showPoints = true}) => {
      const coordinates = points.map(({step, mean}) => `${x(step)},${y(mean)}`).join(' ');
      const stroke = dashed ? ' stroke-dasharray="8 5"' : '';
      return `<polyline points="${coordinates}" fill="none" stroke="${color}" stroke-width="3"${stroke}/>` +
        (showPoints ? points.map(({step, mean}) =>
          `<circle cx="${x(step)}" cy="${y(mean)}" r="3.5" fill="${color}">` +
          `<title>${escape(label)} · ${number(step)} · ${angle(mean)}</title></circle>`).join('') : '');
    }).join('');
    const legend = series.map(({label, color, dashed}) => `<span><i class="swatch${dashed ? ' dashed' : ''}" ` +
      `style="--group-color:${color}" aria-hidden="true"></i>${escape(label)}</span>`).join('');
    return `<figure><div class="legend">${legend}</div><div class="trace-chart" tabindex="0" role="region" aria-label="${escape(label)}">` +
      `<svg viewBox="0 0 840 298" role="img" aria-labelledby="${id}-title" aria-describedby="${id}-caption">` +
      `<title id="${id}-title">${escape(label)}</title><text x="61" y="17">${escape(t('angle'))}</text>` +
      `<g class="chart-grid">${grid}${ticks}</g>${lines}` +
      `<text x="438" y="285" text-anchor="middle">${escape(t(xLabel))}</text></svg></div>` +
      `<figcaption id="${id}-caption">${escape(caption)}</figcaption></figure>`;
  }

  function validation() {
    const [bone3d, v1, v2] = data.training;
    const at = (model, step) => angle(model.points.find(point => point.step === step).mean);
    const note = t('validationNote', {
      bone: angle(bone3d.best.mean), v1start: at(v1, 1000), v1mid: at(v1, 8000), v1best: angle(v1.best.mean),
      v2start: at(v2, 1000), v2mid: at(v2, 14000), v2best: angle(v2.best.mean),
    });
    const colors = {bone3d: '#57687a', v1: '#855018', v2: '#17675e'};
    const series = data.training.map(({key, points}) => ({label: t(key), color: colors[key], points}));
    series.push({
      label: `${t('meanPose')} · ${angle(data.fixed)}`, color: '#667887', dashed: true, showPoints: false,
      points: [0, 20000].map(step => ({step, mean: data.fixed})),
    });
    return chart('training-chart', t('training'), note, series, {
      xTicks: [0, 2000, 4000, 6000, 8000, 10000, 12000, 14000, 16000, 18000, 20000],
      yTicks: [30, 40, 50, 60, 70, 75], xLabel: 'update',
      tickLabel: step => step ? `${step / 1000}k` : '0',
    }) + sourceLinks(data.training.map(({key}) => [key, 'training']));
  }

  function test() {
    const values = row => models.map(key => angle(row[key]));
    const maskTable = key => {
      const {average, byStep} = data[key];
      return heading(key) + table(key, ['step', ...models], [
        [t('across'), ...values(average)], ...byStep.map(row => [number(row.step), ...values(row)]),
      ], 'results-table');
    };
    const [, v1, v2] = data.training;
    const transfer = paragraph('transfer', {
      milestone: angle(v1.points.find(point => point.step === 8000).mean - v2.best.mean),
      best: angle(v1.best.mean - v2.best.mean),
      rect: angle(data.rect.average.v2 - data.rect.average.v1),
      black: angle(data.black.average.v2 - data.black.average.v1),
    }, 'callout');
    return paragraph('cocoNote') + maskTable('rect') + maskTable('black') + transfer + heading('byArea') +
      table('byArea', ['area', ...models], data.byArea.map(row =>
        [row.area.replace('%-', '–'), ...values(row)])) +
      sourceLinks([['v2', 'comparison'], ['v2', 'distribution']]);
  }

  function jointPixels() {
    const step30 = data.pixels.find(row => row.step === 30);
    return paragraph('pixelScope') +
      table('pixels', ['step', 'v1visible', 'v1hidden', 'v2visible', 'v2hidden'],
        data.pixels.map(({step, v1, v2}) => [number(step), ...[v1.visible, v1.hidden, v2.visible, v2.hidden].map(value => px(value))])) +
      paragraph('pixelNote', {v2: px(step30.v2.visible, 0), v1: px(step30.v1.visible, 0)}) +
      sourceLinks(versions.map(key => [key, 'pixels']));
  }

  function caseStudies() {
    return paragraph('caseNote') + ['skeletons', 'heatmaps'].map(key =>
      heading(key) + '<div class="case-grid">' + versions.map(model => {
        const url = escape(data.sources[model][key]);
        const label = escape(`${t(model)} · ${t(key)}`);
        const {width, height} = data.figures[model][key];
        return `<figure><figcaption>${escape(t(model))}</figcaption>` +
          `<a href="${url}" aria-label="${escape(t('originalPng'))} · ${label}">` +
          `<img src="${url}" width="${width}" height="${height}" loading="lazy" decoding="async" alt="${label}"></a></figure>`;
      }).join('') + '</div>').join('') + sourceLinks(versions.map(model => [model, 'cases']));
  }

  function swaps() {
    const colors = {swapOriginal: '#855018', swapDonor: '#17675e', control: '#57687a'};
    return paragraph('swapMethod', {pairs: number(data.swapPairs), bones: number(data.swapBones)}) +
      versions.map(model => {
        const {start, end, cross, series} = data.swaps[model];
        const caption = t('swapResult', {start: number(start), end: number(end), cross: number(cross, 1)});
        const lines = series.map(({key, points}) => ({label: t(key), points, color: colors[key], dashed: key === 'control'}));
        return heading(model) + chart(`swap-${model}`, `${t('swap')} · ${t(model)}`, caption, lines, {
          xTicks: series[0].points.map(point => point.step), yTicks: [25, 30, 35, 40, 45, 50, 55], xLabel: 'step',
        });
      }).join('') + sourceLinks([['v2', 'comparison']]);
  }

  function conclusions() {
    return list('ol', [
      t('conclusion1', {bone: angle(data.rect.average.bone3d)}),
      t('conclusion2'),
      t('conclusion3', {count: number(data.precision.count), delta: angle(data.precision.delta, 4)}),
      t('conclusion4', {next: '20261129_readout_pose2d'}),
    ]) + sourceLinks([['v2', 'precision'], ['v2', 'subset']]);
  }

  function render() {
    document.title = t('title');
    element('language').setAttribute('aria-label', t('language'));
    element('contents').innerHTML = sections.map(key => `<a href="#${key}">${escape(t(key))}</a>`).join('');
    element('report').innerHTML = section('why', paragraph('motivation')) +
      section('method', model()) + section('training', validation()) + section('coco', test()) +
      section('pixels', jointPixels()) + section('cases', caseStudies()) + section('swap', swaps()) +
      section('conclusion', conclusions()) + section('exceptions', list('ul', ['gpu', 'pose2d'].map(key => t(key))));
  }

  I.onChange(render);
  render();
})();
