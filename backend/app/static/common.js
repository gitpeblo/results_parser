// Shared reckoning for the three pages.
//
// The score is not a stored column — it is N·K/E, derived per record the same way
// the upload card derives its own — so every page that ranks, bins or plots battles
// derives it here rather than each having its own idea of what a score is.

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  return node;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// N: the players on the submitter's own team. Only a transcribed table can count
// them, so a record stored without one is taken as a duel, N = 1.
function teamSize(stats, submitterIndex) {
  const submitter = stats && stats.rows && stats.rows[submitterIndex];
  if (!submitter) return null;
  return stats.rows.filter((row) => row.team === submitter.team).length;
}

function recordScore(envelope) {
  const { total_killed: killed, total_deployed: deployed } = envelope.report;
  if (!deployed) return null;
  const counted = teamSize(envelope.stats, envelope.submitter_index);
  return (counted === null ? 1 : counted) * (killed / deployed);
}

// ── Every player's score, not just the submitter's ───────────────────────────

// The panel's rows flattened in the order stats.rows uses, so the two line up by
// index. Every adapter in derive.py walks its groups top to bottom, which is what
// makes that true.
function panelRows(panel) {
  if (!panel) return [];
  const groups = panel.blocks || panel.groups || panel.teams;
  if (Array.isArray(groups)) return groups.reduce((all, g) => all.concat(g.rows || []), []);
  return Array.isArray(panel.rows) ? panel.rows : [];
}

// The kills credited to one player: the kills column where the panel has one, or the
// card grid that row owns where the kills are on cards instead.
//
// A card panel shows one army's cards per side, so only the two rows the panel marks
// have kills at all — the others are not unscored by mistake, they are unscoreable
// from this screenshot, and the scoreboard says so rather than showing a bare dash.
function rowKills(panel, statsRow, panelRow) {
  const own = statsRow.enemies_killed;
  if (own !== null && own !== undefined) return { kills: own, from: 'column' };
  const side = panelRow && panelRow.cards;
  const grid = side && panel && panel[side] && panel[side].grid;
  if (!Array.isArray(grid)) return { kills: null, from: null };
  const total = grid.reduce((sum, row) => row.reduce(
    (s, v) => (v === null || v === undefined ? s : s + v), sum), 0);
  return { kills: total, from: 'cards' };
}

// One row per player, each with the terms its score is reckoned from. Sorted best
// first, with the unscoreable last in the panel's own order.
//
// This is the same N·K/E recordScore applies to the stored report, so the submitter's
// entry here and the record's score are the same number by construction.
function playerScores(envelope) {
  const rows = envelope.stats && envelope.stats.rows;
  if (!Array.isArray(rows) || !rows.length) return [];
  const panel = envelope.panel;
  const shapes = panelRows(panel);

  const scored = rows.map((row, index) => {
    const { kills, from } = rowKills(panel, row, shapes[index]);
    const enemyDeployed = rows.reduce((sum, other) => (
      other.team !== row.team && other.men_deployed !== null
        && other.men_deployed !== undefined ? sum + other.men_deployed : sum), 0);
    const teamSize = rows.filter((other) => other.team === row.team).length;
    return {
      index,
      player: row.player || '(unnamed)',
      team: row.team,
      kills,
      from,
      enemyDeployed,
      teamSize,
      score: kills === null || !enemyDeployed ? null : teamSize * (kills / enemyDeployed),
      isSubmitter: index === envelope.submitter_index,
    };
  });

  return scored.sort((a, b) => {
    if (a.score === null && b.score === null) return a.index - b.index;
    if (a.score === null) return 1;
    if (b.score === null) return -1;
    return b.score - a.score;
  });
}

// Sample mean and standard deviation, dividing by n-1: these describe the battles
// recorded, and a battle measured against them is not one of them.
function sampleStats(values) {
  const n = values.length;
  if (n < 2) return null;
  const mean = values.reduce((total, v) => total + v, 0) / n;
  const variance = values.reduce((total, v) => total + (v - mean) ** 2, 0) / (n - 1);
  return { n, mean, sd: Math.sqrt(variance) };
}

function fmtScore(value) {
  return value === null || value === undefined || Number.isNaN(value) ? '—' : value.toFixed(2);
}

function fmtInt(value) {
  return value === null || value === undefined ? '—' : value.toLocaleString();
}

// Big body counts read better shortened; small ones stay exact.
function fmtCompact(value) {
  if (value === null || value === undefined) return '—';
  if (value < 10000) return value.toLocaleString();
  return `${(value / 1000).toFixed(1)}k`;
}

function fmtSigned(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  const shown = Math.abs(value).toFixed(digits);
  // A sign on a rounded zero claims a direction the number does not have.
  return Number(shown) === 0 ? shown : `${value >= 0 ? '+' : '−'}${shown}`;
}

function ordinal(n) {
  const rest = n % 100;
  if (rest >= 11 && rest <= 13) return `${n}th`;
  return `${n}${['th', 'st', 'nd', 'rd'][n % 10] || 'th'}`;
}

// The share of other battles this score beats, as a percentile.
function percentile(score, others) {
  if (score === null || !others.length) return null;
  const below = others.filter((other) => other < score).length;
  return Math.round((below / others.length) * 100);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function shortDate(iso) {
  const d = new Date(iso);
  return `${String(d.getDate()).padStart(2, '0')} ${MONTHS[d.getMonth()]}`;
}

// Two lengths: the axis has room for two digits of year, a sentence wants four.
function monthLabel(iso) {
  const d = new Date(iso);
  return `${MONTHS[d.getMonth()]} ${String(d.getFullYear()).slice(2)}`;
}

function monthYear(iso) {
  const d = new Date(iso);
  return `${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

function monthKey(iso) {
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

// The short game name, as the chips and rows show it: the titles all end in the
// same two words, which say nothing once you are inside the parser.
function shortGame(game) {
  return (game || '').replace(/\s*Total War$/, '');
}

// A response that should be JSON but might not be. An unhandled error upstream comes
// back as a plain-text 500, and a proxy in front of the app answers with HTML — either
// way, JSON.parse fails with a message about an unexpected token, which tells the
// reader nothing about what went wrong. Read the body once, then decide.
async function readBody(res) {
  const text = await res.text();
  try {
    return { data: JSON.parse(text), text };
  } catch {
    return { data: null, text };
  }
}

// What to put in front of the reader when a call fails: the API's own detail when it
// sent one, otherwise the status with a glimpse of whatever did come back.
function failureMessage(res, data, text) {
  if (data && data.detail) return data.detail;
  const status = `${res.status} ${res.statusText || 'error'}`.trim();
  const body = (text || '').trim();
  if (!body) return status;
  // An HTML error page from something standing in front of the app: its title is the
  // only line in it worth repeating, and the markup is worth none.
  if (body.startsWith('<')) {
    const title = body.match(/<title[^>]*>([^<]*)<\/title>/i);
    return title ? `${status} — ${title[1].trim()}` : status;
  }
  return `${status} — ${body.replace(/\s+/g, ' ').slice(0, 120)}`;
}

async function loadResults() {
  try {
    const res = await fetch('/results');
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

// Every record scored, newest first, with the fields the pages sort and group by
// hoisted out of the envelope.
function scoredRecords(records) {
  return records
    .map((envelope) => ({
      envelope,
      id: envelope.report.id,
      player: envelope.report.player || '(unnamed)',
      game: envelope.report.game,
      created_at: envelope.report.created_at,
      killed: envelope.report.total_killed,
      deployed: envelope.report.total_deployed,
      outcome: (envelope.stats && envelope.stats.outcome) || null,
      score: recordScore(envelope),
    }))
    .filter((row) => row.score !== null);
}

// One polyline in an 84×18 box, flat when every value is the same. Non-highlighted
// lines are drawn in #8d7a63 or lighter, which is the contrast floor for these.
function sparkline(values, lead) {
  const box = svgEl('svg', { viewBox: '0 0 84 18', class: `sparkline${lead ? ' lead' : ''}` });
  if (!values.length) return box;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const flat = max === min;
  const span = flat ? 1 : max - min;
  const step = values.length > 1 ? 84 / (values.length - 1) : 84;
  const points = values
    .map((v, i) => `${(i * step).toFixed(1)},`
      + `${flat ? 9 : (16 - ((v - min) / span) * 14).toFixed(1)}`)
    .join(' ');
  box.appendChild(svgEl('polyline', { points }));
  return box;
}
