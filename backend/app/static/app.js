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
const rankChart = document.getElementById('rank-chart');
// Two places a row table can be drawn: the record's own, and the modal's picker.
const legacyRows = document.getElementById('card-rows');
const twinMount = document.getElementById('twin');
const scoreRows = document.getElementById('score-rows');
const legacyTable = document.getElementById('legacy-table');
const gameChips = document.getElementById('games');
const thumb = document.getElementById('thumb');
const thumbImg = thumb.querySelector('img');
const modal = document.getElementById('modal');
const modalInspect = document.getElementById('modal-inspect');
const modalJson = document.getElementById('modal-json');
const jsonButtons = [...document.querySelectorAll('.json-open')];
const modalShot = document.getElementById('modal-shot');
const modalImg = document.getElementById('modal-img');
const modalTwin = document.getElementById('modal-twin-mount');
const modalLegacy = document.getElementById('modal-legacy');
const modalLegacyRows = document.getElementById('modal-legacy-rows');
const submitterStatus = document.getElementById('submitter-status');

let current = null;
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

// The thumbnail opens the screenshot beside its twin; a JSON button opens the record
// as it is actually stored. The scores and the picking of a submitter stay on the page.
thumb.addEventListener('click', (e) => { e.preventDefault(); openModal('inspect'); });
jsonButtons.forEach((button) => {
  button.addEventListener('click', () => openModal('json', button.dataset.json));
});
document.getElementById('modal-close').addEventListener('click', closeModal);
modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeModal(); });

// What each button shows, and what to call it. A record read before the twin existed
// has no panel to show, and one read before the table was transcribed has no stats,
// so a button appears only when its structure does.
const JSON_VIEWS = {
  panel: { title: 'Panel JSON', of: (e) => e.panel,
           note: 'the screen as the reader transcribed it' },
  stats: { title: 'Stats JSON', of: (e) => e.stats,
           note: 'the panel projected into rows' },
  report: { title: 'Report JSON', of: (e) => e.report,
            note: 'what this battle is stored as' },
};

function openModal(mode, which) {
  if (!current) return;
  const view = mode === 'json' ? JSON_VIEWS[which] : null;
  if (mode === 'json' && (!view || !view.of(current))) return;

  modalInspect.hidden = mode !== 'inspect';
  modalJson.hidden = mode !== 'json';
  modal.classList.toggle('wide', mode === 'inspect');
  modal.setAttribute('aria-label', mode === 'inspect'
    ? 'The screenshot beside the parsed record' : `${view.title} for this battle`);

  if (mode === 'inspect') fillInspect(current);
  else {
    document.getElementById('json-title').textContent = view.title;
    document.getElementById('json-note').textContent = view.note;
    document.getElementById('json-body').innerHTML = colorizeJson(view.of(current));
  }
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
    const line = el('div', `row r-card${isSubmitter ? ' is-submitter' : ''}`);
    // An enemy row's deployed strength is one of the values summed into E, so it is
    // marked here the same way the inspector marks it.
    const feeds = row.team !== ownTeam && row.men_deployed !== null;
    line.append(
      el('span', 'mark', isSubmitter ? '▸' : ''),
      el('span', null, row.player || '(unnamed)'),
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

  // A button for each structure this record actually has, and none for the ones it
  // does not: a record read before the twin existed carries no panel.
  jsonButtons.forEach((button) => {
    button.hidden = !JSON_VIEWS[button.dataset.json].of(envelope);
  });
}


// Every player this panel can score, best first, with the terms each score is
// reckoned from and a bar to compare them by. The twin above says what the panel
// said; this says what it was worth.
function renderScoreboard(envelope) {
  const rows = playerScores(envelope);
  const note = document.getElementById('scoreboard-note');
  scoreRows.innerHTML = '';
  if (!rows.length) {
    note.textContent = '';
    return;
  }

  const scored = rows.filter((row) => row.score !== null);
  const best = scored.length ? scored[0].score : 0;
  note.textContent = scored.length === rows.length
    ? `scores available for all ${rows.length} players`
    : `scores available for ${scored.length} of ${rows.length} players \u2014 screenshot shows`
      + ` kills for only those ${scored.length}`;

  rows.forEach((row) => {
    const line = el('div', `row r-score${row.isSubmitter ? ' is-submitter' : ''}`
      + `${row.score === null ? ' unscored' : ''}`);
    line.append(
      el('span', 'mark', row.isSubmitter ? '\u25b8' : ''),
      whoCell(row),
      el('span', 'terms', row.score === null
        ? 'kills not on this panel'
        : `${fmtInt(row.kills)} / ${fmtInt(row.enemyDeployed)} \u00b7 ${row.teamSize}`),
      scoreBar(row.score, best),
      el('span', 'val', row.score === null ? '\u2014' : `S = ${fmtScore(row.score)}`),
    );
    scoreRows.appendChild(line);
  });
}

// The name is the control: clicking it says this row is you, and the record is
// re-derived from it — no second reading of the screenshot, since the table it is
// derived from was stored with it. A record read before the table was transcribed
// has nothing to choose between, so its name is plain text.
function whoCell(row) {
  // A player this panel cannot score is not a player to file it under: their kills
  // were never on screen, and filing it under them would store a nought that reads
  // like a real result everywhere it is counted afterwards.
  if (row.isSubmitter || row.score === null
      || !current || !current.submitter_selectable) {
    const plain = el('span', 'who', row.player);
    if (row.isSubmitter) {
      plain.title = `${row.player} is the player this battle is filed under`;
    } else if (row.score === null) {
      plain.title = 'This panel shows no kills for this army, so the battle cannot'
        + ' be filed under this player';
    }
    return plain;
  }
  const button = el('button', 'who pick-name', row.player);
  button.type = 'button';
  button.title = `File this battle under ${row.player}`;
  button.addEventListener('click', () => setSubmitter(row.index));
  return button;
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

// The game the reader settled on, lit in the row of supported titles.
function markGame(game) {
  gameChips.querySelectorAll('span').forEach((chip) => {
    chip.className = chip.dataset.game === game ? 'gtab-on' : 'gtab';
  });
}

// Where this battle falls among the ones already recorded for its own game, drawn
// rather than described: every score on record for that game as bars, and this one
// as a line standing in them. The battle itself is kept out of the bars, so it is
// measured against the others rather than against itself.
const RANK_PLOT = { w: 220, h: 96, top: 6, bottom: 18, left: 2, right: 2 };
const RANK_BINS = 12;

async function renderRank(envelope, score) {
  const game = envelope.report.game;
  const others = scoredRecords(await loadResults())
    .filter((row) => row.game === game && row.id !== envelope.report.id)
    .map((row) => row.score);

  drawRank(others, score);

  if (score === null) { rankLine.textContent = ''; return; }
  if (!others.length) {
    rankLine.textContent = `first ${shortGame(game)} battle on record`;
    return;
  }
  const pct = percentile(score, others);
  const spread = sampleStats(others);
  const z = spread && spread.sd > 0 ? (score - spread.mean) / spread.sd : null;
  rankLine.textContent = `${ordinal(pct)} of ${others.length} ${shortGame(game)}`
    + `${others.length === 1 ? ' battle' : ' battles'}`
    + `${z === null ? '' : ` · z ${fmtSigned(z, 2)}`}`;
}

function drawRank(others, score) {
  rankChart.replaceChildren();
  if (!others.length && score === null) return;

  const all = score === null ? others : others.concat(score);
  const top = Math.max(...all, 0.01);
  const width = top / RANK_BINS;
  const counts = new Array(RANK_BINS).fill(0);
  others.forEach((v) => { counts[Math.min(Math.floor(v / width), RANK_BINS - 1)] += 1; });
  const here = score === null ? -1 : Math.min(Math.floor(score / width), RANK_BINS - 1);

  const floorY = RANK_PLOT.h - RANK_PLOT.bottom;
  const span = RANK_PLOT.w - RANK_PLOT.left - RANK_PLOT.right;
  const x = (v) => RANK_PLOT.left + (v / top) * span;
  const peak = Math.max(...counts, 1);
  const slot = span / RANK_BINS;

  rankChart.appendChild(svgEl('line', {
    x1: RANK_PLOT.left, y1: floorY, x2: RANK_PLOT.left + span, y2: floorY,
    class: 'floor',
  }));
  counts.forEach((n, i) => {
    if (!n) return;
    const height = (n / peak) * (floorY - RANK_PLOT.top);
    rankChart.appendChild(svgEl('rect', {
      x: RANK_PLOT.left + i * slot + 0.5, y: floorY - height,
      width: Math.max(1.5, slot - 1.5), height,
      class: i === here ? 'bin bin-here' : 'bin',
    }));
  });
  // This battle stands in the bars rather than among them, so it is not mistaken for
  // one of the scores it is being measured against.
  if (score !== null) {
    rankChart.appendChild(svgEl('line', {
      x1: x(score), y1: RANK_PLOT.top - 2, x2: x(score), y2: floorY + 4, class: 'here',
    }));
  }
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
  scoreRows.classList.add('busy');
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
    scoreRows.classList.remove('busy');
  }
}

function show(envelope) {
  current = envelope;
  markGame(envelope.report.game);
  parseTitle.textContent = 'Parsed';
  renderMeta(envelope);
  renderRecord(envelope);
  renderScoreboard(envelope);
  renderRank(envelope, recordScore(envelope));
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

// ── Upload ────────────────────────────────────────────────────────────────────

// The bar says a read is under way; the seconds say how long it has been under way.
// Neither claims to know how much is left, because nothing here does.
const READING = 'Counting the fallen';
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
    progressNote.textContent = `${READING} \u00b7 ${seconds}s`;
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
function clearResult(showPreview = false) {
  current = null;
  lastReadSeconds = null;

  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = null;
  thumb.classList.add('empty');
  thumb.classList.remove('preview');
  thumb.setAttribute('aria-label', 'Inspect the screenshot beside the parsed record');
  thumbImg.removeAttribute('src');
  modalImg.removeAttribute('src');

  parseTitle.textContent = 'Progress';
  parseMeta.textContent = '';
  document.getElementById('scoreboard-note').textContent = '';
  scoreRows.innerHTML = '';
  markGame(null);

  twinMount.hidden = true;
  twinMount.innerHTML = '';
  legacyTable.hidden = true;
  legacyTable.classList.remove('preview-table');
  legacyRows.innerHTML = '';

  jsonButtons.forEach((button) => { button.hidden = true; });

  submitterStatus.textContent = '';
  submitterStatus.className = 'submitter-status';
  rankLine.textContent = '';
  rankChart.replaceChildren();

  if (showPreview) renderParsePreview();
}

function renderParsePreview() {
  parseTitle.textContent = 'Progress';
  parseMeta.textContent = '';
  thumb.classList.add('preview');
  thumb.setAttribute('aria-label', 'Screenshot placeholder');

  legacyTable.hidden = false;
  legacyTable.classList.add('preview-table');
  for (let i = 0; i < 4; i += 1) {
    const line = el('div', 'row r-card preview-row');
    for (let cell = 0; cell < 6; cell += 1) line.appendChild(el('span'));
    legacyRows.appendChild(line);
  }
  for (let i = 0; i < 3; i += 1) {
    const line = el('div', 'row r-score preview-row');
    for (let cell = 0; cell < 5; cell += 1) line.appendChild(el('span'));
    scoreRows.appendChild(line);
  }
}

async function upload(file) {
  statusLine.className = '';
  statusLine.textContent = '';
  drop.classList.add('busy');
  startProgress();

  // The battle on the card is not this file's, so it goes before the read starts
  // rather than after it finishes. The newly selected screenshot is put in the fixed
  // frame immediately, so OCR never swaps it for an unrelated empty-state symbol.
  clearResult();
  const objectUrl = URL.createObjectURL(file);
  currentObjectUrl = objectUrl;
  thumbImg.src = objectUrl;
  modalImg.src = objectUrl;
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
    // The screenshot appears with the numbers read off it, not before them.
    show(envelope);
  } catch (err) {
    // Nothing was read, so return to the quiet initial skeleton. clearResult also
    // releases the selected file's object URL.
    clearResult(true);
    statusLine.className = 'error';
    statusLine.textContent = `The scribes could not read this battle: ${err.message}`;
  } finally {
    drop.classList.remove('busy');
    stopProgress();
  }
}

// The card holds its shape before anything is read, by the same reckoning that
// empties it between two reads, so the two states cannot drift apart.
clearResult(true);
