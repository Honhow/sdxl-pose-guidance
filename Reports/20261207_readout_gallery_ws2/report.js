'use strict';
(() => {
  const {I18N: I, READOUT_GALLERY: data} = window;
  const {t} = I;
  const byId = id => document.getElementById(id);
  const esc = value => String(value).replace(/[&<>"']/g, ch =>
    ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
  const heads = [
    ['official', ['official']], ['blackBox', ['P2b', 'S25a', 'S25b']],
    ['allBlackF', ['P2f', 'S25aF', 'S25bF']], ['baseB', ['S25aB', 'S25bB']],
  ];
  const recipientTiles = ['source', 'truth_rgb', 'truth_depth'];
  const donorTiles = ['donor_source', 'donor_rgb', 'donor_depth'];
  const people = new Map(data.people.map(person => [person.id, person]));
  const bins = new Set(data.people.map(person => person.bin));
  const state = {person: 353, input: data.swap.input, step: data.swap.step, mode: 'original'};
  let zoomed;

  function option(value, label) {
    return `<option value="${esc(value)}">${esc(label)}</option>`;
  }

  function buttons(key, choices) {
    return `<fieldset><legend>${esc(t(key))}</legend><div class="choices">${choices.map(([value, label]) =>
      `<button type="button" data-choice="${key}" value="${esc(value)}">${esc(label)}</button>`).join('')}</div></fieldset>`;
  }

  function renderControls() {
    const options = Array.from(bins, bin => {
      const label = bin.replace('%-', '–');
      return `<optgroup label="${esc(label)}">${data.people.filter(person => person.bin === bin).map(person =>
        option(person.id, `person_${String(person.id).padStart(4, '0')} · ${person.sample} · ${label}`)).join('')}</optgroup>`;
    }).join('');
    byId('controls').innerHTML = `<label for="person">${esc(t('person'))}<select id="person">${options}</select></label>
      <label for="input">${esc(t('input'))}<select id="input">${data.inputs.map(input => option(input, t(input))).join('')}</select></label>
      ${buttons('step', data.steps.map(step => [step, step]))}
      ${buttons('mode', ['original', 'swap'].map(mode => [mode, t(mode)]))}`;

    for (const key of ['person', 'input']) {
      byId(key).addEventListener('change', ({target}) => {
        state[key] = key === 'person' ? Number(target.value) : target.value;
        renderGallery();
      });
    }
    byId('controls').querySelectorAll('[data-choice]').forEach(button => button.addEventListener('click', () => {
      const key = button.dataset.choice;
      state[key] = key === 'step' ? Number(button.value) : button.value;
      if (key === 'mode' && state.mode === 'swap') Object.assign(state, data.swap);
      renderGallery();
    }));
  }

  function tileLabel(id) {
    if (recipientTiles.includes(id) || donorTiles.includes(id)) return t(id);
    const [head, channel] = id.split('_');
    return `${head === 'official' ? t('official') : head} · ${t(channel)}`;
  }

  function tileStyle(row, columns, id) {
    const index = columns.indexOf(id);
    const x = 100 * index / (columns.length - 1);
    const height = 100 * (data.tileSize + data.headerHeight) / data.tileSize;
    // At 100% vertically the header lies above the square viewport. Along X the
    // available offset is the full image width minus one tile.
    return `--sprite:url('${row.url}');--sprite-width:${columns.length * 100}%;--sprite-height:${height}%;--sprite-x:${x}%`;
  }

  function metrics(row, id) {
    const values = row.metrics[id];
    if (!values) return '';
    const locale = {zh: 'zh-CN', en: 'en-GB', de: 'de-DE'}[I.lang];
    const value = (n, digits) => n === null ? '—' : n.toLocaleString(locale, {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
    return values.map(([mse, angle], index) => `<div class="tile-metrics">
      <strong>${esc(t(index === 0 ? 'recipient' : 'donor'))}</strong>
      <dl><div><dt>sparse_mse</dt><dd ${mse === null ? '' : `title="${mse}"`}>${value(mse, 6)}</dd></div>
      <div><dt>hidden_bone_deg</dt><dd ${angle === null ? '' : `title="${angle}"`}>${value(angle, 1)}${angle === null ? '' : '°'}</dd></div></dl>
    </div>`).join('');
  }

  function tile(row, columns, id, label = tileLabel(id)) {
    return `<figure><a class="tile" href="${esc(row.url)}" style="${esc(tileStyle(row, columns, id))}"
      data-tile="${id}" aria-label="${esc(t('enlarge', {tile: label}))}"></a>
      <figcaption><strong>${esc(label)}</strong>${metrics(row, id)}</figcaption></figure>`;
  }

  function renderGallery() {
    const person = people.get(state.person);
    const activeRow = mode => data.rows[[state.person, state.input, state.step, mode].join('|')];
    if (!activeRow(state.mode)) state.mode = 'original';
    const row = activeRow(state.mode);
    const swapped = state.mode === 'swap';
    const columns = swapped ? data.swapColumns : data.columns;

    byId('person').value = state.person;
    byId('input').value = state.input;
    byId('controls').querySelectorAll('[data-choice]').forEach(button => {
      button.setAttribute('aria-pressed', String(String(state[button.dataset.choice]) === button.value));
      if (button.value === 'swap' && !person.donor) button.setAttribute('disabled', '');
      else button.removeAttribute('disabled');
    });

    const reference = (ids, role, sample) => `<div><h3>${esc(t(role))} · ${esc(sample)}</h3>
      <div class="reference-tiles">${ids.map(id => tile(row, columns, id)).join('')}</div></div>`;
    const groupLabels = heads.map(([group, ids]) => `<div class="group-label ${group}" style="grid-column:span ${ids.length}">
      ${esc(t(group))}</div>`).join('');
    const channelRow = channel => `<h3 class="channel-label">${esc(t(channel + 'Readout'))}</h3>
      ${heads.flatMap(([, ids]) => ids.map(head => {
        const id = `${head}_${channel}`;
        return columns.includes(id) ? tile(row, columns, id, head === 'official' ? t('official') : head)
          : '<div class="blank-tile" aria-hidden="true"></div>';
      })).join('')}`;
    const gallery = byId('gallery');
    const scrollLeft = byId('readout-scroll')?.scrollLeft ?? 0;
    gallery.innerHTML = `<div class="references${swapped ? ' swapped' : ''}">
      ${reference(recipientTiles, 'recipient', person.sample)}
      ${swapped ? reference(donorTiles, 'donor', person.donor) : ''}</div>
      <div id="readout-scroll" class="table-scroll frame-table" tabindex="0" role="region" aria-label="${esc(t('readouts'))}">
        <div class="readout-grid">${groupLabels}${channelRow('rgb')}${channelRow('depth')}</div>
      </div>`;
    byId('readout-scroll').scrollLeft = scrollLeft;

    function renderZoom() {
      const sample = donorTiles.includes(zoomed) ? person.donor : person.sample;
      byId('dialog-title').textContent = `${tileLabel(zoomed)} · ${sample} · ${t(state.input)} · ${t('step')} ${state.step} · ${t(state.mode)}`;
      byId('dialog-tile').setAttribute('style', tileStyle(row, columns, zoomed));
      byId('dialog-metrics').innerHTML = metrics(row, zoomed);
    }

    const dialog = byId('image-dialog');
    gallery.querySelectorAll('[data-tile]').forEach(anchor => anchor.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || typeof dialog.showModal !== 'function') return;
      event.preventDefault();
      zoomed = anchor.dataset.tile;
      renderZoom();
      dialog.showModal();
    }));
    if (dialog.open) renderZoom();
  }

  function render() {
    document.title = t('title');
    byId('language').setAttribute('aria-label', t('language'));
    const weightRows = Object.entries(data.weights).map(([head, {path, sha256}]) => `<tr>
      <th scope="row">${esc(head === 'official' ? t(head) : head)}</th>
      <td><code>${esc(path)}</code></td><td><code>${esc(sha256)}</code></td></tr>`).join('');
    byId('weights-table').innerHTML = `<div class="table-scroll" tabindex="0" role="region" aria-label="${esc(t('weights'))}">
      <table><thead><tr><th scope="col">${esc(t('head'))}</th><th scope="col">${esc(t('path'))}</th>
      <th scope="col">SHA-256</th></tr></thead><tbody>${weightRows}</tbody></table></div>`;
    byId('findings').innerHTML = [1, 2, 3, 4, 5].map(i => `<li>${esc(t(`finding${i}`))}</li>`).join('');
    renderControls();
    renderGallery();
  }

  I.onChange(render);
  render();
})();
