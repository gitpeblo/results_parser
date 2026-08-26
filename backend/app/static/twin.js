// A twin of the panel the screenshot came from.
//
// Nothing here derives anything. It draws the numbers the reader transcribed in the
// arrangement the game drew them in — same regions, same grouping, same column order,
// same cell composition — so a number can be checked against the screenshot by its
// position rather than by counting columns in your head.
//
// Geometry, not skin: the panel's arrangement in Armata's own type and colour.

// One descriptor per game read as a panel. A three-region panel puts a card grid
// either side of its blocks; a single-frame panel is one table whose blocks are
// divided in place.
const TWIN_LAYOUTS = {
  'Warhammer 3 Total War': { regions: 'three', lord: true, verdict: false,
    framedBlocks: true, className: 'twin-warhammer' },
  'Attila Total War': { regions: 'three', lord: false, verdict: true,
    className: 'twin-attila' },
  // Medieval 2 heads the panel with its verdict and captions the table beneath it,
  // then divides the blocks with a bare rule — no heading, no emblem, no mark.
  'Medieval 2 Total War': { regions: 'single', verdict: true, title: true,
    blankNameHeader: true, className: 'twin-medieval' },
  // Rome names its groups instead of dividing them: each sits under a heading saying
  // whose army it is, so it needs no rule between them.
  'Rome Total War': { regions: 'single', verdict: true, title: true, titleFirst: true,
    groups: true, blankNameHeader: true, className: 'twin-rome' },
  // Rome II repeats the shared table header for each of its two central team blocks;
  // its card grids are visual evidence, while scoring uses the centre kills column.
  'Rome 2 Total War': { regions: 'three', lord: false, verdict: true,
    className: 'twin-rome2' },
  // Shogun 2 puts its verdict and clock in one strip along the top, then frames each
  // block separately and names it in its own margin.
  'Shogun 2 Total War': { regions: 'single', strip: true, framed: true,
    className: 'twin-shogun' },
  // Napoleon draws neither rule nor heading between its teams: a marker in the
  // far-left gutter spans each team's rows, under two selectable tabs.
  'Napoleon Total War': { regions: 'single', verdict: true, tabs: true,
    verdictFirst: true, flat: true, gutter: true, className: 'twin-napoleon' },
};

function twinSupports(game) {
  return Object.prototype.hasOwnProperty.call(TWIN_LAYOUTS, game);
}

// Digits exactly as the panel prints them. fmtInt would group the thousands, and the
// game does not: a twin showing 1,004 against a screenshot showing 1004 is a
// difference the eye has to explain away, which is the opposite of the point.
function twinNumber(value) {
  return value === null || value === undefined ? '\u2014' : String(value);
}

// A cell as the panel composes it: one value, or two with the second in brackets —
// Medieval 2's prisoners inside its kills, Napoleon's change inside its rating.
function twinCell(row, column) {
  const value = twinNumber(row[column.field]);
  if (!column.bracketed) return value;
  const second = row[column.bracketed];
  if (second === null || second === undefined) return value;
  // A change reads as a change only with its sign on it, and Napoleon draws that
  // sign — "(+384)", "(-371)" — so a column that says its bracketed value is signed
  // gets the plus back that String() drops. A minus comes along on its own.
  const shown = column.signed && second > 0 ? `+${second}` : twinNumber(second);
  return `${value} (${shown})`;
}

// What each column holds, in English, whatever the screenshot's language. The twin
// reads the same for a German panel as an English one, which is the point: the reader
// checking it does not have to know the language the battle was fought in.
//
// This is a lookup on the FIELD, not a translation of the label — the reader has
// already said which value the column carries, so nothing has to be understood twice
// and there is nothing to mistranslate. A column whose field is not listed keeps the
// panel's own word.
const FIELD_LABELS = {
  player: 'Player',
  men_deployed: 'Deployed',
  men_lost: 'Losses',
  men_remaining: 'Remaining',
  enemies_killed: 'Enemies killed',
  prisoners: 'Prisoners',
  skill_rating: 'Skill rating',
  rating_change: 'Rating change',
  achievements: 'Achievements',
};

// Rome names its groups rather than numbering them, and the role is what the heading
// means, so English follows from the role the same way a column's does.
const ROLE_HEADINGS = {
  own: 'Your army',
  allied: 'Allied army',
  enemy: 'Enemy army',
};

// The panel's own wording, kept on the element that replaced it, so what the reader
// actually transcribed is a hover away and never simply lost.
function keepOriginal(node, original) {
  if (original) node.title = `On the panel: ${original}`;
  return node;
}

// A piece of the panel's own words, in English. The reader returns them verbatim
// under `key` and an English rendering under `key_en`; where it could give no English
// the panel's words stand, since a blank line says less than a foreign one.
function chrome(source, key) {
  const own = source && source[key];
  const english = source && source[`${key}_en`];
  return { text: english || own || null, original: english && own !== english ? own : null };
}

function chromeNode(panel, key, className) {
  const { text, original } = chrome(panel, key);
  if (!text) return null;
  return keepOriginal(el('div', className, text), original);
}

// The block's own header row, in the panel's order. A column the twin has no English
// word for keeps the panel's, and a header the panel leaves blank stays blank.
function twinHeader(columns, options = {}) {
  const head = el('div', 'twin-head');
  columns.forEach((column) => {
    const cell = el('span', column.field === 'player' ? 'twin-name' : 'twin-num');
    const own = column.label === null || column.label === undefined ? '' : column.label;
    // Rome draws a name column but deliberately leaves its header blank. The field
    // still says "player" so rows can be derived, but the twin must not turn that
    // internal field name into wording the screenshot never contained.
    const english = options.blankNameHeader && column.field === 'player'
      ? '' : FIELD_LABELS[column.field];
    cell.textContent = english || own;
    if (english && own && english !== own) keepOriginal(cell, own);
    head.appendChild(cell);
  });
  return head;
}

// One row. The row whose unit cards the panel shows is marked the way the panel marks
// it, so the link between a grid and its owner is visible rather than asserted.
function twinRow(row, columns) {
  const sideClass = row.cards === 'left' || row.cards === 'right'
    ? ` twin-cards-${row.cards}` : '';
  const line = el('div', `twin-row${row.cards ? ' twin-shown' : ''}${sideClass}`);
  if (row.cards) line.title = `This row's unit cards are the ${row.cards} column`;
  columns.forEach((column) => {
    if (column.field === 'player') {
      line.appendChild(el('span', 'twin-name', row.player || '—'));
      return;
    }
    line.appendChild(el('span', 'twin-num', twinCell(row, column)));
  });
  return line;
}

// A card grid in the shape the panel packs it: empty slots hold their column so the
// rows below still line up under the cards they came from.
function twinGrid(grid) {
  const box = el('div', 'twin-grid');
  box.style.setProperty('--cols', Math.max(...grid.map((row) => row.length)));
  grid.forEach((row) => {
    row.forEach((slot) => {
      box.appendChild(slot === null || slot === undefined
        ? el('span', 'twin-slot twin-empty')
        : el('span', 'twin-slot', twinNumber(slot)));
    });
  });
  return box;
}

// One side panel: the faction over its lord over its cards. A name the reader could
// not make out shows as a gap, never as a guess.
function twinSide(side, layout, className) {
  const box = el('div', `twin-side ${className}`);
  const faction = chrome(side, 'faction');
  box.appendChild(keepOriginal(
    el('div', 'twin-faction', faction.text || '—'), faction.original));
  if (layout.lord) {
    const lord = chrome(side, 'lord');
    box.appendChild(keepOriginal(el('div', 'twin-lord', lord.text || '—'), lord.original));
  }
  if (side && Array.isArray(side.grid) && side.grid.length) {
    box.appendChild(twinGrid(side.grid));
  }
  return box;
}

// Warhammer says who won with these alone — its panel carries no verdict text.
const MARKS = { victor: '◈ victor', defeated: '◇ defeated' };

function twinBlock(block, columns, options = {}) {
  const box = el('div', `twin-block${options.framed ? ' twin-framed' : ''}`);
  // A panel that repeats its header above every block gets one each; a panel that
  // heads the whole table once gets it once, from the caller.
  if (options.rule) box.appendChild(el('div', 'twin-rule'));

  // ONE line naming the group, in English, however this panel names it: an emblem it
  // draws (mark, or Napoleon's gutter marker), or a heading it writes (Rome's role).
  // The panel's own word — "Sieger", "Eure Armee" — rides along on hover rather than
  // taking a line of its own, so the twin never says the same thing twice.
  const emblem = block.mark || block.marker;
  const english = ROLE_HEADINGS[block.role] || (emblem ? MARKS[emblem] || emblem : null);
  const own = block.heading || block.label || null;
  const shown = english || own;
  if (shown) {
    const cls = emblem && !options.gutter ? 'twin-mark'
      : (options.gutter ? 'twin-gutter' : 'twin-group');
    const node = el('div', cls, shown);
    if (english && own && english !== own) keepOriginal(node, own);
    box.appendChild(node);
  }

  if (!options.sharedHeader) box.appendChild(twinHeader(columns));
  (block.rows || []).forEach((row) => box.appendChild(twinRow(row, columns)));
  return box;
}

// Attila heads its centre panel with the verdict and foots it with the clock;
// Warhammer has neither. A panel missing a piece of its chrome draws without it
// rather than refusing to draw.
function twinCentre(panel, layout) {
  const centre = el('div', 'twin-centre');
  const verdict = layout.verdict && chromeNode(panel, 'verdict', 'twin-verdict');
  if (verdict) centre.appendChild(verdict);
  const columns = Array.isArray(panel.columns) ? panel.columns : [];
  // The name column takes the free space; the rest are sized to their numbers.
  centre.style.setProperty('--numcols', Math.max(columns.length - 1, 1));
  (panel.blocks || []).forEach((block) => centre.appendChild(twinBlock(block, columns, {
    framed: layout.framedBlocks,
  })));
  if (layout.verdict && panel.duration) {
    centre.appendChild(el('div', 'twin-duration', panel.duration));
  }
  return centre;
}

// Consecutive rows sharing a team number, as one group each, carrying whichever
// gutter marker the panel drew beside the run's first row.
function teamRuns(rows) {
  const runs = [];
  (rows || []).forEach((row) => {
    const last = runs[runs.length - 1];
    if (last && last.team === row.team) last.rows.push(row);
    else runs.push({ team: row.team, marker: row.marker, rows: [row] });
  });
  return runs;
}

// One frame, one header, blocks divided in place by a rule — the shape of a panel
// that never leaves its table. Medieval 2 today; Rome and Napoleon will differ only
// in what divides the blocks.
function twinSingle(panel, layout) {
  const frame = el('div', `twin twin-single${layout.className ? ` ${layout.className}` : ''}`);
  // Napoleon suspends the verdict above the tabbed table. Other single-frame games
  // place their chrome after any controls, so this is an explicit layout property.
  if (layout.verdictFirst) {
    const leadingVerdict = chromeNode(panel, 'verdict', 'twin-verdict');
    if (leadingVerdict) frame.appendChild(leadingVerdict);
  }
  // The tab strip above the table, with the one actually showing lit.
  if (layout.tabs && Array.isArray(panel.tabs)) {
    const tabs = el('div', 'twin-tabs');
    const english = Array.isArray(panel.tabs_en) ? panel.tabs_en : [];
    panel.tabs.forEach((name, i) => {
      const shown = english[i] || name;
      const tab = el('span',
        name === panel.active_tab ? 'twin-tab twin-tab-on' : 'twin-tab', shown);
      tabs.appendChild(keepOriginal(tab, shown !== name ? name : null));
    });
    frame.appendChild(tabs);
  }
  // One strip carrying the verdict and the clock, the way Shogun 2 heads its panel.
  if (layout.strip) {
    const strip = el('div', 'twin-strip');
    const { text, original } = chrome(panel, 'verdict');
    strip.appendChild(keepOriginal(el('span', 'twin-verdict', text || '—'), original));
    if (panel.duration) strip.appendChild(el('span', 'twin-duration', panel.duration));
    frame.appendChild(strip);
  }
  const title = layout.title && chromeNode(panel, 'title', 'twin-title');
  const verdict = layout.verdict && !layout.verdictFirst
    && chromeNode(panel, 'verdict', 'twin-verdict');
  if (layout.titleFirst) {
    if (title) frame.appendChild(title);
    if (verdict) frame.appendChild(verdict);
  } else {
    if (verdict) frame.appendChild(verdict);
    if (title) frame.appendChild(title);
  }
  const columns = Array.isArray(panel.columns) ? panel.columns : [];
  frame.style.setProperty('--numcols', Math.max(columns.length - 1, 1));
  frame.appendChild(twinHeader(columns, layout));
  // A panel that names its groups needs nothing between them; one that divides them
  // with a bare rule gets the rule, which is the whole of its division.
  // A flat panel gathers its own runs: consecutive rows sharing a team number are
  // one team, which is exactly what the rule across the table divides.
  const groups = layout.flat
    ? teamRuns(panel.rows)
    : panel[layout.groups ? 'groups' : 'blocks'];
  (groups || []).forEach((group, i) => {
    frame.appendChild(twinBlock(group, columns, {
      sharedHeader: true,
      // A bare rule is Medieval 2's whole division. A panel that names its groups, or
      // frames them, needs nothing drawn between.
      rule: !layout.groups && !layout.framed && !layout.gutter && i > 0,
      framed: layout.framed,
      gutter: layout.gutter,
    }));
  });
  // Panels that foot the table with the clock rather than heading it with one.
  if (panel.duration && !layout.strip) {
    frame.appendChild(el('div', 'twin-duration', panel.duration));
  }
  return frame;
}

function twinThree(panel, layout) {
  const box = el('div', `twin twin-three${layout.className ? ` ${layout.className}` : ''}`);
  box.appendChild(twinSide(panel.left, layout, 'twin-left'));
  box.appendChild(twinCentre(panel, layout));
  box.appendChild(twinSide(panel.right, layout, 'twin-right'));
  return box;
}

function renderTwin(game, panel, mount) {
  mount.innerHTML = '';
  const layout = TWIN_LAYOUTS[game];
  if (!layout || !panel) return;
  mount.appendChild(layout.regions === 'three'
    ? twinThree(panel, layout)
    : twinSingle(panel, layout));
}
