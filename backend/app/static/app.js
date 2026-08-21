const drop = document.getElementById('drop');
const fencing = document.getElementById('fencing');
const fileInput = document.getElementById('file');
const status = document.getElementById('status');
const card = document.getElementById('result-card');
const thumb = document.getElementById('thumb');
const thumbImg = thumb.querySelector('img');
const modal = document.getElementById('modal');
const modalImageBox = document.getElementById('modal-image');
const modalImg = modalImageBox.querySelector('img');
const statsPanel = document.getElementById('stats-panel');
const formulaBtn = document.getElementById('formula-btn');
const formulaOverlay = document.getElementById('formula-overlay');
const statsTable = document.getElementById('stats-table');
const submitterSelect = document.getElementById('submitter-select');
const submitterName = document.getElementById('submitter-name');
const submitterApply = document.getElementById('submitter-apply');
const submitterStatus = document.getElementById('submitter-status');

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
  if (e.key === 'Escape') { closeModal(); closeFormula(); }
});

formulaBtn.addEventListener('click', () => {
  formulaOverlay.hidden ? openFormula() : closeFormula();
});
document.getElementById('formula-close').addEventListener('click', closeFormula);
document.addEventListener('click', e => {
  if (formulaOverlay.hidden) return;
  if (!formulaOverlay.contains(e.target) && e.target !== formulaBtn) closeFormula();
});

function openFormula() {
  formulaOverlay.hidden = false;
  formulaBtn.setAttribute('aria-expanded', 'true');
  document.getElementById('formula-close').focus();
}
function closeFormula() {
  formulaOverlay.hidden = true;
  formulaBtn.setAttribute('aria-expanded', 'false');
}

submitterSelect.addEventListener('change', () => {
  submitterApply.disabled = !current || Number(submitterSelect.value) === current.submitter_index;
  submitterStatus.textContent = '';
});
submitterApply.addEventListener('click', applySubmitter);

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

function cell(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}

// The whole transcribed table, laid out like the panel it came from: team blocks
// split by a labelled rule, the submitted player's row picked out, and every
// deployed value that feeds enemy_deployed_values marked, so the derivation can be
// checked against the screenshot beside it rather than taken on trust.
function renderStatsTable(stats, submitterIndex) {
  statsTable.innerHTML = '';
  const rows = stats.rows;
  const ownTeam = rows[submitterIndex] ? rows[submitterIndex].team : null;
  const columns = presentColumns(rows);

  const head = document.createElement('thead');
  const headRow = document.createElement('tr');
  headRow.appendChild(cell('th', 'player'));
  columns.forEach(([, label]) => headRow.appendChild(cell('th', label, 'num')));
  head.appendChild(headRow);
  statsTable.appendChild(head);

  const body = document.createElement('tbody');
  rows.forEach((row, i) => {
    if (i > 0 && row.team !== rows[i - 1].team) {
      const rule = document.createElement('tr');
      rule.className = 'team-rule';
      const label = cell('td', `team ${row.team}`);
      label.colSpan = columns.length + 1;
      rule.appendChild(label);
      body.appendChild(rule);
    }
    const tr = document.createElement('tr');
    if (i === submitterIndex) tr.className = 'is-submitter';
    tr.appendChild(cell('td', row.player || '—', 'player'));
    columns.forEach(([field]) => {
      const value = row[field];
      const feeds = field === 'men_deployed' && row.team !== ownTeam && value !== null;
      tr.appendChild(cell('td', cellText(field, value), feeds ? 'num feeds' : 'num'));
    });
    body.appendChild(tr);
  });
  statsTable.appendChild(body);
}

function renderSubmitterSelect(stats, submitterIndex) {
  submitterName.hidden = true;
  submitterSelect.hidden = false;
  submitterSelect.innerHTML = '';
  stats.rows.forEach((row, i) => {
    const option = document.createElement('option');
    option.value = String(i);
    option.textContent = `T${row.team} · ${row.player || '(unnamed)'}`;
    option.selected = i === submitterIndex;
    submitterSelect.appendChild(option);
  });
  submitterSelect.disabled = false;
  submitterApply.disabled = true;
  submitterStatus.textContent = '';
}

function fillModal(envelope) {
  const body = envelope.report;
  const stats = envelope.stats;
  document.getElementById('modal-game').textContent = body.game;

  statsPanel.hidden = !stats;
  document.getElementById('stats-json-block').hidden = !stats;
  // A table needs more of the modal than a couple of chip rows do.
  document.querySelector('.modal-inner').classList.toggle('with-table', Boolean(stats));
  if (stats) {
    document.getElementById('meta-outcome').textContent = stats.outcome || '';
    renderStatsTable(stats, envelope.submitter_index);
    document.getElementById('stats-json').innerHTML = colorizeJson(stats);
  }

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
  document.getElementById('report-json').innerHTML = colorizeJson(body);
}

// Picking a different player re-derives the record from the table already stored
// with it — no second reading of the screenshot.
async function applySubmitter() {
  const index = Number(submitterSelect.value);
  submitterApply.disabled = true;
  submitterStatus.className = 'submitter-status working';
  submitterStatus.textContent = 'Re-reckoning…';
  try {
    const res = await fetch(`/results/${current.report.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ submitter_index: index }),
    });
    const envelope = await res.json();
    if (!res.ok) throw new Error(envelope.detail || res.statusText);
    show(envelope);
    submitterStatus.className = 'submitter-status';
    submitterStatus.textContent = '';
  } catch (err) {
    submitterStatus.className = 'submitter-status error';
    submitterStatus.textContent = err.message;
    submitterApply.disabled = false;
  }
}

// Score = K / E, then normalised for team size as N · K / E, where N counts the
// players on the submitter's own team. N is only knowable from a transcribed table,
// so the normalised score is Medieval 2 only for now.
function teamSize(stats, submitterIndex) {
  const submitter = stats && stats.rows[submitterIndex];
  if (!submitter) return null;
  return stats.rows.filter((row) => row.team === submitter.team).length;
}

function score(killed, deployed) {
  return deployed > 0 ? killed / deployed : null;
}

function scoreText(value) {
  return value === null ? '—' : value.toFixed(2);
}

// One line, one shape, whether the values are numbers or still to come.
function valuesLine({ k, e, ke, n, score }) {
  return `K: ${k} · E: ${e} → K/E: ${ke} · N: ${n} → SCORE: ${score}`;
}

function renderScores(envelope) {
  const { total_killed: killed, total_deployed: deployed } = envelope.report;
  const plain = score(killed, deployed);
  const counted = teamSize(envelope.stats, envelope.submitter_index);
  // With no table to count a team in, take the battle as a duel: N = 1 leaves the
  // score equal to the bare fraction, which is still a score worth reporting.
  const n = counted === null ? 1 : counted;
  const normalized = plain === null ? null : n * plain;

  document.getElementById('stat-score').textContent = scoreText(plain);
  document.getElementById('stat-score-norm').textContent = scoreText(normalized);

  // The same reckoning written out with this battle's own numbers in it. A headcount
  // of nothing leaves the two results dashed rather than dividing by it.
  document.getElementById('formula-values').textContent = valuesLine({
    k: killed.toLocaleString(),
    e: deployed.toLocaleString(),
    ke: plain === null ? '—' : plain.toFixed(2),
    n: counted === null ? `${n} (assumed)` : `${n}`,
    score: normalized === null ? '—' : normalized.toFixed(2),
  });
}

function show(envelope) {
  current = envelope;
  card.classList.remove('empty');
  document.getElementById('inspect').disabled = false;
  document.getElementById('game-badge').textContent = envelope.report.game;
  // Who submitted decides both totals below it, so the choice sits with them on the
  // card rather than behind the inspector.
  if (envelope.stats && envelope.submitter_selectable) {
    renderSubmitterSelect(envelope.stats, envelope.submitter_index);
  } else {
    lockSubmitter(envelope.report.player || '—');
  }
  document.getElementById('stat-killed').textContent =
    envelope.report.total_killed.toLocaleString();
  document.getElementById('stat-deployed').textContent =
    envelope.report.total_deployed.toLocaleString();
  renderScores(envelope);
  fillModal(envelope);
  loadDistribution(envelope);
}


// ── Score distribution ────────────────────────────────────────────────────────
// Every stored battle for the game on the card, binned by score. The score is not
// stored — it is N·K/E, derived per record the same way the card derives its own —
// so the histogram is computed here from the records the API returns.
const distMeta = document.getElementById('dist-meta');
const distChart = document.getElementById('dist-chart');
const distEmpty = document.getElementById('dist-empty');
const distTooltip = document.getElementById('dist-tooltip');
const distZValue = document.getElementById('dist-z-value');
const distZNote = document.getElementById('dist-z-note');
const distBinsInput = document.getElementById('dist-bins');
const distBinsOut = document.getElementById('dist-bins-out');

const SVG_NS = 'http://www.w3.org/2000/svg';
const PLOT = { w: 720, h: 196, top: 34, right: 14, bottom: 40, left: 46 };
// One series, one colour: #a8792b sits inside the dark lightness band with enough
// chroma not to read grey, and clears 3:1 against the block surface. The current
// battle is marked with a rule and a label rather than a second colour, so the
// emphasis survives colour blindness and greyscale printing.
const BAR_FILL = '#a8792b';
const GAP = 2;
const DEFAULT_BINS = 10;
// Axis ticks stay on round numbers even though the bin edges no longer are.
const TICK_STEPS = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10];
const MAX_TICKS = 7;

function svg(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  return el;
}

function recordScore(envelope) {
  const { total_killed: killed, total_deployed: deployed } = envelope.report;
  if (!deployed) return null;
  const counted = teamSize(envelope.stats, envelope.submitter_index);
  return (counted === null ? 1 : counted) * (killed / deployed);
}

function tickStep(domain) {
  return TICK_STEPS.find((step) => domain / step <= MAX_TICKS)
    || TICK_STEPS[TICK_STEPS.length - 1];
}

function tickText(v) {
  return v.toFixed(2).replace(/\.?0+$/, '') || '0';
}

// Ticks on clean numbers only, and never more of them than the axis can hold.
function axisTicks(max, step) {
  const ticks = [];
  for (let v = 0; v <= max + 1e-9; v += step) ticks.push(+v.toFixed(4));
  return ticks;
}

function drawHistogram(scores, current) {
  // Kept in step with PLOT, so the box can grow without the markup drifting.
  distChart.setAttribute('viewBox', `0 0 ${PLOT.w} ${PLOT.h}`);
  distChart.replaceChildren(svg('title', {}));
  distChart.firstChild.textContent =
    `Distribution of ${scores.length} score${scores.length === 1 ? '' : 's'}`;

  // The reader sets the bin count; the bins then divide the observed range evenly.
  const count = distBins;
  const domain = Math.max(...scores, 0.01);
  const width = domain / count;
  const bins = Array.from({ length: count }, (_, i) => ({
    from: i * width, to: (i + 1) * width, n: 0,
  }));
  scores.forEach((s) => {
    const i = Math.min(Math.floor(s / width), count - 1);
    bins[i].n += 1;
  });
  const peak = Math.max(...bins.map((b) => b.n));

  const x = (v) => PLOT.left + (v / domain) * (PLOT.w - PLOT.left - PLOT.right);
  const floorY = PLOT.h - PLOT.bottom;
  const y = (n) => floorY - (n / peak) * (floorY - PLOT.top);

  // Gridlines and ticks first, so the data sits on top of the chrome.
  const yStep = Math.max(1, Math.ceil(peak / 3));
  axisTicks(peak, yStep).forEach((n) => {
    distChart.appendChild(svg('line', {
      x1: PLOT.left, x2: PLOT.w - PLOT.right, y1: y(n), y2: y(n), class: 'grid',
    }));
    const label = svg('text', { x: PLOT.left - 6, y: y(n) + 3.5, class: 'tick tick-y' });
    label.textContent = n;
    distChart.appendChild(label);
  });

  axisTicks(domain, tickStep(domain)).forEach((v) => {
    const label = svg('text', { x: x(v), y: floorY + 15, class: 'tick tick-x' });
    label.textContent = tickText(v);
    distChart.appendChild(label);
  });

  // A bar spans its own bin, less the 2px surface gap that separates neighbours:
  // on a continuous axis the bin's width is data, so capping the bar at a fixed
  // thickness would read as unrelated categories instead of a distribution.
  const slot = x(width) - x(0);
  const barW = Math.max(3, slot - GAP);
  bins.forEach((bin) => {
    const cx = x((bin.from + bin.to) / 2);
    const left = cx - barW / 2;
    if (bin.n > 0) {
      const top = y(bin.n);
      const r = Math.min(4, barW / 2, floorY - top);
      distChart.appendChild(svg('path', {
        d: `M${left},${floorY} L${left},${top + r} Q${left},${top} ${left + r},${top}`
          + ` L${left + barW - r},${top} Q${left + barW},${top} ${left + barW},${top + r}`
          + ` L${left + barW},${floorY} Z`,
        fill: BAR_FILL,
      }));
    }
    // A hit area the full height of the plot, so a one-battle bar is as easy to
    // hover as a tall one.
    const hit = svg('rect', {
      x: cx - Math.max(slot, 24) / 2, y: PLOT.top,
      width: Math.max(slot, 24), height: floorY - PLOT.top,
      fill: 'transparent', tabindex: 0, class: 'hit',
    });
    const text = `${bin.from.toFixed(2)}–${bin.to.toFixed(2)} · `
      + `${bin.n} battle${bin.n === 1 ? '' : 's'}`;
    const label = svg('title', {});
    label.textContent = text;
    hit.appendChild(label);
    const show = () => {
      distTooltip.textContent = text;
      distTooltip.hidden = false;
      distTooltip.style.left = `${(cx / PLOT.w) * 100}%`;
    };
    const hide = () => { distTooltip.hidden = true; };
    hit.addEventListener('mouseenter', show);
    hit.addEventListener('focus', show);
    hit.addEventListener('mouseleave', hide);
    hit.addEventListener('blur', hide);
    distChart.appendChild(hit);
  });

  // This battle, marked where it actually falls rather than by tinting its bin.
  if (current !== null) {
    const cx = Math.min(Math.max(x(current), PLOT.left), PLOT.w - PLOT.right);
    distChart.appendChild(svg('line', {
      x1: cx, x2: cx, y1: PLOT.top - 8, y2: floorY, class: 'marker',
    }));
    const flag = svg('text', {
      x: Math.min(cx + 5, PLOT.w - PLOT.right - 4), y: PLOT.top - 12, class: 'marker-label',
    });
    flag.textContent = `this battle ${current.toFixed(2)}`;
    if (cx > PLOT.w * 0.7) flag.setAttribute('text-anchor', 'end');
    if (cx > PLOT.w * 0.7) flag.setAttribute('x', cx - 5);
    distChart.appendChild(flag);
  }

}

let distBins = DEFAULT_BINS;
let distDrawn = null;

distBinsInput.addEventListener('input', () => {
  distBins = Number(distBinsInput.value);
  distBinsOut.textContent = distBins;
  if (distDrawn) drawHistogram(distDrawn.scores, distDrawn.current);
});

// Sample mean and standard deviation, dividing by n-1: these describe the battles
// already recorded, and the current one is measured against them, so it is not one
// of them.
function sampleStats(values) {
  const n = values.length;
  if (n < 2) return null;
  const mean = values.reduce((total, v) => total + v, 0) / n;
  const variance = values.reduce((total, v) => total + (v - mean) ** 2, 0) / (n - 1);
  return { n, mean, sd: Math.sqrt(variance) };
}

function renderZScore(current, stats) {
  if (current === null || stats === null) {
    distZValue.textContent = '—';
    distZNote.textContent = current === null
      ? 'no score for this battle'
      : 'needs at least two other battles for this game';
    return;
  }
  if (stats.sd === 0) {
    distZValue.textContent = '—';
    distZNote.textContent =
      `every other battle scored ${stats.mean.toFixed(2)}, so there is no spread to measure against`;
    return;
  }
  const z = (current - stats.mean) / stats.sd;
  distZValue.textContent = `${z >= 0 ? '+' : '−'}${Math.abs(z).toFixed(2)}`;
  distZNote.textContent =
    `mean ${stats.mean.toFixed(2)} · sd ${stats.sd.toFixed(2)} · n ${stats.n}`;
}

function renderDistribution(records, envelope) {
  const game = envelope && envelope.report.game;
  const current = envelope ? recordScore(envelope) : null;
  // The battle on the card is what the distribution is being compared with, so it is
  // kept out of the bins and out of the mean and sd it is measured against.
  const scores = (records || [])
    .filter((r) => game && r.report.game === game && r.report.id !== envelope.report.id)
    .map(recordScore)
    .filter((s) => s !== null);

  const has = scores.length > 0;
  distChart.parentElement.hidden = !has;
  distEmpty.hidden = has;
  distMeta.textContent = game
    ? `${game} · ${scores.length} other battle${scores.length === 1 ? '' : 's'}`
    : '—';
  distEmpty.textContent = game
    ? 'No other battles recorded for this game yet.'
    : 'Submit a battle to see how it compares with the ones already recorded.';
  renderZScore(current, sampleStats(scores));
  distDrawn = has ? { scores, current } : null;
  if (has) drawHistogram(distDrawn.scores, distDrawn.current);
}

async function loadDistribution(envelope) {
  try {
    const res = await fetch('/results');
    renderDistribution(res.ok ? await res.json() : [], envelope);
  } catch {
    renderDistribution([], envelope);
  }
}

let current = null;
let currentObjectUrl = null;

// The card is on the page from the start, so its shape is visible before anything is
// read: an em dash in every slot, nothing clickable, no numbers to mistake for a result.
function resetCard() {
  current = null;
  card.classList.add('empty');
  document.getElementById('game-badge').textContent = 'Awaiting a battle';
  ['stat-killed', 'stat-deployed', 'stat-score', 'stat-score-norm'].forEach((id) => {
    document.getElementById(id).textContent = '—';
  });
  lockSubmitter('—');
  document.getElementById('inspect').disabled = true;
  // The definition is the rule, not a result: it reads the same before any battle has
  // been submitted, so the button stays live and the worked example waits as a row of
  // dashes in the shape it will take.
  document.getElementById('formula-values').textContent =
    valuesLine({ k: '—', e: '—', ke: '—', n: '—', score: '—' });
  // No game on the card means no distribution to plot for it.
  renderDistribution([], null);
}

// Where there is nothing to choose — an empty card, or Warhammer, whose panel always
// puts the submitting player on the same side — the row shows the name as plain text
// rather than a dropdown that cannot drop. The row keeps its place either way.
function lockSubmitter(text) {
  submitterSelect.hidden = true;
  submitterSelect.innerHTML = '';
  submitterName.hidden = false;
  submitterName.textContent = text;
  submitterApply.disabled = true;
  submitterStatus.textContent = '';
}

resetCard();

async function upload(file) {
  status.className = 'working';
  status.textContent = 'The scribes are counting the fallen… (this takes up to half a minute)';
  resetCard();
  drop.classList.add('busy');
  fencing.hidden = false;

  if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);
  currentObjectUrl = URL.createObjectURL(file);
  thumbImg.src = currentObjectUrl;
  modalImg.src = currentObjectUrl;

  const form = new FormData();
  form.append('file', file);
  try {
    const res = await fetch('/analyze', { method: 'POST', body: form });
    const envelope = await res.json();
    if (!res.ok) throw new Error(envelope.detail || res.statusText);

    status.className = '';
    status.textContent = '';
    show(envelope);
  } catch (err) {
    status.className = 'error';
    status.textContent = 'The scribes could not read this battle: ' + err.message;
  } finally {
    drop.classList.remove('busy');
    fencing.hidden = true;
  }
}
