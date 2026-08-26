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
const parseTitle = document.getElementById('parse-title');
const rankLine = document.getElementById('rank-line');
// Two places a row table can be drawn: the record's own, and the modal's picker.
const legacyRows = document.getElementById('card-rows');
const pickerRows = document.getElementById('picker-rows');
const twinMount = document.getElementById('twin');
const scoreRows = document.getElementById('score-rows');
const legacyTable = document.getElementById('legacy-table');
const gameChips = document.getElementById('games');
const thumb = document.getElementById('thumb');
const thumbImg = thumb.querySelector('img');
const modal = document.getElementById('modal');
const modalInspect = document.getElementById('modal-inspect');
const modalScore = document.getElementById('modal-score');
const modalShot = document.getElementById('modal-shot');
const modalImg = document.getElementById('modal-img');
const modalTwin = document.getElementById('modal-twin-mount');
const modalLegacy = document.getElementById('modal-legacy');
const modalLegacyRows = document.getElementById('modal-legacy-rows');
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

// One shell, two things to look at: the screenshot beside its twin, or the score.
thumb.addEventListener('click', (e) => { e.preventDefault(); if (current) openModal('inspect'); });
inspectBtn.addEventListener('click', () => openModal('score'));
document.getElementById('modal-close').addEventListener('click', closeModal);
modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

changeBtn.addEventListener('click', () => {
  if (pendingIndex !== null) setSubmitter(pendingIndex);
});

function openModal(mode) {
  if (!current) return;
  modalInspect.hidden = mode !== 'inspect';
  modalScore.hidden = mode !== 'score';
  modal.classList.toggle('wide', mode === 'inspect');
  modal.setAttribute('aria-label', mode === 'inspect'
    ? 'The screenshot beside the parsed record' : 'How this battle scores');
  if (mode === 'inspect') fillInspect(current);
  modal.hidden = false;
  document.body.style.overflow = 'hidden';
  document.getElementById('modal-close').focus();
}

function closeModal() {
  modal.hidden = true;
  document.body.style.overflow = '';
  resetZoom();
}

// ── The inspector ─────────────────────────────────────────────────────────────

// The same record the page draws, drawn again at the size the screenshot is legible
// at, so a number can be checked against the pixels it was read from.
function fillInspect(envelope) {
  const panel = envelope.panel;
  const game = envelope.report.game;
  const stats = envelope.stats;
  document.getElementById('inspect-game').textContent = game;
  document.getElementById('inspect-outcome').textContent =
    [outcomeText(envelope), stats && stats.duration].filter(Boolean).join(' · ');

  const drawable = Boolean(panel) && twinSupports(game);
  modalTwin.hidden = !drawable;
  modalLegacy.hidden = drawable;
  if (drawable) renderTwin(game, panel, modalTwin);
  else renderCardRows(envelope, modalLegacyRows);

  // The pane is only its final size once the twin beside it has been laid out, and
  // the natural size is only known once the file has decoded.
  const ready = () => {
    resetZoom();
    const native = nativeZoom();
    document.getElementById('shot-hint').textContent =
      `${modalImg.naturalWidth}\u00d7${modalImg.naturalHeight}`
      + ` \u00b7 click to zoom to ${clickZoom().toFixed(1)}\u00d7`
      + (native > 1.05 ? ` (1:1 at ${native.toFixed(1)}\u00d7)` : '')
      + ' \u00b7 drag to pan \u00b7 click again to fit';
  };
  if (modalImg.complete && modalImg.naturalWidth) requestAnimationFrame(ready);
  else modalImg.addEventListener('load', ready, { once: true });
}

// Zoom sets the image's own width, so every step is drawn from the original file at
// the size shown rather than by stretching a copy already rasterised at fit size.
// Zoom 1 is the whole screenshot in the pane; NATIVE is where one image pixel is one
// screen pixel, which is as far as there is anything more to see.
const MAX_ZOOM = 6;
let zoom = 1;
let panX = 0;
let panY = 0;
let dragging = null;

// The width at which the whole screenshot fits the pane. Recomputed on open, because
// the pane's size depends on the window and on how wide the twin beside it wants to be.
function fitWidth() {
  const pane = modalShot.getBoundingClientRect();
  const w = modalImg.naturalWidth || 1;
  const h = modalImg.naturalHeight || 1;
  return Math.min(pane.width / w, pane.height / h) * w;
}

function applyZoom() {
  const pane = modalShot.getBoundingClientRect();
  const width = fitWidth() * zoom;
  const height = width * (modalImg.naturalHeight / (modalImg.naturalWidth || 1));
  modalImg.style.width = `${width}px`;
  modalImg.style.height = `${height}px`;
  modalImg.style.left = `${(pane.width - width) / 2 + panX}px`;
  modalImg.style.top = `${(pane.height - height) / 2 + panY}px`;
  modalShot.classList.toggle('zoomed', zoom > 1);
}

function resetZoom() {
  zoom = 1;
  panX = 0;
  panY = 0;
  applyZoom();
}

// How far zoom has to go before one image pixel is one screen pixel. Past this the
// browser is inventing detail, so the hint says where the real detail stops.
function nativeZoom() {
  const fit = fitWidth();
  return fit > 0 ? (modalImg.naturalWidth || 1) / fit : 1;
}

// One click in, one click out. The cursor says which the next click will do — a
// magnifier with a plus at fit, with a minus once zoomed.
//
// A drag ends in a pointerup too, so a click only counts if the pointer barely moved;
// anything further was someone looking around, not asking to zoom back out.
const CLICK_SLOP = 4;

// Where a click zooms to: 1:1 with the file, which is where its detail runs out.
// Floored so the gesture always does something visible, for a screenshot small
// enough that fitting it already enlarged it.
function clickZoom() {
  return Math.min(MAX_ZOOM, Math.max(2, nativeZoom()));
}

// Zoom about a point, keeping whatever is under it under it.
function zoomAbout(next, clientX, clientY) {
  if (next === zoom) return;
  const box = modalImg.getBoundingClientRect();
  const cx = clientX - (box.left + box.width / 2);
  const cy = clientY - (box.top + box.height / 2);
  const factor = next / zoom;
  panX -= cx * (factor - 1);
  panY -= cy * (factor - 1);
  zoom = next;
  if (zoom === 1) { panX = 0; panY = 0; }
  applyZoom();
}

modalShot.addEventListener('pointerdown', (e) => {
  dragging = { x: e.clientX - panX, y: e.clientY - panY,
               fromX: e.clientX, fromY: e.clientY, moved: false };
  try { modalShot.setPointerCapture(e.pointerId); } catch { /* drag without it */ }
});

modalShot.addEventListener('pointermove', (e) => {
  if (!dragging) return;
  if (Math.abs(e.clientX - dragging.fromX) > CLICK_SLOP
      || Math.abs(e.clientY - dragging.fromY) > CLICK_SLOP) dragging.moved = true;
  // Panning is only meaningful once the image is bigger than the pane holding it.
  if (zoom === 1 || !dragging.moved) return;
  modalShot.classList.add('dragging');
  panX = e.clientX - dragging.x;
  panY = e.clientY - dragging.y;
  applyZoom();
});

function endDrag(e) {
  if (!dragging) return;
  const wasClick = !dragging.moved;
  dragging = null;
  modalShot.classList.remove('dragging');
  if (wasClick) zoomAbout(zoom > 1 ? 1 : clickZoom(), e.clientX, e.clientY);
}
modalShot.addEventListener('pointerup', endDrag);
modalShot.addEventListener('pointercancel', () => {
  dragging = null;
  modalShot.classList.remove('dragging');
});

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
  renderCardRows(current, pickerRows);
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
function renderCardRows(envelope, target) {
  const stats = envelope.stats;
  const report = envelope.report;
  target.innerHTML = '';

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
    target.appendChild(row);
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
    target.appendChild(line);
  });
}

// The record: the panel drawn in its own shape where the reader returned one, and the
// generic table where it did not — a game whose prompt has not been reshaped yet, or a
// record stored before any of them were.
function renderRecord(envelope) {
  const panel = envelope.panel;
  const game = envelope.report.game;
  const drawable = Boolean(panel) && twinSupports(game);
  twinMount.hidden = !drawable;
  legacyTable.hidden = drawable;
  if (drawable) renderTwin(game, panel, twinMount);
  else renderCardRows(envelope, legacyRows);

  // The JSON blocks moved out of the modal with the record, so the record fills them.
  document.getElementById('panel-json-block').hidden = !panel;
  if (panel) document.getElementById('panel-json').innerHTML = colorizeJson(panel);
  document.getElementById('stats-json-block').hidden = !envelope.stats;
  if (envelope.stats) {
    document.getElementById('stats-json').innerHTML = colorizeJson(envelope.stats);
  }
  document.getElementById('report-json').innerHTML = colorizeJson(envelope.report);
}


// Every player this panel can score, best first, with the terms each score is
// reckoned from and a bar to compare them by. The twin above says what the panel
// said; this says what it was worth.
function renderScoreboard(envelope) {
  const rows = playerScores(envelope);
  const note = document.getElementById('scoreboard-note');
  scoreRows.innerHTML = '';
  if (!rows.length) {
    note.textContent = 'nothing read yet';
    scoreRows.appendChild(emptyScoreRow('every player this panel can score lands here'));
    return;
  }

  const scored = rows.filter((row) => row.score !== null);
  const best = scored.length ? scored[0].score : 0;
  note.textContent = scored.length === rows.length
    ? `all ${rows.length} players scored`
    : `${scored.length} of ${rows.length} scored \u2014 this panel shows`
      + ' one army\u2019s kills per side';

  rows.forEach((row) => {
    const line = el('div', `row r-score${row.isSubmitter ? ' is-submitter' : ''}`
      + `${row.score === null ? ' unscored' : ''}`);
    line.append(
      el('span', 'mark', row.isSubmitter ? '\u25b8' : ''),
      el('span', 'who', row.player),
      el('span', 'terms', row.score === null
        ? 'no kills shown for this army'
        : `${fmtInt(row.kills)} / ${fmtInt(row.enemyDeployed)} \u00b7 ${row.teamSize}`),
      scoreBar(row.score, best),
      el('span', 'val', fmtScore(row.score)),
    );
    scoreRows.appendChild(line);
  });
}

// Bars are read against each other, so the longest is the best score on this panel
// rather than some absolute a score never reaches.
function scoreBar(score, best) {
  const bar = el('div', 'bar');
  const fill = el('span');
  fill.style.width = score === null || !best
    ? '0%' : `${Math.max(2, (score / best) * 100)}%`;
  bar.appendChild(fill);
  return bar;
}

function emptyScoreRow(text) {
  const line = el('div', 'row r-score empty');
  line.append(el('span'), el('span', 'who', text), el('span'), el('span'), el('span'));
  return line;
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

// The verdict as the page should print it: English where the reader rendered one,
// and the panel's own words otherwise. stats.outcome stays verbatim, being the
// transcription rather than a caption.
function outcomeText(envelope) {
  const panel = envelope.panel;
  if (panel && (panel.verdict_en || panel.verdict)) return panel.verdict_en || panel.verdict;
  return (envelope.stats && envelope.stats.outcome) || null;
}

function renderMeta(envelope) {
  const stats = envelope.stats;
  parseMeta.textContent = [
    shortGame(envelope.report.game),
    outcomeText(envelope),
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
  pickerRows.classList.add('busy');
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
    pickerRows.classList.remove('busy');
    armChangeButton();
  }
}

function show(envelope) {
  current = envelope;
  pendingIndex = null;
  markGame(envelope.report.game);
  parseTitle.textContent = 'Parsed';
  renderMeta(envelope);
  const score = renderTiles(envelope);
  renderRecord(envelope);
  renderScoreboard(envelope);
  inspectBtn.disabled = false;
  armChangeButton();
  fillModal(envelope);
  renderRank(envelope, score);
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

// The modal is the derivation: the tiles and terms renderTiles wrote, the rank
// renderRank wrote, and the question those two depend on — which row is you.
function fillModal(envelope) {
  const stats = envelope.stats;
  document.getElementById('modal-game').textContent = envelope.report.game;
  // The panel's own verdict, and — for a game that times the battle — its clock.
  document.getElementById('meta-outcome').textContent =
    [outcomeText(envelope), stats && stats.duration].filter(Boolean).join(' · ');
  renderCardRows(envelope, pickerRows);
}

// ── Upload ────────────────────────────────────────────────────────────────────

// The bar says a read is under way; the seconds say how long it has been under way.
// Neither claims to know how much is left, because nothing here does.
const READING = 'The scribes are counting the fallen…';
let progressTimer = null;

function startProgress() {
  const started = performance.now();
  progressNote.textContent = READING;
  // The title steps aside for the bar rather than sitting beside it, so the header
  // says one thing at a time.
  parseTitle.hidden = true;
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
  parseTitle.hidden = false;
}


// Back to the state the page opens in: the crossed swords in the frame, dashes in
// every slot, nothing clickable, and no numbers left over from the battle before to
// be mistaken for this one's.
function clearResult() {
  current = null;
  pendingIndex = null;
  lastReadSeconds = null;

  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = null;
  thumb.classList.add('empty');
  thumbImg.removeAttribute('src');
  modalImg.removeAttribute('src');

  parseTitle.textContent = 'Last parse';
  parseMeta.textContent = 'nothing read yet';
  document.getElementById('scoreboard-note').textContent = 'nothing read yet';
  scoreRows.innerHTML = '';
  scoreRows.appendChild(emptyScoreRow('every player this panel can score lands here'));
  markGame(null);

  twinMount.hidden = true;
  twinMount.innerHTML = '';
  legacyTable.hidden = true;
  legacyRows.innerHTML = '';
  pickerRows.innerHTML = '';

  document.getElementById('panel-json-block').hidden = true;
  document.getElementById('stats-json-block').hidden = true;
  document.getElementById('report-json').textContent = '';

  ['stat-killed', 'stat-deployed', 'stat-ke', 'stat-score']
    .forEach((id) => { document.getElementById(id).textContent = '—'; });
  document.getElementById('formula-terms').textContent = 'K — · E — · K/E — · N —';
  document.getElementById('formula-score').textContent = 'Score —';

  inspectBtn.disabled = true;
  changeBtn.disabled = true;
  changeBtn.className = 'gtab';
  submitterStatus.textContent = '';
  submitterStatus.className = 'submitter-status';
  rankLine.textContent = 'no battle to rank yet';
}

async function upload(file) {
  statusLine.className = '';
  statusLine.textContent = '';
  drop.classList.add('busy');
  startProgress();

  // The battle on the card is not this file's, so it goes before the read starts
  // rather than after it finishes: the frame shows the swords for as long as there
  // is nothing to show, and never one battle's screenshot beside another's numbers.
  clearResult();
  const objectUrl = URL.createObjectURL(file);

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
    // The screenshot appears with the numbers read off it, not before them.
    currentObjectUrl = objectUrl;
    thumbImg.src = objectUrl;
    modalImg.src = objectUrl;
    thumb.classList.remove('empty');
    show(envelope);
  } catch (err) {
    // Nothing was read, so there is nothing to show: the frame keeps its swords.
    URL.revokeObjectURL(objectUrl);
    statusLine.className = 'error';
    statusLine.textContent = `The scribes could not read this battle: ${err.message}`;
  } finally {
    drop.classList.remove('busy');
    stopProgress();
  }
}

// The card holds its shape before anything is read, by the same reckoning that
// empties it between two reads, so the two states cannot drift apart.
clearResult();
