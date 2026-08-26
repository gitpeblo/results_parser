# Prefixed to a card-grid game's prompt when the column crops travel with the
# screenshot. The instructions that follow describe the whole screen, so this says
# which of the three images each part of the answer comes from.
#
# All three go in ONE call — see column_crops() in ocr.py for why the crops exist and
# why they are not calls of their own.
COLUMN_CROP_PREAMBLE = """
You are given THREE images of the SAME battle-results screen.

- IMAGE 1 is the whole screen. Read everything EXCEPT the unit-card kill counts from
  it: the verdict, the battle duration, the faction and lord names, the column headers
  and every commander row.
- IMAGE 2 is an enlargement of the LEFT side of that same screen. Read the LEFT card
  column's kill counts from it, and from it alone — it shows those cards far larger
  than image 1 does. Ignore anything in image 2 that is not a unit card.
- IMAGE 3 is the same enlargement of the RIGHT side. Read the RIGHT card column's kill
  counts from it, and from it alone.

The three images show one screen, not three battles, so the answer describes one
battle. The instructions below describe that screen as a whole; apply them, taking the
card counts from images 2 and 3 rather than from image 1.

A crop may clip a card at its inner edge, where the column meets the centre of the
screen. Judge from image 1 how many cards the column holds, and never drop one because
image 2 or image 3 cut it.

""" + "\n"


CLASSIFICATION_PROMPT = """
Classify this screenshot as exactly one of:

Medieval 2 Total War
Rome Total War
Rome 2 Total War
Shogun 2 Total War
Attila Total War
Warhammer 3 Total War
Napoleon Total War
Unknown

Use these rules:

Medieval 2 Total War:
- a large parchment-style rectangular results panel dominates the center;
- warm beige/cream panel with an ornate decorated border;
- player statistics are presented mainly as rows in one table;
- every player row carries a small heraldic shield;
- both teams sit in ONE table frame, divided by a thin horizontal rule;
- there are no large opposing character portraits flanking the results panel;
- there are no side columns of unit cards;
- the rows are NOT grouped under headings naming whose army they are;
- FOUR numeric columns, one of which carries a second number in brackets;
- there are no selectable tabs above the table.

Rome Total War (the 2004 original, NOT its sequel Rome II):
- a cream / ivory horizontal SCROLL panel, with a rolled bar across its top and
  another across its bottom;
- a repeating square-spiral (Greek key) border runs down the panel's inner edges;
- a title sits above the verdict, and the VERDICT has its own boxed frame;
- exactly THREE numeric columns;
- the player rows are grouped under ROLE HEADINGS naming whose army each group is:
  the submitting player's own army, allied armies, and opposing armies. The headings
  are words, not numbers, and no group is a numbered team;
- a small round faction emblem sits immediately before each player name;
- a single round tick / confirm button sits at the bottom centre of the panel, and a
  round question-mark button at its top right;
- there are no unit cards, no character portraits, no tabs, no battle-duration clock
  and no bracketed second number anywhere in a column;
- it is the panel closest to Medieval 2's, so separate the two on these three points:
  Rome has THREE numeric columns, Medieval 2 has FOUR and one of them carries a
  second number in brackets; Rome groups its rows under headings that name whose
  army each group is, Medieval 2 divides one table by a plain horizontal rule with
  no heading text; Rome puts a round faction emblem before each name, Medieval 2 a
  heraldic shield.

Rome 2 Total War (the sequel — a different game from the Rome Total War above):
- the modern Warscape interface, the same generation as Attila and Warhammer 3:
  framed panels drawn over the battlefield, dark or sepia, with the verdict as a
  panel header;
- three tall dark panels stand side by side: unit cards for one faction on the left,
  the player-results table in the centre, and unit cards for the other faction on
  the right;
- the centre stacks two team blocks, each repeating Player, Deployed, Losses and
  Enemies Killed headings, and places the battle duration beneath them;
- it carries NONE of Rome Total War's marks: no cream scroll with a rolled bar top
  and bottom, no Greek-key border down the inner edges, no round tick button
  centred under the rows, and no rows grouped under "your army / allied / enemy"
  headings;
- if the panel is the ivory scroll, the answer is Rome Total War no matter which
  factions are on the field: both games field Rome.

Shogun 2 Total War:
- a dark red / maroon results panel with a narrow dark grey header strip along
  its top;
- the verdict text sits centred in that header strip, and a battle-duration clock
  sits at the strip's right end;
- each team has its OWN framed block, stacked vertically, and a block is taller
  than the rows it holds, so empty space is left below them;
- each player row begins with a round general portrait;
- a faction banner and a winner/loser label sit in the left margin of each block;
- one or more wide buttons sit along the bottom of the panel;
- the panel has no parchment texture and no ornate border, no unit cards, no
  flanking character portraits and no tabs.

Attila Total War:
- THREE separate framed panels stand side by side on a dark, map-like background,
  and all three are aged parchment or sepia;
- the LEFT and RIGHT panels are columns of unit cards, each card carrying a skull
  icon and a kill count, and each column has a FACTION NAME as its own header
  above the panel;
- the CENTRE panel carries the verdict text as its header, then one block per team,
  each block headed by a small round emblem and a row of column labels;
- a "battle duration" line sits at the foot of the centre panel;
- below the centre panel are a box of advice or tip text and a single wide
  Continue button;
- there are NO large character or lord portraits anywhere;
- a card row holds up to EIGHT cards.

Warhammer 3 Total War:
- there are large character or lord portraits on the left and right;
- unit cards appear in side columns;
- battle statistics appear in smaller central summary blocks.

Napoleon Total War:
- a cool blue-grey / steel panel over a muted photographic battlefield;
- two selectable tabs sit above the results table;
- one table lists every player as a row, with a small flag or portrait icon per row;
- a column shows a large rating number with a signed change beneath or beside it;
- a hanging sign-board style title sits above the panel;
- there are no unit cards and no large character portraits.

Choose the game whose UI structure matches the screenshot.

Answer "Unknown" if the panel matches none of them — including a Total War title not
on the list. A wrong game is read with the wrong prompt and yields wrong numbers,
which is worse than reading nothing.

Return only the exact game name.
"""

PROMPT_WARHAMMER3 = """
Analyze this Warhammer 3 Total War battle-results screenshot.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify fields by meaning, not by one specific word or translation.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "left":  {"faction": "Hochelfen", "faction_en": "High Elves",
            "lord": "Imrik", "lord_en": "Imrik",
            "grid": [[42, 0, 3, 3, 63], [0, 61, 35, 114, null]]},
  "right": {"faction": "Dunkelelfen", "faction_en": "Dark Elves",
            "lord": "Lokhir Teufelsherz", "lord_en": "Lokhir Fellheart",
            "grid": [[0, 7, 0, 0, 0], [50, 53, 14, 26, 10], [0, 25, 26, null, null]]},
  "columns": [
    {"label": "Kommandant",  "field": "player"},
    {"label": "Aufgestellt", "field": "men_deployed"},
    {"label": "Verluste",    "field": "men_lost"},
    {"label": "Verbleibend", "field": "men_remaining"}
  ],
  "blocks": [
    {
      "mark": "victor",
      "rows": [
        {"player": "(Arm)_Katragon", "cards": "left",
         "men_deployed": 500, "men_lost": 356, "men_remaining": 144},
        {"player": "(Arm)_Paul the Llama", "cards": null,
         "men_deployed": 1004, "men_lost": 448, "men_remaining": 556}
      ]
    }
  ]
}

TASK 1 — THE TWO SIDE PANELS

Both armies show unit cards: one army's cards are in the LEFT column, the other
army's cards are in the RIGHT column. Each card carries a banner with a skull
icon and a kill count. The banner colour varies between factions — identify the
banner by the skull icon and its position at the bottom of the card, not by colour.

Above each column is that army's FACTION name, and below it that army's LORD name.
Report them as "faction" and "lord", verbatim, and null where one is not legible —
never guess one from the other, and never substitute a player's name.

Report each of them a SECOND time, under "faction_en" and "lord_en", using the name
Warhammer itself gives them in English. These are the game's own names and have
official English forms: "Hochelfen" is "High Elves", "Dunkelelfen" is "Dark Elves",
"Lokhir Teufelsherz" is "Lokhir Fellheart". Where the screenshot is already English,
or where a name is the same in both — "Imrik" — repeat it rather than leaving it out.
Where you do not know the English name, repeat the verbatim one; a name you invent is
worse than a name untranslated. Where the verbatim value is null, its "_en" is null.

Transcribe EVERY kill count from BOTH columns, the left column into "left"."grid" and
the right column into "right"."grid". Report both, so that neither gets mixed into the
other.

- a row holds up to 5 card slots; emit all 5 entries for every row;
- for a slot that holds a unit card, emit its kill count as an integer;
- for a slot that is EMPTY (no unit card, just background), emit null.
  The final row is usually partly empty — those slots are null, never a number;
- cards are packed with NO gaps: they fill a row left-to-right, then continue on
  the next row. The only empty slots are the ones AFTER the last card, so once a
  slot is null, every slot after it is null too;
- count the rows that hold at least one card BEFORE transcribing, then emit
  exactly that many inner lists. Never emit a row that follows the last
  card-bearing row, and never emit a row whose entries are all null;
- one inner list per visible row of cards, in top-to-bottom order;
- within each row, left-to-right order;
- a card genuinely showing 0 contributes 0. Do not confuse 0 with null;
- single-digit values are small on screen: read the glyph shape, do not default
  to 0. A 4 has an open diagonal and a stem; a 0 is a closed loop.

Read only kill-banner numbers. Do NOT use:

- unit size or models remaining;
- losses;
- damage;
- gold value or experience;
- health bars, or the ability and spell icons in the arc BELOW the kill banner;
- tooltip statistics, or any number inside a help pop-up such as a loyalty value;
- any unrelated UI number.

TASK 2 — THE COMMANDER BLOCKS

In the CENTER of the screenshot are army-summary blocks, stacked vertically. Each block
is one TEAM, and each ROW inside a block is one commander: a name, then that
commander's deployed strength, losses and survivors.

A battle can be one-against-one, in which case each block holds a single row, or
two-against-two or larger, in which case a block holds one row per allied commander.

Report the blocks' shared header row once, as "columns":

- one entry per column the header shows, left to right, in the header's own order;
- "label" is the header word VERBATIM in the screenshot's language — "Kommandant",
  "Aufgestellt", "Verluste", "Verbleibend" in German; "Lord", "Deployed", "Losses",
  "Remaining" in English. Do not translate it, and do not tidy it;
- "field" says which value that column holds: "player", "men_deployed", "men_lost"
  or "men_remaining";
- report the NAME column too, as {"label": <the header word>, "field": "player"}. If
  the panel leaves that header blank, report "label": null.

Transcribe EVERY block into "blocks", and EVERY row of every block into its "rows":

- emit the blocks strictly TOP to BOTTOM. Their order IS their team numbering, so no
  block carries a number of its own;
- count the blocks before reading them; do not assume there are two;
- emit the rows in the order they appear on screen, top row first within a block;
- "mark": which emblem sits above the block. A laurel wreath around an axe marks the
  VICTOR; a torn, bloodied banner marks the DEFEATED. Report "victor" or "defeated",
  or null if you cannot tell the two apart. This panel carries no verdict TEXT — the
  emblems are the whole outcome, so do not invent a verdict string;
- "player": the commander name as written, verbatim, including any clan tag,
  punctuation, digits or symbols. Never substitute the faction name or the lord
  name from the side panels;
- "men_deployed": that row's deployed / placed / initial / starting strength;
- "men_lost": that row's losses / casualties;
- "men_remaining": that row's survivors / remaining troops;
- identify the columns by meaning, from the block's own header row and the screenshot
  language. Equivalent labels include deployed / aufgestellt / fielded / initial,
  losses / verluste / casualties, and remaining / verbleibend / surviving;
- if a numeric cell is absent or unreadable, emit null. Never substitute 0;
- block order describes POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription.

"cards" — WHICH ROW OWNS A SIDE PANEL

Exactly ONE row in each block is drawn differently from the rows around it: a coloured
OUTLINE is drawn around it, while its neighbours carry only a fill. The colour varies
between battles — cyan, magenta, red — because it is a UI theme, not a meaning. Find
the row by its outline, never by its colour.

That outlined row is the army whose unit cards fill one of the side columns:

- the outlined row in the TOP block gets "cards": "left";
- the outlined row in the BOTTOM block gets "cards": "right";
- every other row gets "cards": null;
- a block holding a single commander still has that row outlined, and it still gets
  "left" or "right";
- if no row in a block is outlined, give every row in that block null. Do not guess
  which row it would have been;
- with three or more blocks, only the top and bottom ones have a side column. Give
  every row in a middle block null.

Do NOT report in "blocks":

- unit-card values;
- tooltip or pop-up values, including a hovered unit's kills or damage;
- the faction or lord names in the flanking side panels;
- any unrelated UI number.

FINAL VERIFICATION:

1. Every visible unit card in the LEFT column contributes exactly one entry to "left"."grid".
2. Every visible unit card in the RIGHT column contributes exactly one entry to "right"."grid".
3. No left-column value may appear in "right"."grid", and no right-column value in "left"."grid".
4. An empty card slot is null, never 0.
5. A card displaying 0 produces 0.
6. Each grid holds exactly as many rows as that column has card-bearing rows — no trailing row, no all-null row.
7. In each grid, no value may follow an empty slot.
8. Every commander row visible in every center block appears exactly once.
9. The blocks are emitted top to bottom, with none skipped and none invented.
10. A block holding two commanders yields two rows in one block, not one row or two blocks.
11. No card value, and no tooltip value, appears in a block row.
12. Field identification must be based on semantic meaning in the screenshot language, not on any single hard-coded label.
13. "faction_en" and "lord_en" give Warhammer's own English names for the faction and
    lord beside them, and are null exactly where their verbatim counterparts are.
15. "columns" holds one entry per column the block header shows, in header order, including the name column, with every label verbatim in the screenshot's language.
15. Exactly one row per block carries a "cards" value, or none at all if no row in that block is outlined. Two rows in one block may never both carry one.
16. "mark" is "victor", "defeated" or null, and no verdict string is invented.

Return JSON only.
"""


# Rome II's multiplayer results screen: two unit-card panels flank a central table.
# Unlike Attila and Warhammer, kills are already totalled per player in that table;
# the side grids are retained for the twin, not used to derive the report.
PROMPT_ROME2 = """
Analyze this Rome 2 Total War battle-results screenshot. This is the sequel with a
dark three-panel Warscape interface, not the ivory scroll from Rome Total War (2004).

Transcribe the complete results interface. Return ONLY JSON matching this schema:

{
  "verdict": "Pyrrhussieg",
  "verdict_en": "Pyrrhic Victory",
  "duration": "00:16:20",
  "left": {"faction": "Pontos", "faction_en": "Pontus", "grid": [
    [141, 125, 222, 371, 231], [149, 137, 81, 25, 51],
    [202, 154, 114, 160, 224], [55, 23, 28, 63, 31]
  ]},
  "right": {"faction": "Rom", "faction_en": "Rome", "grid": [
    [null, 159, 121, 80, 79], [169, 257, 166, 74, 104],
    [62, 66, 65, 149, 210], [112, 148, 125, 247, 56]
  ]},
  "columns": [
    {"label": "Wichtiger Charakter", "field": "player"},
    {"label": "Aufgestellt", "field": "men_deployed"},
    {"label": "Verluste", "field": "men_lost"},
    {"label": "Getötet", "field": "enemies_killed"}
  ],
  "blocks": [
    {"rows": [
      {"player": "(Arm)_Eigesl...", "cards": "left", "men_deployed": 2240,
       "men_lost": 1678, "enemies_killed": 2443}
    ]},
    {"rows": [
      {"player": "RandomBrother", "cards": "right", "men_deployed": 2840,
       "men_lost": 2236, "enemies_killed": 2453}
    ]}
  ]
}

LAYOUT AND LANGUAGE

- "left" and "right" are the two outer unit-card panels, in screen position.
- "faction" is the panel heading verbatim and "faction_en" is its established
  English name: for example, German "Rom" becomes "Rome" and "Pontos" becomes
  "Pontus". If the panel is already English, repeat the same name under both keys.
  Translate only the faction label; player names always remain verbatim.
- "grid" preserves the visible card layout row by row and left to right. Each entry
  is the kill count printed on that card; an empty slot is null. Do not read costs,
  health, ammunition, card indices, or any other small number.
- "columns" is the centre table's repeated header row, once, in left-to-right order.
  Keep labels verbatim but identify fields by meaning in the screenshot language.
- The first column is the player / important-character name column. The remaining
  columns mean Deployed, Losses, and Enemies Killed.
- "blocks" contains the upper team and lower team, in screen order. Include every
  visible player row exactly once. A divider and a repeated header separate teams.
- Every player row also carries "cards": "left", "right", or null. The centre table
  visibly highlights/selects the player whose unit cards are displayed in each outer
  panel: mark that row "left" for the left grid and "right" for the right grid. All
  other rows are null. Do not assign a grid merely from team position; use the row's
  visible selection/highlight and faction emblem. Exactly one row should own each
  populated side grid.
- A wrapped or clipped player name is one row. Transcribe what is visibly readable;
  do not invent missing characters.
- "verdict" is the central heading verbatim and "verdict_en" its English rendering.
- "duration" is only the battle-duration clock, without its label.
- Unreadable numeric cells and empty card positions are null, never zero.
- Read only the three results panels. Ignore the battlefield/background, tips,
  buttons, decorative icons and unrelated UI text.

FINAL CHECK: both team blocks are present; every table number is in its semantic
column; every card count remains in its screen position; one visibly selected row
owns each populated grid; the table's enemies-killed values are not recomputed from
card grids.

Return JSON only.
"""

PROMPT_MEDIEVAL2 = """
Analyze this Medieval 2 Total War battle-results screenshot.

Transcribe the ENTIRE battle-results table. Do not decide who won, who is an ally,
or who is an enemy — report the table exactly as it is laid out on screen.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning,
not by one specific word or translation.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "verdict": "Clear Defeat",
  "title": "Battle Results",
  "columns": [
    {"label": null,             "field": "player"},
    {"label": "Men Deployed",   "field": "men_deployed"},
    {"label": "Men Lost",       "field": "men_lost"},
    {"label": "Men Remaining",  "field": "men_remaining"},
    {"label": "Enemies Killed", "field": "enemies_killed", "bracketed": "prisoners"}
  ],
  "blocks": [
    {
      "rows": [
        {"player": "(Arm)_Pdawg", "men_deployed": 905, "men_lost": 863,
         "men_remaining": 42, "enemies_killed": 982, "prisoners": 180}
      ]
    }
  ]
}

THE PANEL'S OWN LABELS

- "verdict": the panel's verdict text above the table, verbatim in the screenshot
  language ("Clear Defeat", "Close Victory", "Niederlage", ...). Null if absent;
- "title": the caption above the column headers, usually "Battle Results". Verbatim,
  and null if absent;
- "columns": one entry per column the table shows, LEFT TO RIGHT in the table's own
  order. "label" is the header VERBATIM in the screenshot's language — this panel
  stacks each header on two lines, so "Men Deployed" is one label, not two columns.
  "field" says which value the column holds. The name column has NO header on this
  panel, so it is reported as {"label": null, "field": "player"} and still comes
  first, because it is the leftmost column;
- the kills column shows two numbers in one cell, so its entry carries
  "bracketed": "prisoners" as well as "field": "enemies_killed".

WHAT TO READ

The battle-results panel may sit inside a larger screenshot: a whole desktop, a
browser window, or another application's interface around it. Transcribe only the
game's own results panel and ignore every number outside it. The panel may also be
scaled down, cropped or re-compressed, which softens its lines and small digits —
read it carefully rather than assuming that faint detail is absent.

TABLE STRUCTURE

The table lists every player as one row. The rows are grouped into TEAM BLOCKS,
stacked vertically and separated by a horizontal rule, a wider gap, or a break in
the row rhythm.

- there may be TWO blocks, but there may also be THREE or more, or only ONE.
  Count the separators before reading any number — never assume the count;
- a team separator is a horizontal rule running the width of the table, with the row
  spacing widening around it. The table normally also has a rule directly under the
  column headers: that one is not a separator. Every rule BELOW the first player row
  separates two teams;
- a rule can be thin, faint or low in contrast, especially in a rescaled screenshot.
  Scan the full width of the table for one, and treat a widened gap between two
  consecutive rows as a separator even where you cannot resolve the line itself;
- if you end up with every row in a single block, look once more for a separator you
  may have missed before concluding that the battle had only one team;
- emit the blocks strictly TOP to BOTTOM, as entries of "blocks". Their order IS
  their numbering, so no block carries a number of its own;
- blocks need NOT contain the same number of rows: 1v1, 2v2, 4v4, 2v2v2 and uneven
  line-ups all occur. Never place a separator where the screenshot does not show one,
  and never split a block just to even the sides out;
- emit the rows in the order they appear on screen, top row first, so that row order
  and team numbering both follow the screenshot;
- block order describes POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription;
- this panel labels its blocks with nothing at all: no heading, no emblem, no winner
  or loser mark. A bare rule is the whole of the division, so report no label for a
  block, and never invent one;
- clan or team tags inside player names are NOT team indicators: the same tag can
  appear in more than one block. Use the separators, never the names.

PER-ROW FIELDS

For every player row, in every block, report:

- "player": the player name COPIED CHARACTER BY CHARACTER. A name is a string of
  glyphs, not a word to be recognised: these are chosen by players and carry clan
  tags, brackets, braces, hyphens, digits, symbols, mixed case and misspellings on
  purpose. Copy what is drawn, in order, and add, drop or alter nothing. Do not
  regularise a name toward one you know — "Dimitar" has six letters and gains no "r"
  from "Dimitrar" being more familiar — and do not tidy brackets, braces, underscores
  or capitals. A name you had to reason about is a name you have changed;
- "men_deployed": the deployed / placed / initial / starting army strength;
- "men_lost": the men lost / casualties;
- "men_remaining": the men remaining / survivors;
- "enemies_killed": the enemies killed — the PLAIN number in that column;
- "prisoners": the number in PARENTHESES in the enemies-killed column.

The kills column holds TWO numbers per row, for example "982 (180)". The plain
number is "enemies_killed" (982) and the bracketed number is "prisoners" (180).
Report both, and never merge or swap them.

Identify each column by meaning, from the screenshot's own header row and language.
Equivalent labels include deployed / placed / fielded / initial / starting, lost /
casualties / fallen, remaining / surviving, and killed / slain, plus their
translations.

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- if a row shows no bracketed number in the kills column, "prisoners" is null;
- if no verdict text is visible, "verdict" is null;
- read small glyphs by shape rather than defaulting to a round number: a 4 has an
  open diagonal and a stem, a 0 is a closed loop.

Do NOT report:

- any total, average or summary row that is not a player;
- rating, ranking or score columns;
- tooltip or pop-up values;
- any unrelated UI number.

ENGLISH RENDERINGS OF THE PANEL'S OWN WORDS

The panel's chrome is written in the screenshot's language. Report it TWICE: verbatim
under its own key, and rendered into English under the same key with "_en" appended.

- "verdict_en": the verdict, in English;
- "title_en": the caption above the columns, in English;
- use Total War's own English wording where you know it — "Clear Defeat" for "KLARE
  NIEDERLAGE", "Close Victory" for "Knapper Sieg", "Battle Results" for
  "Schlachtresultate";
- where a verbatim value is null, its "_en" is null too. Never invent one;
- where the panel is ALREADY English, the "_en" value repeats it rather than being
  left out;
- this is the ONLY translation asked for anywhere. Player names, faction names and
  lord names are never translated — they are names, not words.

FINAL VERIFICATION:

1. Every player row visible in the table appears exactly once in "rows".
2. "rows" is in top-to-bottom screen order.
3. "blocks" holds one entry per block you counted, in top-to-bottom order.
4. Every row carries all six fields; unreadable numeric cells are null, not 0.
5. "enemies_killed" is the plain number and "prisoners" the bracketed one, never reversed.
6. No row is invented, and no visible row is omitted, to make the blocks equal in size.
7. Column identification is based on semantic meaning in the screenshot language, not on any single hard-coded label.
8. "columns" holds one entry per column the table shows, in the table's order, with
   the unheaded name column first and every other label verbatim.
9. A two-line header is one label, not two columns.

10. "verdict_en" and "title_en" say in English exactly what their verbatim counterparts say,
    and are null exactly where those are.

Return JSON only.
"""

PROMPT_NAPOLEON = """
Analyze this Napoleon Total War battle-results screenshot.

Transcribe the ENTIRE battle-results table. Do not decide who won, who is an ally,
or who is an enemy — report the table exactly as it is laid out on screen.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning,
not by one specific word or translation.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "verdict": "Victory",
  "tabs": ["Battle Results", "Unit Statistics"],
  "active_tab": "Battle Results",
  "columns": [
    {"label": "Players",      "field": "player"},
    {"label": "Deployed",     "field": "men_deployed"},
    {"label": "Losses",       "field": "men_lost"},
    {"label": "Enemy Killed", "field": "enemies_killed"},
    {"label": "Skill Rating", "field": "skill_rating",
     "bracketed": "rating_change", "signed": true},
    {"label": "Achievements", "field": "achievements"}
  ],
  "rows": [
    {"team": 1, "marker": "victor", "player": "(Arm)_Starkill",
     "men_deployed": 2204, "men_lost": 1755, "enemies_killed": 2044,
     "skill_rating": 26582, "rating_change": 384, "achievements": null},
    {"team": 1, "marker": null, "player": "LaGarde",
     "men_deployed": 2044, "men_lost": 1379, "enemies_killed": 1189,
     "skill_rating": 23330, "rating_change": 416, "achievements": null}
  ]
}

THE PANEL'S OWN LABELS

- "verdict": the panel's verdict text, usually on a hanging sign above the table,
  verbatim in the screenshot language ("Victory", "Defeat", ...). Null if absent;
- "tabs": the selectable tabs above the table, left to right, each verbatim —
  normally "Battle Results" and "Unit Statistics", or their translations;
- "active_tab": which of them is currently shown. It is the one drawn raised and
  lit, joined to the table below it; the other looks recessed;
- "columns": one entry per column the table shows, LEFT TO RIGHT in the table's own
  order. "label" is the header VERBATIM in the screenshot's language. This panel DOES
  head its name column — "Players" — so report that label rather than null;
- the rating column shows TWO numbers stacked in one cell, the rating over its signed
  change, so its entry carries "bracketed": "rating_change" and "signed": true as
  well as "field": "skill_rating";
- the achievements column is usually empty. Report it in "columns" all the same, and
  give each row "achievements": null where nothing is drawn in that cell — the column
  is part of the table's shape even when it holds nothing.

WHAT TO READ

Read the table under the "Battle Results" tab. If a "Unit Statistics" tab is also
present, ignore it. The panel may sit inside a larger screenshot, and may be scaled
down or re-compressed — read it carefully rather than assuming that faint detail is
absent.

TABLE STRUCTURE

The table lists every player as one row, and the rows are grouped into TEAM BLOCKS of
consecutive rows.

- report the rows FLAT, in one list, exactly as the table stacks them top to bottom.
  Do not nest them into groups: this table is one run of rows, and a team is an
  ANNOTATION on a row, not a container around it;

- "team": the team that row belongs to, numbered 1, 2, 3 ... from the TOP. Give every
  row a number. Consecutive rows on the same team share a number, so a 2v2 reads
  1, 1, 2, 2 — four rows and two distinct numbers, never 1, 2, 3, 4;

- a HORIZONTAL RULE marks where one team ends and the next begins. It is a dark line
  running the FULL WIDTH of the table. Rows WITHIN a team have no such line between
  them: they merely alternate in shade. A stripe is not a rule, and the line beneath
  the column headers is not one either. Count the full-width rules inside the table
  body before numbering: a 2v2 has exactly ONE, and therefore two teams;

- "marker": the gutter marker beside that row, or null where the gutter is empty. A
  gold star inside a laurel wreath is "victor", a white flag is "defeated". It is
  drawn ONCE per team, beside that team's FIRST row, so most rows carry null. An
  empty gutter does NOT start a new team — it means the row continues the team above;

- the far-left gutter also changes shade from one team to the next, which is a second
  way to see the same boundary;

- a team wins or loses together, so every row on one team shares the SIGN of its
  rating change. Use this only to CHECK a numbering you already made from the rules:
  if two consecutive rows share a sign but you gave them different team numbers, you
  mistook a stripe for a rule. Never alter a rating change to agree with a numbering
  — read every sign as it is drawn;

- there may be TWO teams, but there may also be THREE or more, or only ONE. Never
  assume the count, and teams need NOT be the same size;
- team numbers describe POSITION ONLY. No team is "friendly" and no team is "enemy" —
  that is decided later, outside this transcription;
- a clan tag in a player name is NOT a team indicator: the same tag appears on both
  sides. Use the gutter markers, never the names.

PER-ROW FIELDS

For every player row, report:

- "player": the player name COPIED CHARACTER BY CHARACTER. A name is a string of
  glyphs, not a word to be recognised: these carry clan tags, brackets, asterisks,
  underscores, digits and mixed case on purpose. Copy what is drawn, in order, and
  add, drop or alter nothing;
- "men_deployed": the deployed / placed / initial army strength;
- "men_lost": the losses / casualties;
- "enemies_killed": the enemies killed;
- "skill_rating": the LARGER number in the rating cell, typically four or five
  digits, drawn on the upper line;
- "rating_change": the SIGNED number below it, in brackets — "(+384)", "(-371)".
  Report it as a signed integer: 384 for "(+384)", -371 for "(-371)". Keep the minus;
- "achievements": whatever the achievements cell holds, or null when it is empty.

Never put a rating value in "enemies_killed": the rating is the larger number, and it
carries a signed change beneath it that a kill count never has.

This panel has NO survivors and NO prisoners column. Do not report either, and do not
compute survivors by subtracting losses from deployed — a number this panel does not
show is a number you do not report.

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- if no verdict text is visible, "verdict" is null.

Do NOT report:

- any total, average or summary row that is not a player;
- tooltip or pop-up values;
- any unrelated UI number.

ENGLISH RENDERINGS OF THE PANEL'S OWN WORDS

The panel's chrome is written in the screenshot's language. Report it TWICE: verbatim
under its own key, and rendered into English under the same key with "_en" appended.

- "verdict_en": the verdict on its hanging sign, in English;
- "tabs_en": the tab names, in the same order as "tabs", in English;
- use Total War's own English wording where you know it — "Clear Defeat" for "KLARE
  NIEDERLAGE", "Close Victory" for "Knapper Sieg", "Battle Results" for
  "Schlachtresultate";
- where a verbatim value is null, its "_en" is null too. Never invent one;
- where the panel is ALREADY English, the "_en" value repeats it rather than being
  left out;
- this is the ONLY translation asked for anywhere. Player names, faction names and
  lord names are never translated — they are names, not words.

FINAL VERIFICATION:

1. Every player row visible in the table appears exactly once in "rows", flat, in
   top-to-bottom screen order.
2. Every row carries a "team" number, counted from 1 at the top with no gaps.
3. Consecutive rows on the same team SHARE a number. Four rows in a 2v2 are numbered
   1, 1, 2, 2 — never 1, 2, 3, 4, and never 1, 2, 3.
4. A team number changes only across a full-width RULE. No number changed because a
   row's gutter was empty, or because two rows differ in shade.
5. The count of distinct team numbers is one more than the count of full-width rules
   inside the table body. The line beneath the column headers is not one of them.
6. Every rating change was read as drawn, with its own sign, and none was altered to
   agree with a numbering.
7. "skill_rating" and "rating_change" hold the rating and its change; "enemies_killed" never does.
8. Unreadable numeric cells are null, not 0.
9. No row is invented, and no visible row is omitted.
10. Column identification is based on semantic meaning in the screenshot language, not on any single hard-coded label.
11. "columns" holds one entry per column the table shows, in the table's order,
    including the achievements column, with every label verbatim.
12. "tabs" holds every tab above the table and "active_tab" names the one shown.
13. "rating_change" keeps its sign: negative for a loss of rating.

14. "verdict_en" and "tabs_en" say in English exactly what their verbatim counterparts say,
    and are null exactly where those are.

Return JSON only.
"""

PROMPT_SHOGUN2 = """
Analyze this Shogun 2 Total War battle-results screenshot.

Transcribe the ENTIRE battle-results table. Do not decide who won, who is an ally,
or who is an enemy — report the table exactly as it is laid out on screen.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning,
not by one specific word or translation.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "verdict": "Niederlage",
  "duration": "00:16:58",
  "columns": [
    {"label": "General",        "field": "player"},
    {"label": "Aufgestellt",    "field": "men_deployed"},
    {"label": "Verluste",       "field": "men_lost"},
    {"label": "Feinde get\u00f6tet", "field": "enemies_killed"}
  ],
  "blocks": [
    {
      "mark": "defeated",
      "label": "Verlierer",
      "rows": [
        {"player": "(Arm)_HMS Artibella", "men_deployed": 2220,
         "men_lost": 1534, "enemies_killed": 760}
      ]
    }
  ]
}

THE PANEL'S OWN LABELS

- "verdict": the text centred in the header strip along the top of the panel,
  verbatim in the screenshot language ("Niederlage", "Sieg", "Defeat", ...);
- "duration": the battle-duration clock at the RIGHT end of that same strip,
  verbatim as it reads there, for example "00:16:58". Report the clock only, never
  its label ("Gefechtsdauer", "Battle duration");
- "columns": one entry per column the panel shows, LEFT TO RIGHT in its own order.
  "label" is the header VERBATIM in the screenshot's language. This panel DOES head
  its name column — "General" in both English and German — so report that label
  rather than null. "field" says which value the column holds;
- either of "verdict" and "duration" is null if it is not visible. Never invent one.

WHAT TO READ

Read ONLY the dark red results panel, the one whose header strip carries the verdict
and the battle duration. This game's results screen sits over the multiplayer lobby,
so the screenshot usually also holds a chat window, a room list and a player list —
and that player list repeats the same names beside faction names and unrelated
numbers. None of it belongs in the answer: every name and every number you report
must come from a row INSIDE the results panel.

The panel may be scaled down, cropped or re-compressed, which softens its thin
frames and small digits — read it carefully rather than assuming that faint detail
is absent.

TABLE STRUCTURE

Each TEAM is its own framed block, and the blocks are stacked vertically down the
panel. Inside a block, each player is one row: a round general portrait, the
player name, then that player's numbers.

- a block is drawn taller than the rows it holds, so there is EMPTY SPACE below the
  last row of a block. That space is the panel's own padding, not missing players:
  never emit a row for it, and never pad a block out to match the other one;
- read the number of rows a block holds from the rows that carry a portrait, a name
  and numbers. A 1v1 gives one row per block, a 2v2 two, and larger battles more;
- there may be TWO blocks, but there may also be THREE or more, or only ONE.
  Count the framed blocks before reading any number — never assume the count;
- emit the blocks strictly TOP to BOTTOM, as entries of "blocks". Their order IS
  their numbering, so no block carries a number of its own;
- "label": the word in the block's own LEFT MARGIN, beside its faction banner,
  naming that block winner or loser — "Sieger", "Verlierer", "Winner", "Loser".
  Report it VERBATIM in the screenshot's language, and null where none is drawn;
- "mark": what that same word MEANS, as one of exactly two English words whatever the
  panel's language: "victor" where the margin names the winner, "defeated" where it
  names the loser. Null where no word is drawn, or where you cannot tell which it is.
  This is the one place the panel's language is translated rather than copied, and it
  is a choice between two fixed words, not a free rendering;
- that label does NOT follow position. The winning block may be the upper one or the
  lower one, so read each block's own margin rather than inferring from the verdict
  or from which block comes first;
- blocks need NOT contain the same number of rows: uneven line-ups occur;
- emit the rows in the order they appear on screen, top block first and top row
  first within a block;
- each block carries a faction banner and a winner/loser label in the LEFT MARGIN.
  Use them to confirm where one block ends and the next begins, and nothing else:
  they never change the numbering, which follows position alone;
- block order describes POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription;
- clan or team tags inside player names are NOT team indicators: the same tag can
  appear in more than one block. Use the framed blocks, never the names.

PER-ROW FIELDS

For every player row, in every block, report:

- "player": the player name as written in the panel's own name column, transcribed
  verbatim, including any clan tag, punctuation, digits or symbols;
- "men_deployed": the deployed / placed / initial / starting army strength;
- "men_lost": the men lost / casualties;
- "enemies_killed": the enemies killed.

Identify each column by meaning, from the panel's own header row and language.
Equivalent labels include deployed / aufgestellt / placed / fielded / initial,
losses / verluste / casualties / lost, and enemies killed / feinde getötet / slain.

"verdict" is the verdict text in the header strip, transcribed verbatim in the
screenshot language ("Niederlage", "Victory", "Sieg", ...).

"duration" is the battle-duration clock at the right end of the header strip,
transcribed verbatim as it reads there, for example "00:16:58". Report the clock
only, never its label.

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- if no verdict text is visible, "verdict" is null; if no clock is visible,
  "duration" is null;
- read small glyphs by shape rather than defaulting to a round number: a 4 has an
  open diagonal and a stem, a 0 is a closed loop.

Do NOT report:

- anything from the lobby around the panel: the chat window, the room list, or the
  player list with its faction names;
- the general portraits, the faction banners or the winner/loser labels;
- the buttons below the panel, and any number on them;
- a survivors, prisoners or rating figure: this panel has no such column, so never
  compute or invent one;
- any total, average or summary row that is not a player;
- tooltip or pop-up values;
- any unrelated UI number.

ENGLISH RENDERINGS OF THE PANEL'S OWN WORDS

The panel's chrome is written in the screenshot's language. Report it TWICE: verbatim
under its own key, and rendered into English under the same key with "_en" appended.

- "verdict_en": the verdict in the header strip, in English;
- use Total War's own English wording where you know it — "Clear Defeat" for "KLARE
  NIEDERLAGE", "Close Victory" for "Knapper Sieg", "Battle Results" for
  "Schlachtresultate";
- where a verbatim value is null, its "_en" is null too. Never invent one;
- where the panel is ALREADY English, the "_en" value repeats it rather than being
  left out;
- this is the ONLY translation asked for anywhere. Player names, faction names and
  lord names are never translated — they are names, not words.

FINAL VERIFICATION:

1. Every player row visible inside the results panel appears exactly once, in its
   own block.
2. "blocks" is in top-to-bottom screen order, and so are the rows inside each block.
3. "blocks" holds one entry per framed block you counted.
4. Every block carries the word from its own left margin as "label", verbatim, or
   null where none is drawn — and that label was read from the margin, never inferred
   from the block's position or from the verdict.
4b. "mark" is "victor", "defeated" or null, and says what that block's own label
    means. A block whose label reads "Sieger" is marked "victor", not "Sieger".
5. No row was emitted for the empty space at the bottom of a block, and no block was
   padded out or trimmed to match another block's size.
6. Every name was read from the panel's name column, never from the lobby's
   player list.
7. Every row carries all four fields; unreadable numeric cells are null, not 0.
8. "columns" holds one entry per column the panel shows, in the panel's order, every
   label verbatim, and the name column's own header reported rather than null.
9. Column identification is based on semantic meaning in the screenshot language, not
   on any single hard-coded label.

10. "verdict_en" say in English exactly what their verbatim counterparts say,
    and are null exactly where those are.

Return JSON only.
"""

PROMPT_ATTILA = """
Analyze this Attila Total War battle-results screenshot.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify fields by meaning, not by
one specific word or translation.

The screen has THREE panels: a column of unit cards on the LEFT, a column of unit
cards on the RIGHT, and a CENTRE panel holding the verdict, one block of commanders
per team, and the battle duration.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "verdict": "Close Victory",
  "duration": "00:09:25",
  "left":  {"faction": "Himyar", "faction_en": "Himyar",
            "grid": [[17, 31, 76, 131, 80, 47, 52, 75]]},
  "right": {"faction": "Tanukhids", "faction_en": "Tanukhids",
            "grid": [[129, 54, 0, 94, 22, 6, 24, 0]]},
  "columns": [
    {"label": "General",   "field": "player"},
    {"label": "Deployed",  "field": "men_deployed"},
    {"label": "Losses",    "field": "men_lost"},
    {"label": "Remaining", "field": "men_remaining"}
  ],
  "blocks": [
    {
      "mark": "victor",
      "rows": [
        {"player": "Zoroastrian King", "cards": "left",
         "men_deployed": 2040, "men_lost": 740, "men_remaining": 1300},
        {"player": "(Arm)_Katragon", "cards": null,
         "men_deployed": 1620, "men_lost": 391, "men_remaining": 1229}
      ]
    }
  ]
}

TASK 1 — THE TWO SIDE PANELS

Each side's cards fill one column, under a header naming that side's FACTION. Report
that header as "faction", verbatim, and null where it is not legible. Report it again
as "faction_en", using the name Attila itself gives that faction in English — most of
them are historical peoples named the same in both, so repeat the verbatim name
unless you know English uses a different one. Where "faction" is null, so is
"faction_en". Every card
carries a banner with a skull icon and a kill count.

Transcribe EVERY kill count from BOTH columns, the left column into "left"."grid" and
the right column into "right"."grid". Report both, so that neither gets mixed into the
other.

- a row holds up to 8 card slots; emit all 8 entries for every row;
- for a slot that holds a unit card, emit its kill count as an integer;
- for a slot that is EMPTY (no unit card, just parchment), emit null.
  The final row is usually partly empty — those slots are null, never a number;
- cards are packed with NO gaps: they fill a row left-to-right, then continue on
  the next row. The only empty slots are the ones AFTER the last card, so once a
  slot is null, every slot after it is null too;
- count the rows that hold at least one card BEFORE transcribing, then emit
  exactly that many inner lists. Never emit a row that follows the last
  card-bearing row, and never emit a row whose entries are all null;
- one inner list per visible row of cards, in top-to-bottom order;
- within each row, left-to-right order;
- a card genuinely showing 0 contributes 0. Do not confuse 0 with null;
- counts run from 0 to several hundred, so do not assume a value is small;
- these digits are small, white on a dark banner, and drawn in a SERIF face. Read
  each one by its shape, using the tests below.

TELLING THESE DIGITS APART

The digit most often misread here is 2, which gets reported as 9, as 5 or as 1. Three
tests separate it, and each turns on one feature of the glyph:

- 2 versus 9 — a CLOSED LOOP. A 9 has a closed bowl at the top with a stem falling
  from its right side. A 2 encloses nothing at all: its top is an open curve. If you
  cannot trace a closed ring, it is not a 9;
- 2 versus 5 — WHERE THE FLAT STROKE SITS. A 5 has a flat bar across its TOP, then a
  bowl hanging below. A 2 has its flat stroke at the BOTTOM, a base the whole glyph
  stands on. Top bar means 5; base means 2;
- 2 versus 1 — A CURVE AT ALL. A 1 is a bare upright stem with serifs, no curve and
  no base running to the right. A 2 curves over at the top and ends in that flat base.

Two more that are confused less often:

- 0 versus 9 — a 0 is one closed oval with nothing above or below it. A 9 has a stem
  falling from the right of its bowl. A tail means 9; no tail means 0;
- 4 versus 9 — a 4 has an OPEN diagonal meeting a stem, enclosing a wedge that is not
  a ring.

Read a value digit by digit, applying these tests to each in turn, before you report
it. A three-digit count in this panel is usually 1xx or 2xx, so a leading digit you
read as 5 or 9 is worth checking against the loop and base tests once more.

Read only the skull-banner numbers. Do NOT use:

- the coloured strength bar along the top of a card;
- the weapon, shield or ability icons below the kill banner, or the small chevrons
  of an experience rank;
- unit size, losses, damage, gold value or experience;
- tooltip statistics, or any number inside a help pop-up;
- any unrelated UI number.

TASK 2 — THE COMMANDER BLOCKS

The CENTRE panel holds one BLOCK per team, stacked vertically and divided by a rule.
Each block is headed by a small round emblem and its own row of column labels, then
one ROW per commander: an emblem, the commander name, and that commander's numbers.

A battle can be one-against-one, in which case each block holds a single row, or
larger, in which case a block holds one row per allied commander.

Report the blocks' shared header row once, as "columns":

- one entry per column the header shows, left to right, in the header's own order;
- "label" is the header word VERBATIM in the screenshot's language — "General",
  "Deployed", "Losses", "Remaining" in English, and their equivalents in any other.
  Do not translate it, and do not tidy it;
- "field" says which value that column holds: "player", "men_deployed", "men_lost"
  or "men_remaining";
- report the NAME column too, as {"label": <the header word>, "field": "player"}. If
  the panel leaves that header blank, report "label": null.

Transcribe EVERY block into "blocks", and EVERY row of every block into its "rows":

- emit the blocks strictly TOP to BOTTOM. Their order IS their team numbering, so no
  block carries a number of its own;
- count the blocks before reading them; do not assume there are two;
- "mark": the round emblem heading the block marks that team the VICTOR or the
  DEFEATED. Report "victor" or "defeated", or null if you cannot tell them apart;
- a block is drawn taller than the rows it holds, so there is EMPTY parchment below
  the last row of a block. That space is padding, not a missing commander: never emit
  a row for it, and never pad one block out to match another's size;
- emit the rows in the order they appear on screen, top row first within a block;
- "player": the commander name COPIED CHARACTER BY CHARACTER off the panel, under
  the rules below — this panel's small text makes a name easy to tidy by accident;
- a long name may WRAP onto two lines inside its row. That is ONE name: join the
  lines with a single space and emit one row for it. That added space is the ONLY
  character you may introduce. Every other gap inside the name keeps whatever glyph
  is drawn there — usually an underscore, which is not a space. "Zorcastrian" over
  "King_(IM..." joins to "Zorcastrian King_(IM...", with a space at the line break
  and the underscore after "King" still an underscore;
- "men_deployed": that row's deployed / placed / initial / starting strength;
- "men_lost": that row's losses / casualties;
- "men_remaining": that row's survivors / remaining troops;
- identify the columns by meaning, from the block's own label row and the screenshot
  language. Equivalent labels include deployed / aufgestellt / fielded / initial,
  losses / verluste / casualties, and remaining / verbleibend / surviving;
- this table has NO kills, prisoners or rating column: the kills are on the cards.
  Never invent one, and never copy a card value into a row;
- if a numeric cell is absent or unreadable, emit null. Never substitute 0;
- block order describes POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription.

COPYING A NAME

A player name is a STRING OF CHARACTERS, not a phrase to be understood. Copy the
glyphs you see, in order, and change nothing. These names are chosen by players: they
carry underscores, brackets, digits, mixed case and misspellings on purpose, and every
one of those is part of the name.

Six ways a name gets damaged, all of them wrong:

- an UNDERSCORE read as a space. "_" is a character. "(Arm)_Katragon" has an
  underscore between ")" and "K", and "(Arm) Katragon" is a different name;
- BRACKETS altered. "(" and ")" are round brackets. Never write ")" as ".)", never add
  a full stop, and never turn "(Arm)" into "(Arm.)";
- a SPELLING corrected. If the panel reads "Zorcastrian", the name IS "Zorcastrian".
  Do not repair it to "Zoroastrian" because that is the real-world word. The closer a
  name sits to a word you know, the more carefully you must copy it letter by letter:
  a name one letter off a real word is the single easiest thing on this panel to get
  wrong, because the correction happens before you notice you made it;
- CAPITALISATION tidied. "the_legionnair" begins with a lower-case "t" and keeps it.
  Never capitalise a word because it looks as though it should be;
- a CUT-OFF name completed. The panel truncates a long name, with or without a
  trailing ellipsis. "the_legionnair" is the whole of what is drawn, so
  "the_legionnaire" and "the_Legionnaire" are both wrong: they add a letter that is
  not on screen. Transcribe exactly the characters drawn, keep the ellipsis if one is
  drawn, and add nothing after it;
- a BRACKET closed that the panel never closed. "King_(IM..." ends there. Do not
  supply the ")" you expect to follow.

Never substitute the faction name from a column header for a name you find hard to
read. Before emitting a name, read it back against the panel one character at a time
and ask of each glyph: is this actually drawn? A name you had to reason about is a
name you have changed.

"cards" — WHICH ROW OWNS A SIDE PANEL

Exactly ONE row in each block is drawn differently from the rows around it: its row is
filled PALE CREAM while its neighbours are a darker taupe. Find the row by that
lighter fill.

That paler row is the army whose unit cards fill one of the side panels:

- the paler row in the TOP block gets "cards": "left";
- the paler row in the BOTTOM block gets "cards": "right";
- every other row gets "cards": null;
- a block holding a single commander still has that row filled paler, and it still
  gets "left" or "right";
- if no row in a block is paler than the rest, give every row in that block null. Do
  not guess which row it would have been;
- with three or more blocks, only the top and bottom ones have a side panel. Give
  every row in a middle block null.

TASK 3 — VERDICT AND DURATION

- "verdict" is the text heading the CENTRE panel, transcribed verbatim in the
  screenshot language ("Close Victory", "Decisive Defeat", "Knapper Sieg", ...);
- "duration" is the battle-duration clock at the foot of the centre panel,
  transcribed verbatim as it reads there, for example "00:09:25". Report the clock
  only, never its label;
- either is null if it is not visible. Never invent one.

Do NOT report:

- the advice or tip text below the centre panel, and the Continue button;
- the commanders' emblems;
- any total, average or summary row that is not a commander;
- tooltip or pop-up values;
- any unrelated UI number.

ENGLISH RENDERINGS OF THE PANEL'S OWN WORDS

The panel's chrome is written in the screenshot's language. Report it TWICE: verbatim
under its own key, and rendered into English under the same key with "_en" appended.

- "verdict_en": the verdict heading the centre panel, in English;
- use Total War's own English wording where you know it — "Clear Defeat" for "KLARE
  NIEDERLAGE", "Close Victory" for "Knapper Sieg", "Battle Results" for
  "Schlachtresultate";
- where a verbatim value is null, its "_en" is null too. Never invent one;
- where the panel is ALREADY English, the "_en" value repeats it rather than being
  left out;
- this is the ONLY translation asked for anywhere. Player names, faction names and
  lord names are never translated — they are names, not words.

FINAL VERIFICATION:

1. Every visible unit card in the LEFT column contributes exactly one entry to "left"."grid".
2. Every visible unit card in the RIGHT column contributes exactly one entry to "right"."grid".
3. No left-column value may appear in "right"."grid", and no right-column value in "left"."grid".
4. An empty card slot is null, never 0; a card displaying 0 produces 0.
5. Each grid holds exactly as many rows as that column has card-bearing rows — no
   trailing row, no all-null row.
6. In each grid, no value may follow an empty slot.
7. Every commander row visible in every centre block appears exactly once, and a
   wrapped name yielded one row, not two.
8. The blocks are emitted top to bottom, with none skipped and none invented.
9. A block holding three commanders yields three rows in one block, not three blocks.
10. No row was emitted for the empty parchment below a block's last row.
11. No card value, and no tooltip value, appears in a block row.
12. Field identification is based on semantic meaning in the screenshot language, not
    on any single hard-coded label.
13. Every name is character-for-character what the panel draws: underscores kept as
    underscores, brackets unaltered, spelling and capitalisation untouched, and no
    truncated name completed.
14. "columns" holds one entry per column the block header shows, in header order,
    including the name column, with every label verbatim in the screenshot's language.
15. Exactly one row per block carries a "cards" value, or none at all if no row in
    that block is paler than its neighbours. Two rows in one block may never both
    carry one.
16. "mark" is "victor", "defeated" or null.
17. "verdict" is the centre panel's header text verbatim and "duration" the clock at
    its foot; neither is invented when absent.

18. "verdict_en" say in English exactly what their verbatim counterparts say,
    and are null exactly where those are.

Return JSON only.
"""


# The classic Rome engine's multiplayer results scroll — the 2004 original, not Rome
# II. It names each army's role instead of numbering the teams, which is what makes
# the team split here semantic rather than positional. Written and checked against
# RTW_0 and RTW_1; the app carried this prompt under the label "Rome 2 Total War"
# until those screenshots showed the panel it reads is the first game's.
PROMPT_ROME1 = """
Analyze this Rome Total War battle-results screenshot. This is the 2004 original,
whose panel is an ivory scroll — not its sequel Rome II.

Transcribe the ENTIRE battle-results panel. Report it exactly as it is laid out on
screen; the report built from it is assembled later, outside this transcription.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify the columns and the group
headings by meaning, not by one specific word or translation.

Transcribe the panel as the panel is LAID OUT, not as a summary of it. Report every
number it shows and every word that labels one, so that the transcription can be set
beside the screenshot and checked position by position.

Return ONLY JSON matching this schema:

{
  "title": "Schlachtresultate",
  "verdict": "NORMALER SIEG",
  "columns": [
    {"label": null,              "field": "player"},
    {"label": "Einges. M\u00e4nner",  "field": "men_deployed"},
    {"label": "Besiegte Gegner", "field": "enemies_killed"},
    {"label": "\u00dcberlebende",     "field": "men_remaining"}
  ],
  "groups": [
    {"heading": "Eure Armee", "role": "own", "rows": [
      {"player": "(Arm)_Katragon", "men_deployed": 845,
       "enemies_killed": 415, "men_remaining": 249}]},
    {"heading": "Verb\u00fcndete Armee", "role": "allied", "rows": [
      {"player": "(Arm)_HMS Artibella", "men_deployed": 761,
       "enemies_killed": 602, "men_remaining": 386}]},
    {"heading": "Gegnerische Armeen", "role": "enemy", "rows": [
      {"player": "elpaseante", "men_deployed": 430,
       "enemies_killed": 314, "men_remaining": 25}]}
  ]
}

THE PANEL'S OWN LABELS

- "title": the heading above the verdict box, usually "Schlachtresultate" or
  "Battle Results". Verbatim, null if absent;
- "verdict": the text inside its own box near the top of the panel, verbatim in the
  screenshot language ("NORMALER SIEG", "KLARE NIEDERLAGE", "Close Victory", ...).
  Null if no verdict is visible;
- "columns": one entry per column the panel shows, LEFT TO RIGHT in the panel's own
  order. "label" is the header VERBATIM in the screenshot's language — a header that
  stacks on two lines, such as "Besiegte Gegner", is ONE label and one column. "field"
  says which value it holds. The name column has NO header here, so it is reported as
  {"label": null, "field": "player"} and still comes first, being leftmost.

WHAT TO READ

Read ONLY the cream scroll panel. The battlefield behind it, the unit cards down the
left edge of the screen, the command bar along the bottom and any chat or system
message across the top are NOT part of the panel: no name and no number may come
from them. The panel may be scaled down or re-compressed — read it carefully rather
than assuming that faint detail is absent.

TABLE STRUCTURE — THE HEADINGS DECIDE THE TEAMS

The rows are grouped under HEADINGS that name whose army each group is. A heading
says one of three things, in the screenshot's own language:

- the submitting player's OWN army ("Eure Armee", "Your Army", ...);
- an ALLIED army or armies ("Verbündete Armee(n)", "Allied Armies", ...);
- an OPPOSING army or armies ("Gegnerische Armee(n)", "Enemy Armies", ...).

Report one entry in "groups" per heading the panel shows, in top-to-bottom order,
each carrying its heading VERBATIM and the role that heading names:

- the OWN-army heading gets "role": "own";
- an ALLIED heading gets "role": "allied";
- an OPPOSING heading gets "role": "enemy";
- "heading" is the panel's own words, untranslated — "Eure Armee", "Verbündete
  Armee", "Gegnerische Armeen", "Your Army", "Allied Armies", "Enemy Armies";
- "role" is one of exactly those three words, in English, whatever the panel's
  language. It is the only thing that says which side a row is on, so a group whose
  heading you cannot read is a group you cannot place: report what you can read of
  the heading and choose the role its wording indicates;
- no group carries a team number. Which side "allied" falls on is decided later,
  outside this transcription;
- a heading may be singular or plural, and a group may hold one row or several. Read
  every row of every group;
- a group heading may be absent entirely — a battle with no allies has no allied
  heading. Never invent a group, and never emit a row for a heading that has no rows
  under it;
- emit the rows in the order they appear on screen, top group first and top row
  first within a group. The own-army group leads the panel, so its first row is the
  first row of the answer;
- identify a heading by its MEANING. Do not decide from a player's clan tag: the same
  tag can appear on both sides of the battle, and it says nothing about whose army a
  row is.

PER-ROW FIELDS

For every player row, in every group, report:

- "player": the player name as written, verbatim, including any clan tag,
  punctuation, digits or symbols. Never substitute the faction emblem's faction;
- the round emblem sits tight against the name, and its RIM is not a letter. The
  emblem never covers a character: EVERY name in this panel begins at the same left
  edge, immediately right of its emblem, so nothing is hidden behind one. If the
  first glyph you would report merges with the emblem's oval, it is the rim — drop
  it, and do not restore a letter you think should be there;
- a rim arc beside a lower-case letter reads convincingly as a capital — "F", "E",
  "J", "I". Apply this test: a real first letter has a thin gap of panel background
  between it and the emblem, and sits on the same left edge as every other name in
  the panel. A capital that TOUCHES the emblem's outline, with no gap, is the rim.
  Drop it. Reporting "Felpaseante" or "Jelpaseante" where the panel shows
  "elpaseante" is exactly the mistake to avoid;
- a name may begin in lower case. That is the player's name, not something to
  correct: never add a capital the panel does not show;
- a long name may WRAP onto two lines inside its row. That is ONE name: join the
  lines with a single space and emit one row for it;
- "men_deployed": the men committed to the battle — deployed / engaged /
  eingesetzte / fielded / initial strength;
- "enemies_killed": the enemies that row's army killed — enemies defeated /
  besiegte Gegner / kills;
- "men_remaining": that row's survivors — survivors / überlebende / remaining.

Identify each column by meaning, from the panel's own header row and language. The
three headers are usually engaged men, enemies defeated and survivors, in that order
left to right, but confirm against the header text rather than assuming the order.

THIS PANEL HAS NO LOSSES COLUMN

There are exactly three numeric columns, and none of them is losses or casualties.

- do NOT report a losses figure;
- do NOT calculate one by subtracting survivors from deployed. A number this panel
  does not show is a number you do not report.

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- read small glyphs by shape rather than defaulting to a round number: a 4 has an
  open diagonal and a stem, a 0 is a closed loop.

Do NOT report:

- the unit cards stacked along the screen's left edge, and their numbers;
- the command bar, minimap or unit panel along the bottom of the screen;
- chat lines and system messages over the battlefield;
- the faction emblems, the tick button and the question-mark button;
- any total, average or summary row that is not a player;
- tooltip or pop-up values;
- any unrelated UI number.

ENGLISH RENDERINGS OF THE PANEL'S OWN WORDS

The panel's chrome is written in the screenshot's language. Report it TWICE: verbatim
under its own key, and rendered into English under the same key with "_en" appended.

- "verdict_en": the verdict in its box, in English;
- "title_en": the heading above that box, in English;
- use Total War's own English wording where you know it — "Clear Defeat" for "KLARE
  NIEDERLAGE", "Close Victory" for "Knapper Sieg", "Battle Results" for
  "Schlachtresultate";
- where a verbatim value is null, its "_en" is null too. Never invent one;
- where the panel is ALREADY English, the "_en" value repeats it rather than being
  left out;
- this is the ONLY translation asked for anywhere. Player names, faction names and
  lord names are never translated — they are names, not words.

FINAL VERIFICATION:

1. Every player row visible in the panel appears exactly once, in its own group.
2. "groups" is in top-to-bottom screen order, and the own-army group leads it.
3. Every group carries a "role" of exactly "own", "allied" or "enemy", and its heading
   verbatim in the panel's language.
4. No role came from a group's position or from a clan tag in a name.
5. No row carries a losses figure, computed or otherwise.
6. Every name and number came from inside the scroll panel, never from the unit cards,
   the command bar or a chat line.
7. A wrapped name yielded one row, not two.
7b. No name gained a leading capital from an emblem rim: every name starts at the same
    left edge, and a lower-case first letter was left lower-case.
8. Unreadable numeric cells are null, not 0.
9. Column identification is based on semantic meaning in the screenshot language, not
   on any single hard-coded label.
10. "columns" holds one entry per column the panel shows, in the panel's order, with
    the unheaded name column first and every other label verbatim.
11. A two-line header is one label, not two columns.

12. "verdict_en" and "title_en" say in English exactly what their verbatim counterparts say,
    and are null exactly where those are.

Return JSON only.
"""

# Games whose extraction prompt returns the whole results table rather than a
# ready-made report. Their report is derived from that transcription in derive.py.
# Games whose prompt transcribes a flat results table. Everything the report needs is
# selected out of it later, in derive.py.
STATS_GAMES = set()

# Games whose prompt returns a PANEL instead: a structure shaped like that game's own
# screen, which the page can draw a twin of. A game is read one way or the other, never
# both, so migrating a game means moving it from STATS_GAMES to here.
PANEL_GAMES = {
    "Attila Total War",
    "Medieval 2 Total War",
    "Napoleon Total War",
    "Rome Total War",
    "Rome 2 Total War",
    "Shogun 2 Total War",
    "Warhammer 3 Total War",
}

# Games the classifier can name but no prompt can yet read. Naming one is not a
# failure of the read — it is the reader knowing what it is looking at and knowing it
# has no instructions for that panel, which is worth saying plainly rather than
# handing the screenshot to another game's prompt and getting confident wrong numbers.
# Rome 2 leaves this dict the moment a real Rome 2 screenshot exists to write against:
# every R2TW file in assets/test_data is a duplicate of an RTW one, so the panel has
# never actually been seen here.
UNREADABLE_GAMES = {}

EXTRACTION_PROMPTS = {
    "Warhammer 3 Total War": PROMPT_WARHAMMER3,
    "Attila Total War": PROMPT_ATTILA,
    "Medieval 2 Total War": PROMPT_MEDIEVAL2,
    "Rome Total War": PROMPT_ROME1,
    "Rome 2 Total War": PROMPT_ROME2,
    "Shogun 2 Total War": PROMPT_SHOGUN2,
    "Napoleon Total War": PROMPT_NAPOLEON,
}
