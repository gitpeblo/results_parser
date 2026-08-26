// One captain's page. Which captain comes from ?player=, and defaults to whoever
// filed the newest battle. Every figure is reckoned from GET /results here, the same
// way the ledger reckons its own.

const pick = document.getElementById('player-pick');
const recentRows = document.getElementById('recent-rows');
const recentMeta = document.getElementById('recent-meta');
const monthsChart = document.getElementById('months-chart');
const monthsEmpty = document.getElementById('months-empty');
const byGameBox = document.getElementById('by-game');

const RECENT_SHOWN = 8;
const MONTH_PLOT = { w: 300, h: 104, top: 12, right: 6, bottom: 12, left: 6 };
const GAME_FILLS = ['#e07a34', '#8a4a1c', '#8a4a1c', '#6b4522', '#6b4522', '#6b4522'];

let all = [];

function renderPicker(players, chosen) {
  pick.innerHTML = '';
  players.forEach((player) => {
    const option = document.createElement('option');
    option.value = player;
    option.textContent = player;
    option.selected = player === chosen;
    pick.appendChild(option);
  });
}

pick.addEventListener('change', () => {
  const url = new URL(window.location.href);
  url.searchParams.set('player', pick.value);
  window.history.replaceState({}, '', url);
  render(pick.value);
});

function renderHead(player, mine, standingRank, captainCount) {
  document.getElementById('who').textContent = player.toUpperCase();
  const first = mine[mine.length - 1];
  document.getElementById('who-meta').textContent = [
    standingRank === null ? null : `rank ${standingRank} of ${captainCount}`,
    `${mine.length} battle${mine.length === 1 ? '' : 's'}`,
    first ? `first seen ${monthYear(first.created_at)}` : null,
  ].filter(Boolean).join(' · ');
}

function renderTiles(mine, everyoneScores) {
  const scores = mine.map((row) => row.score);
  const mean = scores.reduce((t, v) => t + v, 0) / scores.length;
  const slain = mine.reduce((total, row) => total + row.killed, 0);
  const spread = sampleStats(everyoneScores);

  document.getElementById('k-battles').textContent = fmtInt(mine.length);
  document.getElementById('k-mean').textContent = fmtScore(mean);
  document.getElementById('k-slain').textContent = fmtCompact(slain);
  // Standing: this captain's mean against the spread of every recorded battle.
  document.getElementById('k-standing').textContent =
    spread && spread.sd > 0 ? `${fmtSigned((mean - spread.mean) / spread.sd)}σ` : '—';
  document.getElementById('k-best').textContent = fmtScore(Math.max(...scores));
}

// Each battle against its own game's distribution: a Warhammer score means nothing
// measured against the Attila ones.
function zAgainstGame(row) {
  const others = all
    .filter((other) => other.game === row.game && other.id !== row.id)
    .map((other) => other.score);
  const spread = sampleStats(others);
  if (!spread || spread.sd === 0) return null;
  return (row.score - spread.mean) / spread.sd;
}

function renderRecent(mine) {
  recentRows.innerHTML = '';
  const shown = mine.slice(0, RECENT_SHOWN);
  recentMeta.textContent = `last ${shown.length} of ${mine.length}`;
  shown.forEach((row) => {
    const z = zAgainstGame(row);
    const line = el('div', 'row r-recent');
    line.append(
      el('span', 'dim', shortDate(row.created_at)),
      el('span', null, [shortGame(row.game), row.outcome].filter(Boolean).join(' · ')),
      el('span', null, `${fmtInt(row.killed)}/${fmtInt(row.deployed)}`),
      el('span', 'lead', fmtScore(row.score)),
      el('span', 'dim', z === null ? '—' : fmtSigned(z)),
    );
    recentRows.appendChild(line);
  });
}

// Monthly means, in calendar order, with a gap left where a month has no battle.
function monthlyMeans(mine) {
  const buckets = new Map();
  mine.forEach((row) => {
    const key = monthKey(row.created_at);
    if (!buckets.has(key)) buckets.set(key, { key, iso: row.created_at, scores: [] });
    buckets.get(key).scores.push(row.score);
  });
  return [...buckets.values()]
    .sort((a, b) => a.key.localeCompare(b.key))
    .map((bucket) => ({
      key: bucket.key,
      iso: bucket.iso,
      mean: bucket.scores.reduce((t, v) => t + v, 0) / bucket.scores.length,
    }));
}

function renderMonths(mine) {
  monthsChart.replaceChildren();
  const points = monthlyMeans(mine);
  const enough = points.length >= 2;
  monthsEmpty.hidden = enough;
  monthsChart.parentElement.hidden = !enough;
  document.getElementById('months-meta').textContent = enough
    ? `mean per month · ${monthLabel(points[0].iso)}–${monthLabel(points[points.length - 1].iso)}`
    : 'mean per month';
  if (!enough) return;

  const top = Math.max(...points.map((p) => p.mean));
  const floorY = MONTH_PLOT.h - MONTH_PLOT.bottom;
  const x = (i) => MONTH_PLOT.left
    + (i / (points.length - 1)) * (MONTH_PLOT.w - MONTH_PLOT.left - MONTH_PLOT.right);
  const y = (v) => floorY - (v / (top || 1)) * (floorY - MONTH_PLOT.top);

  monthsChart.appendChild(svgEl('line', {
    x1: 0, y1: floorY, x2: MONTH_PLOT.w, y2: floorY, class: 'axis',
  }));
  // Half the range, dashed: something for the line to be above or below.
  monthsChart.appendChild(svgEl('line', {
    x1: 0, y1: y(top / 2), x2: MONTH_PLOT.w, y2: y(top / 2),
    class: 'grid', 'stroke-dasharray': '3 4',
  }));
  monthsChart.appendChild(svgEl('polyline', {
    points: points.map((p, i) => `${x(i).toFixed(1)},${y(p.mean).toFixed(1)}`).join(' '),
    class: 'line',
  }));
  points.forEach((p, i) => {
    const dot = svgEl('circle', { cx: x(i), cy: y(p.mean), r: 2, class: 'dot' });
    const label = svgEl('title');
    label.textContent = `${monthLabel(p.iso)} · mean ${p.mean.toFixed(2)}`;
    dot.appendChild(label);
    monthsChart.appendChild(dot);
  });
  [[points[0], 'start'], [points[points.length - 1], 'end']].forEach(([p, anchor], i) => {
    const tick = svgEl('text', {
      x: i === 0 ? MONTH_PLOT.left : MONTH_PLOT.w - MONTH_PLOT.right,
      y: MONTH_PLOT.h - 2, class: 'tick', 'text-anchor': anchor,
    });
    tick.textContent = monthLabel(p.iso);
    monthsChart.appendChild(tick);
  });
}

function renderByGame(mine) {
  byGameBox.innerHTML = '';
  const counts = new Map();
  mine.forEach((row) => counts.set(row.game, (counts.get(row.game) || 0) + 1));
  const ordered = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  const top = ordered.length ? ordered[0][1] : 1;
  ordered.forEach(([game, count], i) => {
    const line = el('div', 'barline m');
    const track = el('span', 'bar');
    const fill = el('span');
    fill.style.width = `${Math.max(4, (count / top) * 100)}%`;
    fill.style.background = GAME_FILLS[Math.min(i, GAME_FILLS.length - 1)];
    track.appendChild(fill);
    line.append(el('span', null, shortGame(game)), track, el('span', 'n', String(count)));
    byGameBox.appendChild(line);
  });
}

function render(player) {
  const mine = all.filter((row) => row.player === player);
  if (!mine.length) return;

  // Rank among captains by mean score, so the header can say where this one stands.
  const means = new Map();
  all.forEach((row) => {
    if (!means.has(row.player)) means.set(row.player, []);
    means.get(row.player).push(row.score);
  });
  const table = [...means.entries()]
    .map(([name, scores]) => ({ name, mean: scores.reduce((t, v) => t + v, 0) / scores.length }))
    .sort((a, b) => b.mean - a.mean);
  const rank = table.findIndex((entry) => entry.name === player) + 1;

  renderHead(player, mine, rank || null, table.length);
  renderTiles(mine, all.map((row) => row.score));
  renderRecent(mine);
  renderMonths(mine);
  renderByGame(mine);
}

(async function start() {
  all = scoredRecords(await loadResults());
  // Newest first, so "recent battles" and "first seen" both read off one order.
  all.sort((a, b) => b.created_at.localeCompare(a.created_at));

  const players = [...new Set(all.map((row) => row.player))];
  if (!players.length) {
    document.getElementById('who').textContent = 'NO CAPTAINS YET';
    document.getElementById('who-meta').textContent = 'submit a battle and this page fills itself';
    recentRows.appendChild(el('div', 'empty-note', 'No battles recorded yet.'));
    monthsChart.parentElement.hidden = true;
    monthsEmpty.hidden = false;
    return;
  }
  const asked = new URL(window.location.href).searchParams.get('player');
  const chosen = players.includes(asked) ? asked : players[0];
  renderPicker(players, chosen);
  render(chosen);
}());
