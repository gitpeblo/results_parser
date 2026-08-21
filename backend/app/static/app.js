const drop = document.getElementById('drop');
const fileInput = document.getElementById('file');
const status = document.getElementById('status');
const card = document.getElementById('result-card');
const thumb = document.getElementById('thumb');
const thumbImg = thumb.querySelector('img');
const modal = document.getElementById('modal');
const modalImageBox = document.getElementById('modal-image');
const modalImg = modalImageBox.querySelector('img');

drop.addEventListener('click', () => fileInput.click());
drop.addEventListener('keydown', e => {
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
});
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => {
  e.preventDefault();
  drop.classList.remove('over');
  if (e.dataTransfer.files.length) upload(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) upload(fileInput.files[0]);
});

thumb.addEventListener('click', e => { e.preventDefault(); openModal(); });
document.getElementById('inspect').addEventListener('click', openModal);
document.getElementById('modal-close').addEventListener('click', closeModal);
modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });
modalImageBox.addEventListener('click', e => {
  if (e.target === modalImg) modalImageBox.classList.toggle('zoomed');
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
});

function openModal() {
  modal.hidden = false;
  document.body.style.overflow = 'hidden';
  document.getElementById('modal-close').focus();
}
function closeModal() {
  modal.hidden = true;
  modalImageBox.classList.remove('zoomed');
  document.body.style.overflow = '';
}

// Chips let you tick each extracted value off against the screenshot.
// Pass `rows` — the model's card grid, empty slots included — to lay them out in
// the screenshot's own rows instead of one wrapped run. Numbering runs over the
// real values only, so it matches the kill_values order.
function renderChips(target, values, rows) {
  target.innerHTML = '';
  target.classList.toggle('grid', Boolean(rows));
  if (!values.length) {
    target.innerHTML = '<span class="chip">none found</span>';
    return;
  }
  if (!rows) {
    values.forEach((v, i) => target.appendChild(chip(v, i + 1)));
    return;
  }
  // Equal-width columns across every row, counting empty slots too, so each
  // chip sits under the card it came from.
  target.style.setProperty('--cols', Math.max(...rows.map((r) => r.length)));
  let n = 0;
  rows.forEach((row) => {
    const line = document.createElement('div');
    line.className = 'chip-row';
    row.forEach((slot) => {
      if (slot === null) {
        // An empty card slot holds its column so the row below still lines up.
        const gap = document.createElement('span');
        gap.className = 'chip-gap';
        line.appendChild(gap);
        return;
      }
      line.appendChild(chip(slot, ++n));
    });
    target.appendChild(line);
  });
}

function chip(value, index) {
  const el = document.createElement('span');
  el.className = 'chip';
  el.textContent = value.toLocaleString();
  const idx = document.createElement('sup');
  idx.textContent = index;
  el.appendChild(idx);
  return el;
}

function colorizeJson(obj) {
  const escaped = JSON.stringify(obj, null, 2)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return escaped.replace(
    /("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?)/g,
    (match, str, colon, num) => {
      if (str) return `<span class="${colon ? 'tok-key' : 'tok-str'}">${str}</span>${colon || ''}`;
      return `<span class="tok-num">${num}</span>`;
    }
  );
}

function fillModal(body) {
  document.getElementById('modal-game').textContent = body.game;
  const killRows = body.kill_rows && body.kill_rows.length > 1 ? body.kill_rows : null;
  const shape = killRows
    ? ` · ${killRows.map((r) => r.filter((v) => v !== null).length).join('-')}`
    : '';
  document.getElementById('meta-kills').innerHTML =
    `${body.kill_values.length} value${body.kill_values.length === 1 ? '' : 's'}${shape} · total <b>${body.total_killed.toLocaleString()}</b>`;
  document.getElementById('meta-deployed').innerHTML =
    `${body.enemy_deployed_values.length} value${body.enemy_deployed_values.length === 1 ? '' : 's'} · total <b>${body.total_deployed.toLocaleString()}</b>`;
  renderChips(document.getElementById('chips-kills'), body.kill_values, killRows);
  renderChips(document.getElementById('chips-deployed'), body.enemy_deployed_values);
  document.getElementById('raw-json').innerHTML = colorizeJson(body);
}

let currentObjectUrl = null;

async function upload(file) {
  status.className = 'working';
  status.textContent = 'The scribes are counting the fallen… (this takes up to half a minute)';
  card.hidden = true;
  drop.classList.add('busy');

  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = URL.createObjectURL(file);
  thumbImg.src = currentObjectUrl;
  modalImg.src = currentObjectUrl;

  const form = new FormData();
  form.append('file', file);
  try {
    const res = await fetch('/analyze', { method: 'POST', body: form });
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail || res.statusText);

    status.className = '';
    status.textContent = '';
    document.getElementById('game-badge').textContent = body.game;
    document.getElementById('stat-killed').textContent = body.total_killed.toLocaleString();
    document.getElementById('stat-deployed').textContent = body.total_deployed.toLocaleString();
    fillModal(body);
    card.hidden = false;
  } catch (err) {
    status.className = 'error';
    status.textContent = 'The scribes could not read this battle: ' + err.message;
  } finally {
    drop.classList.remove('busy');
  }
}
