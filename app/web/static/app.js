const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];

const dropzone = $('[data-dropzone]');
if (dropzone) {
  const input = $('input', dropzone);
  const update = () => {
    const file = input.files[0];
    if (!file) return;
    $('[data-file-title]', dropzone).textContent = file.name;
    $('[data-file-description]', dropzone).textContent = `${(file.size / 1024 / 1024).toFixed(1)} MB · pronto para enviar`;
    dropzone.classList.add('selected');
  };
  input.addEventListener('change', update);
  ['dragenter', 'dragover'].forEach(name => dropzone.addEventListener(name, event => {event.preventDefault(); dropzone.classList.add('dragging');}));
  ['dragleave', 'drop'].forEach(name => dropzone.addEventListener(name, event => {event.preventDefault(); dropzone.classList.remove('dragging');}));
  dropzone.addEventListener('drop', event => {
    if (event.dataTransfer.files.length) {
      const transfer = new DataTransfer(); transfer.items.add(event.dataTransfer.files[0]); input.files = transfer.files; update();
    }
  });
}
const upload = $('[data-upload-form]');
if (upload) upload.addEventListener('submit', event => {
  event.preventDefault();
  const button = $('button[type=submit]', upload);
  const error = $('[data-form-error]', upload);
  const progress = $('[data-upload-progress]', upload);
  error.hidden = true; progress.hidden = false; button.disabled = true;
  const request = new XMLHttpRequest();
  request.open('POST', upload.action);
  request.upload.addEventListener('progress', event => {
    if (event.lengthComputable) {
      const percent = Math.round(event.loaded / event.total * 100);
      $('progress', progress).value = percent;
      $('span', progress).textContent = percent < 100 ? `A enviar ficheiros… ${percent}%` : 'Envio concluído. A preparar a instalação…';
    }
  });
  const fail = message => { error.textContent = message; error.hidden = false; progress.hidden = true; button.disabled = false; };
  request.onload = () => {
    if (request.status >= 200 && request.status < 300) window.location.assign(request.responseURL);
    else {
      const document = new DOMParser().parseFromString(request.responseText, 'text/html');
      fail($('[data-error-message]', document)?.textContent || 'Não foi possível enviar os ficheiros. Verifique o tamanho e tente novamente.');
    }
  };
  request.onerror = () => fail('A ligação foi interrompida. Verifique a rede e tente novamente.');
  request.send(new FormData(upload));
});

$$('[data-tab]').forEach(button => button.addEventListener('click', () => {
  $$('[data-tab]').forEach(item => {item.classList.toggle('active', item === button); item.setAttribute('aria-selected', item === button ? 'true' : 'false');});
  $$('[data-tab-panel]').forEach(panel => panel.hidden = panel.id !== button.dataset.tab);
}));

$$('[data-repeat]').forEach(table => {
  const rows = $('.repeat-rows', table);
  $('[data-add-row]', table).addEventListener('click', () => {
    const row = $('.repeat-row', rows).cloneNode(true);
    $$('input', row).forEach(input => input.value = '');
    rows.append(row); $('input', row).focus();
  });
  rows.addEventListener('click', event => {
    if (!event.target.closest('[data-remove-row]')) return;
    const row = event.target.closest('.repeat-row');
    if ($$('.repeat-row', rows).length > 1) row.remove();
    else $$('input', row).forEach(input => input.value = '');
  });
});
const complement = $('[data-complement-form]');
if (complement) complement.addEventListener('submit', () => {
  $$('[data-repeat]', complement).forEach(table => {
    const values = $$('.repeat-row', table).map(row => $$('[data-cell]', row).map(input => input.value.trim().replaceAll('|', '/').replaceAll('\n', ' '))).filter(row => row.some(Boolean));
    $('textarea', table).value = values.map(row => row.join(' | ')).join('\n');
  });
  const button = $('button[type=submit]', complement); button.disabled = true; button.textContent = 'A guardar…';
});

const polling = $('[data-poll]');
if (polling) {
  const names = {queued: 'Na fila de processamento', regenerate: 'A preparar nova versão', extracting: 'A ler a recolha do cluster', generating: 'A gerar o relatório Word'};
  const poll = async () => {
    try {
      const response = await fetch(polling.dataset.poll, {cache: 'no-store'});
      if (!response.ok) throw new Error('status');
      const result = await response.json();
      if (['ready', 'error'].includes(result.state)) {window.location.reload(); return;}
      $('[data-processing-title]', polling).textContent = names[result.state] || 'A processar';
      $('[data-poll-message]', polling).textContent = '';
    } catch {
      $('[data-poll-message]', polling).textContent = 'A ligação está temporariamente indisponível. Vamos tentar novamente.';
    }
    setTimeout(poll, 1800);
  };
  setTimeout(poll, 1000);
}
