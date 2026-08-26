// The ledger: every stored battle, aggregated. Nothing here is a stored aggregate —
// GET /results returns the records and the page reckons the totals, so the numbers
// cannot drift from the score definition on the upload page.

const gameChipBox = document.getElementById('game-chips');
const boardRows = document.getElementById('board-rows');
const boardMeta = document.getElementById('board-meta');
const distChart = document.getElementById('dist-chart');
const distMeta = document.getElementById('dist-meta');
const distEmpty = document.getElementById('dist-empty');
const distTooltip = document.getElementById('dist-tooltip');
const distBinsInput = document.getElementById('dist-bins');
const distBinsOut = document.getElementById('dist-bins-out');

// The leaderboard's floor, as the mockup sets it. With a young ledger nobody clears
// it, so the board drops the floor rather than showing nothing — and says which
// floor it is standing on.
const BATTLE_FLOOR = 10;
const MIN_RANKED = 3;

const PLOT = { w: 300, h: 112, top: 4, right: 19, bottom: 18, left: 4 };
const BIN_FILLS = ['#3a2a1c', '#4d3520', '#6b4522'];
const MODAL_FILL = '#e07a34';

let all = [];
let scoped = [];
let selectedGame = null;
let bins = Number(distBinsInput.value);

distBinsInput.addEventListener('input', () => {
  bins = Number(distBinsInput.value);
  distBinsOut.textContent = bins;
  drawDistribution();
});

function gameCounts(rows) {
  const counts = new Map();
  rows.forEach((row) => counts.set(row.game, (counts.get(row.game) || 0) + 1));
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

function renderGameChips() {
  gameChipBox.innerHTML = '';
  const allChip = el('span', selectedGame === null ? 'gtab-all' : 'gtab', 'All games');
  allChip.addEventListener('click', () => select(null));
  gameChipBox.appendChild(allChip);
  gameCounts(all).forEach(([game, count]) => {
    const chip = el('span', game === selectedGame ? 'gtab-on' : 'gtab',
      `${shortGame(game)} ${count}`);
    chip.addEventListener('click', () => select(game));
    gameChipBox.appendChild(chip);
  });
}

function select(game) {
  selectedGame = game;
  scoped = game === null ? all : all.filter((row) => row.game === game);
  renderGameChips();
  renderTiles();
  renderBoard();
  drawDistribution();
}

function renderTiles() {
  const scores = scoped.map((row) => row.score);
  const spread = sampleStats(scores);
  const captains = new Set(scoped.map((row) => row.player)).size;
  document.getElementById('k-battles').textContent = fmtInt(scoped.length);
  document.getElementById('k-captains').textContent = fmtInt(captains);
  document.getElementById('k-mean').textContent =
    scores.length ? fmtScore(scores.reduce((t, v) => t + v, 0) / scores.length) : '—';
  document.getElementById('k-sd').textContent = spread ? fmtScore(spread.sd) : '—';
  document.getElementById('k-max').textContent =
    scores.length ? fmtScore(Math.max(...scores)) : '—';

  const newest = scoped.reduce(
    (latest, row) => (!latest || row.created_at > latest ? row.created_at : latest), null);
  document.getElementById('ledger-meta').textContent = scoped.length
    ? `${scoped.length} battle${scoped.length === 1 ? '' : 's'} sealed · ${captains} captain`
      + `${captains === 1 ? '' : 's'} · reckoned ${shortDate(newest)}`
    : 'nothing sealed yet · submit a battle to open the ledger';
}

// One entry per captain: how many battles, their mean and best, and their last seven
// scores as a sparkline.
function captains(rows) {
  const byPlayer = new Map();
  rows.forEach((row) => {
    if (!byPlayer.has(row.player)) byPlayer.set(row.player, []);
    byPlayer.get(row.player).push(row);
  });
  return [...byPlayer.entries()]
    .map(([player, battles]) => {
      const ordered = [...battles].sort((a, b) => a.created_at.localeCompare(b.created_at));
      const scores = ordered.map((row) => row.score);
      return {
        player,
        battles: scores.length,
        mean: scores.reduce((t, v) => t + v, 0) / scores.length,
        best: Math.max(...scores),
        last7: scores.slice(-7),
      };
    })
    .sort((a, b) => b.mean - a.mean);
}

function renderBoard() {
  boardRows.innerHTML = '';
  const everyone = captains(scoped);
  const ranked = everyone.filter((row) => row.battles >= BATTLE_FLOOR);
  const board = ranked.length >= MIN_RANKED ? ranked : everyone;
  const floor = ranked.length >= MIN_RANKED ? BATTLE_FLOOR : 1;
  boardMeta.textContent = board.length
    ? `min ${floor} battle${floor === 1 ? '' : 's'} · by mean`
    : 'no captains yet';

  if (!board.length) {
    boardRows.appendChild(el('div', 'empty-note',
      'No battles recorded for this game yet.'));
    return;
  }

  board.forEach((entry, i) => {
    const row = el('div', `row r-board${i === 0 ? ' is-submitter' : ''}`);
    const link = el('a', null, entry.player);
    link.href = `/players?player=${encodeURIComponent(entry.player)}`;
    row.append(
      el('span', i === 0 ? 'mark' : 'dim', String(i + 1)),
      link,
      el('span', 'dim', String(entry.battles)),
      el('span', i === 0 ? 'lead' : null, fmtScore(entry.mean)),
      el('span', 'dim', fmtScore(entry.best)),
      sparkline(entry.last7, i === 0),
    );
    boardRows.appendChild(row);
  });
}

// The distribution, binned over the observed range. The tallest bin is the accent
// colour; the rest darken towards the plate, so the mode reads at a glance.
function drawDistribution() {
  const scores = scoped.map((row) => row.score);
  distMeta.textContent = scores.length
    ? `n=${scores.length} · ${bins} bins` : 'nothing to bin';
  distEmpty.hidden = scores.length > 0;
  document.getElementById('dist-plot').hidden = scores.length === 0;
  distChart.replaceChildren();
  if (!scores.length) return;

  const domain = Math.max(...scores, 0.01);
  const width = domain / bins;
  const counted = Array.from({ length: bins }, (_, i) => ({
    from: i * width, to: (i + 1) * width, n: 0,
  }));
  scores.forEach((score) => {
    counted[Math.min(Math.floor(score / width), bins - 1)].n += 1;
  });
  const peak = Math.max(...counted.map((bin) => bin.n));
  const floorY = PLOT.h - PLOT.bottom;
  const x = (v) => PLOT.left + (v / domain) * (PLOT.w - PLOT.left - PLOT.right);
  const y = (n) => floorY - (n / peak) * (floorY - PLOT.top);
  const slot = x(width) - x(0);
  const barW = Math.max(2, slot - 3);

  counted.forEach((bin) => {
    const left = x(bin.from);
    if (bin.n > 0) {
      const fill = bin.n === peak
        ? MODAL_FILL
        : BIN_FILLS[Math.min(BIN_FILLS.length - 1, Math.floor((bin.n / peak) * BIN_FILLS.length))];
      distChart.appendChild(svgEl('rect', {
        x: left, y: y(bin.n), width: barW, height: floorY - y(bin.n), fill,
      }));
    }
    // A hit area the full height of the plot, so a one-battle bar is as easy to hover
    // as a tall one.
    const hit = svgEl('rect', {
      x: left, y: PLOT.top, width: barW, height: floorY - PLOT.top,
      fill: 'transparent', tabindex: 0, class: 'hit',
    });
    const text = `${bin.from.toFixed(2)}–${bin.to.toFixed(2)} · ${bin.n} battle`
      + `${bin.n === 1 ? '' : 's'}`;
    const label = svgEl('title');
    label.textContent = text;
    hit.appendChild(label);
    const reveal = () => {
      distTooltip.textContent = text;
      distTooltip.hidden = false;
      distTooltip.style.left = `${((left + barW / 2) / PLOT.w) * 100}%`;
    };
    const conceal = () => { distTooltip.hidden = true; };
    hit.addEventListener('mouseenter', reveal);
    hit.addEventListener('focus', reveal);
    hit.addEventListener('mouseleave', conceal);
    hit.addEventListener('blur', conceal);
    distChart.appendChild(hit);
  });

  distChart.appendChild(svgEl('line', {
    x1: 0, y1: floorY, x2: PLOT.w, y2: floorY, class: 'axis',
  }));
  // First and last labels are anchored inwards: centred on the axis ends they would
  // hang half outside the box and be clipped.
  [[0, 'start'], [domain / 2, 'middle'], [domain, 'end']].forEach(([v, anchor]) => {
    const tick = svgEl('text', {
      x: x(v), y: floorY + 12, class: 'tick', 'text-anchor': anchor,
    });
    tick.textContent = v.toFixed(1);
    distChart.appendChild(tick);
  });

  // The newest battle in scope, marked where it falls among the rest.
  const newest = scoped.reduce(
    (latest, row) => (!latest || row.created_at > latest.created_at ? row : latest), null);
  if (newest) {
    const cx = Math.min(Math.max(x(newest.score), PLOT.left), PLOT.w - PLOT.right);
    distChart.appendChild(svgEl('line', {
      x1: cx, y1: PLOT.top, x2: cx, y2: floorY, class: 'marker',
    }));
    const flag = svgEl('text', {
      x: cx > PLOT.w * 0.62 ? cx - 4 : cx + 4, y: PLOT.top + 8, class: 'marker-label',
    });
    if (cx > PLOT.w * 0.62) flag.setAttribute('text-anchor', 'end');
    flag.textContent = `latest ${newest.score.toFixed(2)}`;
    distChart.appendChild(flag);
  }
}

(async function start() {
  all = scoredRecords(await loadResults());
  select(null);
}());
