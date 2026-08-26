// Upload page: drop a screenshot, show what the reader made of it.
//
// The card below the dropzone is the /analyze answer laid out the way the game's own
// panel lays it out — the table as transcribed, the submitted row picked out, and
// every deployed value that feeds the enemy total marked — so the derivation can be
// checked against the screenshot rather than taken on trust.

const drop = document.getElementById('drop');
const progress = document.getElementById('progress');
const progressNote = document.getElementById('progress-note');
const fileInput = document.getElementById('file');
const statusLine = document.getElementById('status');
const parseMeta = document.getElementById('parse-meta');
const rankLine = document.getElementById('rank-line');
const cardRows = document.getElementById('card-rows');
const gameChips = document.getElementById('games');
const thumb = document.getElementById('thumb');
const thumbImg = thumb.querySelector('img');
const modal = document.getElementById('modal');
const modalImageBox = document.getElementById('modal-image');
const modalImg = modalImageBox.querySelector('img');
const statsPanel = document.getElementById('stats-panel');
const statsTable = document.getElementById('stats-table');
const inspectBtn = document.getElementById('inspect');
const changeBtn = document.getElementById('change-submitter');
const submitterStatus = document.getElementById('submitter-status');

let current = null;
// The row the reader has picked out of the table and not yet committed. Null means
// the card still shows the submitter it was stored with.
let pendingIndex = null;
let currentObjectUrl = null;
let lastReadSeconds = null;

drop.addEventListener('click', () => fileInput.click());
drop.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
});
drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', (e) => {
  e.preventDefault();
  drop.classList.remove('over');
  if (e.dataTransfer.files.length) upload(e.dataTransfer.files[0]);
});
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) upload(fileInput.files[0]);
});

thumb.addEventListener('click', (e) => { e.preventDefault(); if (current) openModal(); });
inspectBtn.addEventListener('click', openModal);
document.getElementById('modal-close').addEventListener('click', closeModal);
modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
modalImageBox.addEventListener('click', (e) => {
  if (e.target === modalImg) modalImageBox.classList.toggle('zoomed');
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

changeBtn.addEventListener('click', () => {
  if (pendingIndex !== null) setSubmitter(pendingIndex);
});

function openModal() {
  if (!current) return;
  modal.hidden = false;
  document.body.style.overflow = 'hidden';
  document.getElementById('modal-close').focus();
}
function closeModal() {
  modal.hidden = true;
  modalImageBox.classList.remove('zoomed');
  document.body.style.overflow = '';
}

// ── The card ──────────────────────────────────────────────────────────────────

// Clicking a name picks that row out; nothing is re-derived until the button below
// the table is pressed. The row already submitted is what a pick would change FROM,
// so clicking it clears the pick instead of setting one, and a row the panel's unit
// cards cannot be credited to would only earn a 409, so it is not pickable at all.
function playerCell(row, index, isSubmitter, envelope) {
  const name = row.player || '(unnamed)';
  const teamOnly = envelope.submitter_team_only;
  const barred = teamOnly !== null && teamOnly !== undefined && row.team !== teamOnly;

  if (!envelope.submitter_selectable) return el('span', null, name);
  if (isSubmitter) {
    const chosen = el('button', 'pick-name', name);
    chosen.type = 'button';
    chosen.title = `${name} is the submitter this battle is credited to`;
    chosen.addEventListener('click', () => pick(null));
    return chosen;
  }
  if (barred) {
    const plain = el('span', 'barred', name);
    plain.title = `This ${envelope.report.game} panel holds team ${teamOnly}'s unit `
      + 'cards only, so its kills cannot be credited to this player.';
    return plain;
  }
  const button = el('button', 'pick-name', name);
  button.type = 'button';
  button.title = `Pick ${name}, then press Change submitter`;
  button.addEventListener('click', () => pick(index));
  return button;
}

// Picking is local: it moves a mark in the table and arms the button. Picking the row
// already credited, or the same row twice, disarms it again.
function pick(index) {
  if (reckoning) return;
  pendingIndex = index === pendingIndex || index === (current && current.submitter_index)
    ? null : index;
  submitterStatus.textContent = '';
  submitterStatus.className = 'submitter-status';
  renderCardRows(current);
  armChangeButton();
}

// The button is only pressable with a different name picked, and says whose name.
function armChangeButton() {
  const rows = current && current.stats && current.stats.rows;
  const picked = pendingIndex !== null && rows ? rows[pendingIndex] : null;
  changeBtn.disabled = picked === null || reckoning;
  changeBtn.className = picked === null ? 'gtab' : 'gtab-on';
  changeBtn.title = picked === null
    ? 'Pick a different name in the table first'
    : `Credit this battle to ${picked.player || '(unnamed)'}`;
}

// A cell holding one marked value: the grid cell aligns, the inner span carries the
// underline so it ends where the number does.
function wrap(inner) {
  const cell = el('span');
  cell.appendChild(inner);
  return cell;
}

// The three columns the card shows out of the seven a table can hold: the ones the
// score is reckoned from. The rest stay in the inspector's full table.
function renderCardRows(envelope) {
  const stats = envelope.stats;
  const report = envelope.report;
  cardRows.innerHTML = '';

  // A record stored before the whole table was transcribed has one row to show: its
  // own totals, under the name it was filed with.
  if (!stats || !Array.isArray(stats.rows) || !stats.rows.length) {
    const row = el('div', 'row r-card is-submitter');
    row.append(
      el('span', 'mark', '▸'),
      el('span', null, report.player || '(unnamed)'),
      el('span', 'team', '—'),
      wrap(el('span', 'feeds', fmtInt(report.total_deployed))),
      el('span', null, '—'),
      el('span', 'kills', fmtInt(report.total_killed)),
    );
    cardRows.appendChild(row);
    return;
  }

  const ownTeam = stats.rows[envelope.submitter_index]
    ? stats.rows[envelope.submitter_index].team : null;

  stats.rows.forEach((row, i) => {
    const isSubmitter = i === envelope.submitter_index;
    const isPicked = i === pendingIndex;
    const line = el('div', `row r-card${isSubmitter ? ' is-submitter' : ''}`
      + `${isPicked ? ' is-picked' : ''}`);
    // An enemy row's deployed strength is one of the values summed into E, so it is
    // marked here the same way the inspector marks it.
    const feeds = row.team !== ownTeam && row.men_deployed !== null;
    line.append(
      el('span', 'mark', isSubmitter ? '▸' : (isPicked ? '▹' : '')),
      playerCell(row, i, isSubmitter, envelope),
      el('span', 'team', fmtInt(row.team)),
      // The underline marks the value, not its column, so it is drawn on an inner span.
      feeds ? wrap(el('span', 'feeds', fmtInt(row.men_deployed)))
        : el('span', null, fmtInt(row.men_deployed)),
      el('span', null, fmtInt(row.men_lost)),
      el('span', isSubmitter ? 'kills' : null,
        isSubmitter ? fmtInt(report.total_killed) : fmtInt(row.enemies_killed)),
    );
    cardRows.appendChild(line);
  });
}

// The game the reader settled on, lit in the row of supported titles.
function markGame(game) {
  gameChips.querySelectorAll('span').forEach((chip) => {
    chip.className = chip.dataset.game === game ? 'gtab-on' : 'gtab';
  });
}

function renderTiles(envelope) {
  const { total_killed: killed, total_deployed: deployed } = envelope.report;
  const ratio = deployed > 0 ? killed / deployed : null;
  const counted = teamSize(envelope.stats, envelope.submitter_index);
  const n = counted === null ? 1 : counted;
  const score = ratio === null ? null : n * ratio;

  document.getElementById('stat-killed').textContent = fmtInt(killed);
  document.getElementById('stat-deployed').textContent = fmtInt(deployed);
  document.getElementById('stat-ke').textContent = fmtScore(ratio);
  document.getElementById('stat-score').textContent = fmtScore(score);

  // The same reckoning written out with this battle's own numbers in it.
  document.getElementById('formula-terms').textContent =
    `K ${fmtInt(killed)} · E ${fmtInt(deployed)} · K/E ${fmtScore(ratio)}`
    + ` · N ${counted === null ? `${n} (assumed)` : n}`;
  document.getElementById('formula-score').textContent = `Score ${fmtScore(score)}`;
  return score;
}

// Where this battle falls among the ones already recorded for its own game. The
// battle on the card is kept out of the comparison, so it is measured against the
// others rather than against itself.
async function renderRank(envelope, score) {
  const game = envelope.report.game;
  const others = scoredRecords(await loadResults())
    .filter((row) => row.game === game && row.id !== envelope.report.id)
    .map((row) => row.score);

  if (score === null) { rankLine.textContent = 'no score to rank'; return; }
  if (!others.length) {
    rankLine.textContent = `first ${shortGame(game)} battle on record`;
    return;
  }
  const pct = percentile(score, others);
  const spread = sampleStats(others);
  const z = spread && spread.sd > 0 ? (score - spread.mean) / spread.sd : null;
  rankLine.textContent =
    `${ordinal(pct)} percentile of ${others.length} ${shortGame(game)} battle`
    + `${others.length === 1 ? '' : 's'}${z === null ? '' : ` · z ${fmtSigned(z, 2)}`}`;
}

function renderMeta(envelope) {
  const stats = envelope.stats;
  parseMeta.textContent = [
    shortGame(envelope.report.game),
    stats && stats.outcome,
    stats && stats.duration,
    lastReadSeconds === null ? null : `read in ${lastReadSeconds.toFixed(1)}s`,
  ].filter(Boolean).join(' · ');
}

// Picking a different player re-derives the record from the table already stored with
// it — no second reading of the screenshot. Both controls come through here: the
// dropdown's Apply, and a click on a name in the table.
let reckoning = false;

async function setSubmitter(index) {
  if (!current || reckoning || index === current.submitter_index) return;
  reckoning = true;
  changeBtn.disabled = true;
  cardRows.classList.add('busy');
  submitterStatus.className = 'submitter-status';
  submitterStatus.textContent = 'Re-reckoning…';
  try {
    const res = await fetch(`/results/${current.report.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ submitter_index: index }),
    });
    const { data: envelope, text } = await readBody(res);
    if (!res.ok || !envelope) throw new Error(failureMessage(res, envelope, text));
    show(envelope);
    submitterStatus.textContent = '';
  } catch (err) {
    submitterStatus.className = 'submitter-status error';
    submitterStatus.textContent = err.message;
  } finally {
    reckoning = false;
    cardRows.classList.remove('busy');
    armChangeButton();
  }
}

function show(envelope) {
  current = envelope;
  pendingIndex = null;
  markGame(envelope.report.game);
  renderMeta(envelope);
  const score = renderTiles(envelope);
  renderCardRows(envelope);
  inspectBtn.disabled = false;
  armChangeButton();
  fillModal(envelope);
  renderRank(envelope, score);
}

// ── Inspector ─────────────────────────────────────────────────────────────────

// Chips let you tick each extracted value off against the screenshot. Pass `rows` —
// the model's card grid, empty slots included — to lay them out in the screenshot's
// own rows instead of one wrapped run. Numbering runs over the real values only, so
// it matches the kill_values order.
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
  // Equal-width columns across every row, counting empty slots too, so each chip
  // sits under the card it came from.
  target.style.setProperty('--cols', Math.max(...rows.map((r) => r.length)));
  let n = 0;
  rows.forEach((row) => {
    const line = el('div', 'chip-row');
    row.forEach((slot) => {
      // An empty card slot holds its column so the row below still lines up.
      line.appendChild(slot === null ? el('span', 'chip-gap') : chip(slot, ++n));
    });
    target.appendChild(line);
  });
}

function chip(value, index) {
  const node = el('span', 'chip', value.toLocaleString());
  node.appendChild(el('sup', null, index));
  return node;
}

function colorizeJson(obj) {
  const escaped = JSON.stringify(obj, null, 2)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return escaped.replace(
    /("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?)/g,
    (match, str, colon, num) => {
      if (str) return `<span class="${colon ? 'tok-key' : 'tok-str'}">${str}</span>${colon || ''}`;
      return `<span class="tok-num">${num}</span>`;
    },
  );
}

// Every number column any game's table can hold, in reading order. A game fills the
// ones its panel shows, so the table renders only the columns some row actually has.
const STAT_COLUMNS = [
  ['men_deployed', 'dep'],
  ['men_lost', 'lost'],
  ['men_remaining', 'rem'],
  ['enemies_killed', 'kill'],
  ['prisoners', 'pris'],
  ['skill_rating', 'rating'],
  ['rating_change', '±'],
];

function presentColumns(rows) {
  return STAT_COLUMNS.filter(([field]) =>
    rows.some((row) => row[field] !== null && row[field] !== undefined));
}

// A rating change reads as a change only with its sign on it.
function cellText(field, value) {
  if (value === null || value === undefined) return '—';
  if (field === 'rating_change' && value > 0) return `+${value.toLocaleString()}`;
  return value.toLocaleString();
}

// The whole transcribed table, laid out like the panel it came from: team blocks
// split by a labelled rule, the submitted player's row picked out, and every deployed
// value that feeds enemy_deployed_values marked.
function renderStatsTable(stats, submitterIndex) {
  statsTable.innerHTML = '';
  const rows = stats.rows;
  const ownTeam = rows[submitterIndex] ? rows[submitterIndex].team : null;
  const columns = presentColumns(rows);

  const head = document.createElement('thead');
  const headRow = document.createElement('tr');
  headRow.appendChild(el('th', null, 'player'));
  columns.forEach(([, label]) => headRow.appendChild(el('th', 'num', label)));
  head.appendChild(headRow);
  statsTable.appendChild(head);

  const body = document.createElement('tbody');
  rows.forEach((row, i) => {
    if (i > 0 && row.team !== rows[i - 1].team) {
      const rule = document.createElement('tr');
      rule.className = 'team-rule';
      const label = el('td', null, `team ${row.team}`);
      label.colSpan = columns.length + 1;
      rule.appendChild(label);
      body.appendChild(rule);
    }
    const tr = document.createElement('tr');
    if (i === submitterIndex) tr.className = 'is-submitter';
    tr.appendChild(el('td', 'player', row.player || '—'));
    columns.forEach(([field]) => {
      const value = row[field];
      const feeds = field === 'men_deployed' && row.team !== ownTeam && value !== null;
      tr.appendChild(el('td', feeds ? 'num feeds' : 'num', cellText(field, value)));
    });
    body.appendChild(tr);
  });
  statsTable.appendChild(body);
}

function fillModal(envelope) {
  const body = envelope.report;
  const stats = envelope.stats;
  document.getElementById('modal-game').textContent = body.game;
  // The panel's own verdict, and — for a game that times the battle — its clock.
  document.getElementById('meta-outcome').textContent =
    [stats && stats.outcome, stats && stats.duration].filter(Boolean).join(' · ');

  statsPanel.hidden = !stats;
  document.getElementById('stats-json-block').hidden = !stats;
  // A table needs more of the modal than a couple of chip rows do.
  document.querySelector('.modal-inner').classList.toggle('with-table', Boolean(stats));
  if (stats) {
    document.getElementById('meta-rows').textContent =
      `${stats.rows.length} row${stats.rows.length === 1 ? '' : 's'}`;
    renderStatsTable(stats, envelope.submitter_index);
    document.getElementById('stats-json').innerHTML = colorizeJson(stats);
  }

  const killRows = body.kill_rows && body.kill_rows.length > 1 ? body.kill_rows : null;
  const shape = killRows
    ? ` · ${killRows.map((r) => r.filter((v) => v !== null).length).join('-')}`
    : '';
  document.getElementById('meta-kills').innerHTML =
    `${body.kill_values.length} value${body.kill_values.length === 1 ? '' : 's'}${shape}`
    + ` · total <b>${body.total_killed.toLocaleString()}</b>`;
  document.getElementById('meta-deployed').innerHTML =
    `${body.enemy_deployed_values.length} value${body.enemy_deployed_values.length === 1 ? '' : 's'}`
    + ` · total <b>${body.total_deployed.toLocaleString()}</b>`;
  renderChips(document.getElementById('chips-kills'), body.kill_values, killRows);
  renderChips(document.getElementById('chips-deployed'), body.enemy_deployed_values);
  document.getElementById('report-json').innerHTML = colorizeJson(body);
}

// ── Upload ────────────────────────────────────────────────────────────────────

// The bar says a read is under way; the seconds say how long it has been under way.
// Neither claims to know how much is left, because nothing here does.
const READING = 'The scribes are counting the fallen…';
let progressTimer = null;

function startProgress() {
  const started = performance.now();
  progressNote.textContent = READING;
  progress.hidden = false;
  progressTimer = setInterval(() => {
    const seconds = Math.round((performance.now() - started) / 1000);
    progressNote.textContent = `${READING} ${seconds}s`;
  }, 1000);
}

function stopProgress() {
  clearInterval(progressTimer);
  progressTimer = null;
  progress.hidden = true;
  progressNote.textContent = '';
}


async function upload(file) {
  statusLine.className = '';
  statusLine.textContent = '';
  drop.classList.add('busy');
  startProgress();

  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = URL.createObjectURL(file);
  thumbImg.src = currentObjectUrl;
  modalImg.src = currentObjectUrl;
  thumb.classList.remove('empty');

  const form = new FormData();
  form.append('file', file);
  const started = performance.now();
  try {
    const res = await fetch('/analyze', { method: 'POST', body: form });
    const { data: envelope, text } = await readBody(res);
    if (!res.ok || !envelope) throw new Error(failureMessage(res, envelope, text));
    lastReadSeconds = (performance.now() - started) / 1000;
    statusLine.className = '';
    statusLine.textContent = '';
    show(envelope);
  } catch (err) {
    statusLine.className = 'error';
    statusLine.textContent = `The scribes could not read this battle: ${err.message}`;
  } finally {
    drop.classList.remove('busy');
    stopProgress();
  }
}

// The card holds its shape before anything is read: dashes in every slot, nothing
// clickable, no numbers to mistake for a result.
document.getElementById('formula-terms').textContent = 'K — · E — · K/E — · N —';
document.getElementById('formula-score').textContent = 'Score —';
