CLASSIFICATION_PROMPT = """
Classify this screenshot as exactly one of:

Medieval 2 Total War
Warhammer 3 Total War
Napoleon Total War

Use these rules:

Medieval 2 Total War:
- a large parchment-style rectangular results panel dominates the center;
- warm beige/cream panel with an ornate decorated border;
- player statistics are presented mainly as rows in one table;
- there are no large opposing character portraits flanking the results panel;
- there are no selectable tabs above the table.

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

Return only the exact game name.
"""

PROMPT_WARHAMMER3 = """
Analyze this Warhammer 3 Total War battle-results screenshot.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify fields by meaning, not by one specific word or translation.

Return ONLY JSON matching this schema:

{
  "left_rows": [[...], ...],
  "right_rows": [[...], ...],
  "rows": [
    {
      "team": 1,
      "player": "(Arm)_Katragon",
      "men_deployed": 930,
      "men_lost": 908,
      "men_remaining": 22
    }
  ]
}

TASK 1 — UNIT CARD KILLS, BOTH ARMIES

Both armies show unit cards: one army's cards are in the LEFT column, the other
army's cards are in the RIGHT column. Each card carries a banner with a skull
icon and a kill count. The banner colour varies between factions — identify the
banner by the skull icon and its position at the bottom of the card, not by colour.

Transcribe EVERY kill count from BOTH columns, the left into "left_rows" and the
right into "right_rows". Report both, so that neither gets mixed into the other.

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

Transcribe EVERY row of EVERY block into "rows":

- number the blocks 1, 2, 3 ... strictly TOP to BOTTOM, and give every row in a block
  that block's number as "team";
- count the blocks before reading them; do not assume there are two;
- emit the rows in the order they appear on screen, top block first, and top row first
  within a block;
- "player": the commander name as written, verbatim, including any clan tag,
  punctuation, digits or symbols. Never substitute the faction name or the character
  name from the side panels;
- "men_deployed": that row's deployed / placed / initial / starting strength;
- "men_lost": that row's losses / casualties;
- "men_remaining": that row's survivors / remaining troops;
- identify the columns by meaning, from the block's own header row and the screenshot
  language. Equivalent labels include deployed / aufgestellt / fielded / initial,
  losses / verluste / casualties, and remaining / verbleibend / surviving;
- if a numeric cell is absent or unreadable, emit null. Never substitute 0;
- team numbers describe POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription.

Do NOT report in "rows":

- unit-card values;
- tooltip or pop-up values, including a hovered unit's kills or damage;
- the faction or lord names in the flanking side panels;
- any unrelated UI number.

FINAL VERIFICATION:

1. Every visible unit card in the LEFT column contributes exactly one entry to left_rows.
2. Every visible unit card in the RIGHT column contributes exactly one entry to right_rows.
3. No left-column value may appear in right_rows, and no right-column value in left_rows.
4. An empty card slot is null, never 0.
5. A card displaying 0 produces 0.
6. left_rows and right_rows each hold exactly as many rows as that column has card-bearing rows — no trailing row, no all-null row.
7. In each grid, no value may follow an empty slot.
8. Every commander row visible in every center block appears exactly once in "rows".
9. Team numbers start at 1 for the top block and increase downward with no gaps.
10. A block holding two commanders yields two rows on the same team, not one row or two teams.
11. No card value, and no tooltip value, appears in "rows".
12. Field identification must be based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

PROMPT_MEDIEVAL2 = """
Analyze this Medieval 2 Total War battle-results screenshot.

Transcribe the ENTIRE battle-results table. Do not decide who won, who is an ally,
or who is an enemy — report the table exactly as it is laid out on screen.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning,
not by one specific word or translation.

Return ONLY JSON matching this schema:

{
  "outcome": "Clear Defeat",
  "rows": [
    {
      "team": 1,
      "player": "(Arm)_Pdawg",
      "men_deployed": 905,
      "men_lost": 863,
      "men_remaining": 42,
      "enemies_killed": 982,
      "prisoners": 180
    }
  ]
}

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
- number the blocks 1, 2, 3 ... strictly TOP to BOTTOM, and give every row in a
  block that block's number as "team";
- blocks need NOT contain the same number of rows: 1v1, 2v2, 4v4, 2v2v2 and uneven
  line-ups all occur. Never place a separator where the screenshot does not show one,
  and never split a block just to even the sides out;
- emit the rows in the order they appear on screen, top row first, so that row order
  and team numbering both follow the screenshot;
- team numbers describe POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription;
- clan or team tags inside player names are NOT team indicators: the same tag can
  appear in more than one block. Use the separators, never the names.

PER-ROW FIELDS

For every player row, in every block, report:

- "team": the block number, counted from the top;
- "player": the player name as written, transcribed verbatim, including any clan
  tag, punctuation, digits or symbols;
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

"outcome" is the panel's own verdict text above the table, transcribed verbatim in
the screenshot language ("Clear Defeat", "Close Victory", "Niederlage", ...).

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- if a row shows no bracketed number in the kills column, "prisoners" is null;
- if no verdict text is visible, "outcome" is null;
- read small glyphs by shape rather than defaulting to a round number: a 4 has an
  open diagonal and a stem, a 0 is a closed loop.

Do NOT report:

- any total, average or summary row that is not a player;
- rating, ranking or score columns;
- tooltip or pop-up values;
- any unrelated UI number.

FINAL VERIFICATION:

1. Every player row visible in the table appears exactly once in "rows".
2. "rows" is in top-to-bottom screen order.
3. Team numbers start at 1 for the top block and increase downward with no gaps.
4. The number of distinct team numbers equals the number of blocks you counted.
5. Every row carries all seven fields; unreadable numeric cells are null, not 0.
6. "enemies_killed" is the plain number and "prisoners" the bracketed one, never reversed.
7. No row is invented, and no visible row is omitted, to make the blocks equal in size.
8. Column identification is based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

PROMPT_NAPOLEON = """
Analyze this Napoleon Total War battle-results screenshot.

Transcribe the ENTIRE battle-results table. Do not decide who won, who is an ally,
or who is an enemy — report the table exactly as it is laid out on screen.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning,
not by one specific word or translation.

Return ONLY JSON matching this schema:

{
  "outcome": "Victory",
  "rows": [
    {
      "team": 1,
      "player": "(Arm)_Starkill",
      "men_deployed": 2204,
      "men_lost": 1755,
      "enemies_killed": 2044,
      "skill_rating": 26582,
      "rating_change": 384
    }
  ]
}

WHAT TO READ

Read the table under the "Battle Results" tab. If a "Unit Statistics" tab is also
present, ignore it. The panel may sit inside a larger screenshot, and may be scaled
down or re-compressed — read it carefully rather than assuming that faint detail is
absent.

TABLE STRUCTURE

The table lists every player as one row, and the rows are grouped into TEAM BLOCKS of
consecutive rows.

- there may be TWO blocks, but there may also be THREE or more, or only ONE.
  Never assume the count;
- number the blocks 1, 2, 3 ... strictly TOP to BOTTOM, and give every row in a block
  that block's number as "team";
- blocks need NOT be the same size;
- the PRIMARY signal is the SIGN of the rating change. A team wins or loses together,
  so every player in one block shares one sign: all gains, or all losses. Read the
  signs down the column first, and start a NEW block wherever the sign flips between
  two consecutive rows. Two rows with the same sign, with no sign flip between them,
  are on the SAME team;
- the secondary signal is a marker in the LEFT MARGIN — a medal, star, arrow or
  similar — drawn once per block and spanning that block's rows. Use it to confirm the
  split, and use it alone when no rating changes are shown;
- do NOT group by row shading. The rows are shaded in alternating bands, so shading
  changes on EVERY row and says nothing about teams;
- emit the rows in the order they appear on screen, top row first;
- team numbers describe POSITION ONLY. No block is "friendly" and no block is
  "enemy" — that is decided later, outside this transcription;
- clan or team tags inside player names are NOT team indicators.

PER-ROW FIELDS

For every player row report:

- "team": the block number, counted from the top;
- "player": the player name as written, verbatim, including any clan tag,
  punctuation, digits or symbols;
- "men_deployed": the deployed / placed / initial army strength;
- "men_lost": the losses / casualties;
- "enemies_killed": the enemies killed;
- "skill_rating": the rating number — typically four or five digits;
- "rating_change": the signed change shown with the rating, as a positive or
  negative integer. "(+384)" is 384 and "(-430)" is -430.

Identify each column by meaning, from the screenshot's own header row and language.
Never put a rating value in "enemies_killed": the rating is the larger number, and it
is the one carrying a signed change beside or beneath it.

"outcome" is the panel's own verdict text, usually on a hanging sign above the table,
transcribed verbatim in the screenshot language ("Victory", "Defeat", ...).

MISSING AND UNREADABLE VALUES

- if a numeric cell is genuinely absent or you cannot read it, emit null;
- never guess, and never substitute 0 for a value you could not read;
- a cell that really shows 0 is 0. Do not confuse 0 with null;
- if no verdict text is visible, "outcome" is null.

Do NOT report:

- the achievements or medal columns;
- any total, average or summary row that is not a player;
- tooltip or pop-up values;
- any unrelated UI number.

FINAL VERIFICATION:

1. Every player row visible in the table appears exactly once in "rows".
2. "rows" is in top-to-bottom screen order.
3. Team numbers start at 1 for the top block and increase downward with no gaps.
4. Within one team, the rating changes all share the same sign — check every row of
   every block before answering, and re-split the blocks if one does not.
5. A block boundary sits exactly where the sign of the rating change flips.
6. "skill_rating" and "rating_change" hold the rating and its change; "enemies_killed" never does.
7. Unreadable numeric cells are null, not 0.
8. No row is invented, and no visible row is omitted.
9. Column identification is based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

# Games whose extraction prompt returns the whole results table rather than a
# ready-made report. Their report is derived from that transcription in derive.py.
STATS_GAMES = {
    "Medieval 2 Total War",
    "Napoleon Total War",
    "Warhammer 3 Total War",
}

EXTRACTION_PROMPTS = {
    "Warhammer 3 Total War": PROMPT_WARHAMMER3,
    "Medieval 2 Total War": PROMPT_MEDIEVAL2,
    "Napoleon Total War": PROMPT_NAPOLEON,
}
