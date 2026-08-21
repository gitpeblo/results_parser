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
  "enemy_deployed_values": [...]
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

TASK 2 — ENEMY DEPLOYED / INITIAL STRENGTH

The enemy army is ALWAYS represented by the LOWER of the two
army-summary tables/blocks in the CENTER of the screenshot.

There are two vertically stacked army-summary blocks:

- TOP block = player's/friendly team
- BOTTOM block = enemy team

For deployed strength:

- IGNORE THE TOP BLOCK ENTIRELY;
- look ONLY at the BOTTOM center summary block;
- identify the column whose meaning is deployed / initial / starting army strength;
- infer the correct column from the screenshot language and table structure;
- examples of equivalent meanings include "deployed", "initial", "starting", "fielded", or their translations;
- extract every value from that deployed/initial-strength column;
- put those values in enemy_deployed_values.

Do NOT use:

- values from the top summary block;
- losses;
- survivors / remaining troops;
- unit-card values;
- tooltip values;
- any statistic other than deployed/initial army strength.

FINAL VERIFICATION:

1. Every visible unit card in the LEFT column contributes exactly one entry to left_rows.
2. Every visible unit card in the RIGHT column contributes exactly one entry to right_rows.
3. No left-column value may appear in right_rows, and no right-column value in left_rows.
4. An empty card slot is null, never 0.
5. A card displaying 0 produces 0.
6. left_rows and right_rows each hold exactly as many rows as that column has card-bearing rows — no trailing row, no all-null row.
7. In each grid, no value may follow an empty slot.
8. enemy_deployed_values must contain ONLY deployed/initial-strength values from the LOWER center summary block.
9. No deployed values from the TOP summary block may be included.
10. Field identification must be based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

PROMPT_MEDIEVAL2 = """
Analyze this Medieval 2 Total War battle-results screenshot.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning, not by one specific word or translation.

Return ONLY JSON matching the required schema.

TASK 1 — PLAYER KILLS

The battle-results table directly reports kills for each player.

The submitted player is ALWAYS in the TOP team block.

For kill extraction:

- look ONLY at the TOP team block;
- identify the submitted player's row;
- identify the column whose meaning is enemies killed / opponents killed / kills;
- infer the correct column from the screenshot language and table structure;
- read ONLY the submitted player's value in that kills column;
- put that single integer in kill_values.

Do NOT sum unit cards.
Do NOT use values from other players.
Do NOT use values from the enemy team.

Do NOT confuse kills with:

- men deployed / placed / initial army strength;
- men lost / casualties;
- men remaining / survivors;
- prisoners / captured enemies;
- any value in parentheses if it represents a different statistic;
- any unrelated UI number.

TASK 2 — ENEMY DEPLOYED / INITIAL STRENGTH

The enemy army is ALWAYS represented by the LOWER team block in the battle-results table.

For deployed strength:

- IGNORE THE TOP team block;
- look ONLY at the LOWER enemy team block;
- identify the column whose meaning is deployed / placed / initial / starting army strength;
- infer the correct column from the screenshot language and table structure;
- read that deployed/initial value for EVERY enemy player in the LOWER team block;
- put all those values in enemy_deployed_values.

Do NOT use:

- losses / casualties;
- remaining / survivors;
- kills;
- prisoners / captures;
- values from the TOP team block;
- unit-card values;
- any unrelated UI number.

LANGUAGE RULE:

- Do NOT depend on fixed labels such as "Gegner Getötet" or "Man. Platziert".
- Determine the screenshot language automatically.
- Use the semantic role and position of each column.
- English, German, Italian, Spanish, and other languages are all valid.

FINAL VERIFICATION:

1. kill_values must contain ONLY the submitted player's direct kill total from the TOP team block.
2. kill_values should normally contain exactly ONE integer.
3. enemy_deployed_values must contain ONLY deployed/initial-strength values from the LOWER enemy team block.
4. Include every enemy player in the LOWER block.
5. Do not include any values from the TOP block in enemy_deployed_values.
6. Do not confuse prisoners/captured values with kills.
7. Field identification must be based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

PROMPT_NAPOLEON = """
Analyze this Napoleon Total War battle-results screenshot.

The screenshot may be in English, German, Italian, Spanish, or another language.
Infer the language from the screenshot itself and identify table columns by meaning, not by one specific word or translation.

Return ONLY JSON matching the required schema.

TABLE STRUCTURE

There is ONE results table listing every player as a row.
The rows are grouped into TWO teams.

Team grouping is shown by some combination of:

- a gap, divider, or change of row shading between the two groups;
- team markers, icons, arrows, or medals in the left margin spanning each group;
- the sign of the rating change (one team gains, the other loses).

The submitted player's team is ALWAYS the UPPER group of rows.
The enemy team is ALWAYS the LOWER group of rows.

TASK 1 — PLAYER KILLS

The table directly reports kills for each player.

For kill extraction:

- look ONLY at the UPPER team group;
- the submitted player is the FIRST row of that upper group;
- identify the column whose meaning is enemies killed / opponents killed / kills;
- infer the correct column from the screenshot language and table structure;
- read ONLY the submitted player's value in that kills column;
- put that single integer in kill_values.

Do NOT use values from other players, including team-mates.
Do NOT use values from the enemy team.
Do NOT sum anything.

TASK 2 — ENEMY DEPLOYED / INITIAL STRENGTH

For deployed strength:

- IGNORE the UPPER team group entirely;
- look ONLY at the LOWER enemy team group;
- identify the column whose meaning is deployed / placed / initial / starting army strength;
- infer the correct column from the screenshot language and table structure;
- read that deployed/initial value for EVERY enemy player row in the lower group;
- put all those values in enemy_deployed_values.

COLUMN CONFUSION RULES

Do NOT confuse kills or deployed strength with:

- losses / casualties;
- men remaining / survivors;
- skill rating or ranking points — typically a large four-to-five digit number,
  often followed by a signed change such as (+384) or (-430);
- any value shown in parentheses;
- achievements, medals, or icon columns;
- any unrelated UI number.

The rating column and its parenthesised change must NEVER be used.

FINAL VERIFICATION:

1. kill_values must contain ONLY the submitted player's direct kill total.
2. kill_values should normally contain exactly ONE integer.
3. That integer comes from the FIRST row of the UPPER team group.
4. enemy_deployed_values must contain ONLY deployed/initial-strength values from the LOWER team group.
5. Include every enemy player row in the lower group.
6. No value from the upper group may appear in enemy_deployed_values.
7. No rating value, and no value in parentheses, may appear in either field.
8. Field identification must be based on semantic meaning in the screenshot language, not on any single hard-coded label.

Return JSON only.
"""

EXTRACTION_PROMPTS = {
    "Warhammer 3 Total War": PROMPT_WARHAMMER3,
    "Medieval 2 Total War": PROMPT_MEDIEVAL2,
    "Napoleon Total War": PROMPT_NAPOLEON,
}
