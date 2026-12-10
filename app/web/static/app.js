'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

// Equivalent mobile navigation: keyboard reachable when open, absent when closed.
const navigation = $('[data-navigation]');
const menuToggle = $('[data-menu-toggle]');
if (navigation && menuToggle) {
  const mobile = matchMedia('(max-width: 900px)');
  function setMenu(open, returnFocus = false) {
    navigation.classList.toggle('is-open', open);
    navigation.inert = mobile.matches && !open;
    menuToggle.setAttribute('aria-expanded', String(open));
    menuToggle.setAttribute('aria-label', open ? 'Fechar navegação' : 'Abrir navegação');
    if (returnFocus) menuToggle.focus();
  }
  menuToggle.addEventListener('click', () => {
    const open = menuToggle.getAttribute('aria-expanded') !== 'true';
    setMenu(open);
    if (open) $('a', navigation)?.focus();
  });
  mobile.addEventListener('change', () => setMenu(false));
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && menuToggle.getAttribute('aria-expanded') === 'true') setMenu(false, true); });
  document.addEventListener('click', event => { if (mobile.matches && !navigation.contains(event.target) && !menuToggle.contains(event.target)) setMenu(false); });
  setMenu(false);
}

// Do not submit hidden platform-incompatible controls.
const platform = $('[data-platform]');
if (platform) {
  const update = () => {
    const sas94 = platform.value === 'sas94';
    [['[data-sas94]', sas94], ['[data-viya]', !sas94]].forEach(([selector, visible]) => $$(selector).forEach(group => {
      group.hidden = !visible;
      $$('input, select, textarea', group).forEach(control => { control.disabled = !visible; });
    }));
    const archive = $('#archive');
    if (archive) {
      archive.multiple = sas94;
      archive.accept = sas94 ? '.7z,.tar,.tar.gz,.tgz,.zip,.json' : '.tgz,.tar.gz';
      archive.dispatchEvent(new Event('collectionmodechange'));
    }
    const topology = $('select[name="topology"]'); if (topology) topology.required = sas94;
  };
  platform.addEventListener('change', update); update();
}

$$('[data-collection-picker]').forEach(picker => {
  const zone = $('[data-dropzone]', picker);
  const input = $('input[type=file]', zone);
  const list = $('[data-file-list]', picker), error = $('[data-selection-error]', picker);
  let files = [...input.files];
  const update = () => {
    const transfer = new DataTransfer();
    files.forEach(file => transfer.items.add(file));
    input.files = transfer.files;
    const message = !input.multiple && files.length > 1 ? 'O Viya aceita uma recolha principal. Remova as restantes ou selecione uma nova recolha.' : '';
    input.setCustomValidity(message);
    error.textContent = message; error.hidden = !message;
    $('[data-file-title]', zone).textContent = files.length > 1 ? `${files.length} recolhas selecionadas` : files[0]?.name || 'Selecionar recolhas';
    $('[data-file-description]', zone).textContent = files.length ? `${(files.reduce((n, file) => n + file.size, 0) / 1024 / 1024).toFixed(1)} MB · pronto para enviar` : 'Arraste os ficheiros ou selecione no computador.';
    zone.classList.toggle('selected', Boolean(files.length));
    list.replaceChildren(); list.hidden = !files.length;
    files.forEach((file, index) => {
      const row = document.createElement('li'), name = document.createElement('span'), remove = document.createElement('button');
      name.textContent = file.name;
      remove.type = 'button'; remove.className = 'text-button'; remove.textContent = 'Remover';
      remove.setAttribute('aria-label', `Remover ${file.name}`);
      remove.addEventListener('click', () => {
        files.splice(index, 1); update();
        input.dispatchEvent(new Event('input', { bubbles: true }));
        ($$('button', list)[Math.min(index, files.length - 1)] || input).focus();
      });
      row.append(name, remove); list.append(row);
    });
  };
  const select = incoming => {
    if (!incoming.length) return;
    files = input.multiple ? [...files, ...incoming] : incoming;
    update();
  };
  input.addEventListener('change', () => select([...input.files]));
  input.addEventListener('collectionmodechange', update);
  ['dragenter', 'dragover'].forEach(name => zone.addEventListener(name, event => { event.preventDefault(); zone.classList.add('dragging'); }));
  ['dragleave', 'drop'].forEach(name => zone.addEventListener(name, event => { event.preventDefault(); zone.classList.remove('dragging'); }));
  zone.addEventListener('drop', event => {
    if (!event.dataTransfer.files.length) return;
    select([...event.dataTransfer.files]);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  update();
});

let dirty = false;
$$('[data-dirty-form]').forEach(form => {
  function changed() { dirty = true; const label = $('[data-dirty-status]', form); if (label) label.textContent = 'Existem alterações por guardar.'; }
  form.addEventListener('input', changed); form.addEventListener('change', changed);
  form.addEventListener('submit', () => { dirty = false; });
});
window.addEventListener('beforeunload', event => { if (dirty) { event.preventDefault(); event.returnValue = ''; } });

const upload = $('[data-upload-form]');
if (upload) upload.addEventListener('submit', event => {
  event.preventDefault();
  const button = $('button[type=submit]', upload), error = $('[data-form-error]', upload), progress = $('[data-upload-progress]', upload);
  error.hidden = true; progress.hidden = false; button.disabled = true;
  const request = new XMLHttpRequest(); request.open('POST', upload.action);
  request.upload.addEventListener('progress', event => {
    if (event.lengthComputable) { const percent = Math.round(event.loaded / event.total * 100); $('progress', progress).value = percent; $('span', progress).textContent = percent < 100 ? `A enviar ficheiros… ${percent}%` : 'Envio concluído. A validar o pedido…'; }
  });
  const fail = message => { dirty = true; error.textContent = message; error.hidden = false; progress.hidden = true; button.disabled = false; error.tabIndex = -1; error.focus(); };
  request.onload = () => {
    if (request.status >= 200 && request.status < 300) { dirty = false; window.location.assign(request.responseURL); }
    else {
      let message;
      try { message = JSON.parse(request.responseText).detail; } catch (_) { const parsed = new DOMParser().parseFromString(request.responseText, 'text/html'); message = $('[data-error-message]', parsed)?.textContent; }
      fail(typeof message === 'string' ? message : 'Não foi possível enviar os ficheiros. Confirme a sessão, o tamanho e os formatos antes de repetir.');
    }
  };
  request.onerror = () => fail('A ligação foi interrompida. Consulte as instalações para confirmar se o envio foi recebido antes de repetir.');
  request.send(new FormData(upload));
});

// ARIA tabs with the complete keyboard contract, and readable no-JS panels.
$$('[role=tablist]').forEach(list => {
  const tabs = $$('[role=tab]', list);
  function revealSelected() {
    const tab = tabs.find(item => item.getAttribute('aria-selected') === 'true');
    if (!tab) return;
    const bounds = list.getBoundingClientRect(), selected = tab.getBoundingClientRect();
    if (selected.left < bounds.left) list.scrollLeft += selected.left - bounds.left;
    else if (selected.right > bounds.right) list.scrollLeft += selected.right - bounds.right;
  }
  window.addEventListener('resize', revealSelected);
  function select(tab, focus = false) {
    tabs.forEach(item => { const chosen = item === tab; item.setAttribute('aria-selected', String(chosen)); item.tabIndex = chosen ? 0 : -1; const panel = document.getElementById(item.getAttribute('aria-controls')); if (panel) panel.hidden = !chosen; });
    if (focus) tab.focus();
    revealSelected();
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => select(tab));
    tab.addEventListener('keydown', event => {
      let next = index;
      if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
      else if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = tabs.length - 1;
      else return;
      event.preventDefault(); select(tabs[next], true);
    });
  });
  if (tabs.length) select(tabs.find(tab => tab.dataset.tab === location.hash.slice(1)) || tabs[0]);
});

const search = $('[data-field-search]');
if (search) search.addEventListener('input', () => {
  const query = search.value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-PT');
  $$('[data-field-group]').forEach(group => {
    let matches = 0;
    $$('[data-question]', group).forEach(field => { const text = field.dataset.searchText.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-PT'); const match = text.includes(query); field.hidden = !match; if (match) matches++; });
    group.hidden = matches === 0;
    if (query && matches) group.open = true;
  });
});

const reapply = $('[data-confirm-reapply]');
if (reapply) reapply.addEventListener('click', () => {
  const fields = $('[data-conflict-fieldset]');
  if (!fields) return;
  fields.disabled = false; dirty = true; reapply.disabled = true;
  reapply.textContent = 'Valores preparados. Reveja o formulário e guarde quando estiver pronto.';
  $('input:not([type=hidden]),textarea,select', fields)?.focus();
});

const polling = $('[data-poll]');
if (polling) {
  const names = { queued: 'Na fila de processamento', regenerate: 'A preparar nova versão', extracting: 'A validar as recolhas', generating: 'A gerar o relatório Word', receiving: 'A receber ficheiros', editing: 'A guardar informação' };
  let delay = 1500;
  async function poll() {
    try {
      const response = await fetch(polling.dataset.poll, { cache: 'no-store', headers: { 'Accept': 'application/json' } });
      if (response.status === 401 || response.status === 403) { $('[data-poll-message]', polling).textContent = 'A sessão terminou. Inicie sessão novamente para acompanhar o processamento.'; return; }
      if (!response.ok) throw new Error('status');
      const result = await response.json();
      if (['ready', 'error'].includes(result.state)) { if (!dirty) { window.location.reload(); return; } $('[data-poll-message]', polling).textContent = 'Processamento concluído. Atualize depois de conservar as alterações por guardar.'; return; }
      $('[data-processing-title]', polling).textContent = names[result.state] || 'A processar';
      $('[data-poll-message]', polling).textContent = result.heartbeat ? `Última atualização: ${result.heartbeat.slice(0, 19).replace('T', ' ')}` : 'A aguardar atualização do processamento.';
      delay = 1500;
    } catch (_) { $('[data-poll-message]', polling).textContent = 'A ligação está temporariamente indisponível. O trabalho continua no servidor; vamos tentar novamente.'; delay = Math.min(delay * 2, 10000); }
    setTimeout(poll, delay);
  }
  setTimeout(poll, 1000);
}

const rowTable = $('[data-row-table]'), rowHost = $('[data-row-host]');
if (rowTable && rowHost) {
  const updateRowScope = () => { const global = rowTable.selectedOptions[0]?.dataset.scope === 'global'; rowHost.disabled = global; if (global) rowHost.value = ''; };
  rowTable.addEventListener('change', updateRowScope); updateRowScope();
}
