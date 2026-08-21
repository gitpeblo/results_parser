# Medieval 2 full-table stats, with a derived report

Date: 2026-08-21
Status: implemented 2026-08-21 (see Implementation notes)
Scope: Medieval 2 Total War only. Warhammer 3 and Napoleon keep their current behaviour.

## Why

Today the parser reads two numbers off a Medieval 2 screenshot: the submitted player's
kills, and the deployed strength of the players it believes are enemies. Everything else
on the panel — men lost, men remaining, prisoners, the other players' kills, the battle
outcome — is discarded, and the "who is an enemy" decision is baked into the extraction
prompt as a positional rule ("the lower block").

That positional rule has already failed once (allies in the upper block were counted as
enemy deployed), and it is unfixable for Medieval 2 battles with more than two teams:
there is no single "lower block" to point at.

This design reads the whole table, then computes the existing record from it.

## Goals

- Transcribe every value in the Medieval 2 battle-results table into a `stats` structure.
- Keep the existing record — now called `report` — with its current field shape, derived
  from `stats` rather than extracted separately.
- Support any number of teams (1..N), not just two.
- Let the user correct which row is the submitted player, and re-derive the report from
  that choice without re-reading the screenshot.
- Show both structures in the frontend, alongside the screenshot, for verification.

## Non-goals

- Warhammer 3 and Napoleon full-table extraction. Their prompts, their `kill_rows` grid
  handling, and their report path are untouched. `stats` is null for them.
- Multi-user accounts or authentication. `player` becomes populated, but it is still just
  a transcribed name on a record.
- A results/history browsing UI. `/results` continues to exist and returns the new
  envelope, but no page consumes it.
- Correcting the model's numbers in the backend. See "Amended constraint" below.

## Decisions taken during design

| Question | Decision |
| --- | --- |
| Report derived from stats, or a second extraction call? | **Derived.** One model call; the report is pure selection over the transcription, so the two can never disagree. |
| The bracketed number in "Enemies Killed" (`982 (180)`) | **Prisoners.** Transcribed as `prisoners`. |
| How is the submitted player identified? | Model-independent: default to row 0, but the frontend offers a **dropdown of every player, preselected to that default**, and the user can correct it and submit. |
| How do both JSONs appear? | An **HTML table mirroring the screenshot**, plus two collapsible JSON blocks (`Stats JSON`, `Report JSON`) in the inspector modal. |
| Team count | **N teams**, numbered by screen position. |
| The current two-block prompt wording | Left as-is; the stats prompt rewrite supersedes it. |

## Amended constraint

The project has until now held that the backend interprets nothing the model returns —
`ocr.py` coerces types and sums, and any wrong number is fixed in `prompts.py` so that a
bad read stays visible instead of being quietly patched up.

This design amends that rule in one specific way: the backend now **selects** rows and
columns out of the transcription, and sums them. It still never **corrects** a value. A
misread number appears verbatim in both `stats` and `report`, and the fix still belongs
in the prompt. The selection logic lives in one pure module (`derive.py`) so that this
boundary stays legible.

## Data structures

### `stats` — faithful transcription

Teams are numbered by position on screen, top block first. Team numbers carry no notion
of friend or foe; that is decided downstream by who the submitter is.

```json
{
  "outcome": "Clear Defeat",
  "rows": [
    {"team": 1, "player": "(Arm)_Pdawg",   "men_deployed": 905, "men_lost": 863, "men_remaining": 42,  "enemies_killed": 982, "prisoners": 180},
    {"team": 1, "player": "alishamsya725", "men_deployed": 833, "men_lost": 766, "men_remaining": 67,  "enemies_killed": 357, "prisoners": 47},
    {"team": 1, "player": "titansteen196", "men_deployed": 905, "men_lost": 847, "men_remaining": 58,  "enemies_killed": 403, "prisoners": 228},
    {"team": 1, "player": "Burak Khan",    "men_deployed": 813, "men_lost": 733, "men_remaining": 80,  "enemies_killed": 432, "prisoners": 32},
    {"team": 2, "player": "Mitsubishi lung cancer for 3$", "men_deployed": 809, "men_lost": 372, "men_remaining": 437, "enemies_killed": 943, "prisoners": 140},
    {"team": 2, "player": "Nikolay777",    "men_deployed": 801, "men_lost": 447, "men_remaining": 354, "enemies_killed": 345, "prisoners": 149},
    {"team": 2, "player": "(Arm)_tigersharkwoo", "men_deployed": 969, "men_lost": 839, "men_remaining": 130, "enemies_killed": 635, "prisoners": 52},
    {"team": 2, "player": "Skolotoi",      "men_deployed": 873, "men_lost": 710, "men_remaining": 163, "enemies_killed": 691, "prisoners": 228}
  ]
}
```

Field notes:

- `outcome` is the panel's own verdict text, transcribed verbatim in the screenshot's
  language ("Clear Defeat", "Clear Victory", "Niederlage", ...). Null if not visible.
- `prisoners` is the bracketed figure in the kills column. Null when a row shows no
  bracketed value.
- Any numeric cell the model cannot read is null rather than 0, so a gap stays a gap.

### `report` — existing shape, now derived

```json
{
  "id": 9,
  "created_at": "2026-08-21T11:43:27.362442+00:00",
  "player": "(Arm)_Pdawg",
  "filename": "M2TW_0.webp",
  "game": "Medieval 2 Total War",
  "kill_values": [982],
  "kill_rows": null,
  "enemy_deployed_values": [809, 801, 969, 873],
  "total_killed": 982,
  "total_deployed": 3452
}
```

`player` was previously always the empty string; it now holds the submitter's transcribed
name. Every other field keeps its current meaning and type.

### Derivation rules

Given `stats` and a `submitter_index`:

- `submitter = stats["rows"][submitter_index]`
- `enemies = [r for r in rows if r["team"] != submitter["team"]]`
- `player = submitter["player"]`
- `kill_values = [submitter["enemies_killed"]]`, or `[]` when that cell is null
- `kill_rows = None`
- `enemy_deployed_values = [r["men_deployed"] for r in enemies if r["men_deployed"] is not None]`
- `total_killed = sum(kill_values)`, `total_deployed = sum(enemy_deployed_values)`

Because "enemy" means "not on the submitter's team", this generalises to N teams with no
special casing, and choosing a player on another team flips the enemy set automatically.

A null cell is dropped from the report's value lists — and so from its totals — because
those lists are typed as integer lists in the database and rendered as chips in the page.
It stays visible in `stats`, which is where an unreadable cell should be noticed. A
submitter whose `enemies_killed` is null therefore yields `kill_values: []` and
`total_killed: 0`, not a list containing null.

## Backend

### `prompts.py`

`PROMPT_MEDIEVAL2` is replaced by a full-table transcription prompt. It keeps the parts of
the current prompt that work — language inference, semantic column identification, glyph
reading care, no reliance on fixed labels — and changes the structural rules to:

- the table holds one or more team blocks stacked vertically, separated by horizontal
  rules or gaps in the row rhythm;
- locate those separators first, number the blocks 1..N top to bottom, and assign every
  row to exactly one block;
- blocks need not be equal in size, and the number of blocks is not always two;
- no block is inherently the enemy; transcribe positions, not allegiances;
- clan or team tags in player names are not team indicators;
- transcribe one object per player row with all six fields plus the team number;
- transcribe the outcome text verbatim.

A registry marks which games return a table rather than a report:

```python
STATS_GAMES = {"Medieval 2 Total War"}
```

### `derive.py` (new)

Pure functions. No I/O, no model client, no API key, no database.

```python
def report_from_stats(stats: dict, submitter_index: int) -> dict
```

Returns the report fields listed under "Derivation rules". Raises `ValueError` for an
out-of-range `submitter_index`, empty `rows`, or a row missing `team`.

### `ocr.py`

`extract_results` gains a branch for games in `STATS_GAMES`: validate that `rows` is a
non-empty list, coerce each numeric field to `int` or `None`, and return `{"stats": ...}`.
`parse_image` then calls `derive.report_from_stats(stats, 0)` and returns the report
fields plus `stats` and `submitter_index`. The existing path for the other two games is
unchanged, including the Warhammer `left_rows` grid flattening.

`ExtractionError` is raised when a stats response has no usable `rows`, matching how the
existing missing-field case is handled.

### `db.py`

Two nullable columns, added the same way `kill_rows` was:

```python
stats: Mapped[dict | None]          = mapped_column(JSONB, nullable=True)
submitter_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
```

`init_db` gains two `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` statements so existing
tables and the deployed database migrate themselves on startup.

`to_dict()` returns the nested envelope:

```json
{"stats": {...}, "submitter_index": 0, "report": {...}}
```

Pre-existing rows return `stats: null`, `submitter_index: null`, and their stored report.

### `main.py`

- `POST /analyze` — unchanged flow, returns the envelope.
- `PATCH /results/{result_id}` — body `{"submitter_index": int}`. Loads the record,
  re-derives the report from the **stored** `stats` (no model call, no re-upload), writes
  back the report columns, `player`, and `submitter_index`, commits, and returns the
  envelope.
  - `404` — unknown id
  - `409` — the record has no `stats` (a Warhammer or Napoleon record, or a pre-existing
    row): there is no table to re-derive from
  - `422` — `submitter_index` out of range for the stored rows
- `GET /results` — unchanged query, returns a list of envelopes.

## Frontend

### Result card

Reads `body.report` for the two stat tiles and the game badge. Otherwise unchanged.

### Inspector modal

```
┌─ screenshot ─┬─ MEDIEVAL 2 TOTAL WAR · Clear Defeat ────────────┐
│              │ Submitted player: [ T1 · (Arm)_Pdawg v ] [Apply] │
│              │                                                  │
│              │  player          dep  lost  rem  kill  pris      │
│              │ >(Arm)_Pdawg     905   863    42   982   180      │  submitter
│              │  alishamsya725   833   766    67   357    47      │
│              │  titansteen196   905   847    58   403   228      │
│              │  Burak Khan      813   733    80   432    32      │
│              │ ─────────────── team 2 ─────────────────────      │
│              │  Mitsubishi...   809.  372   437   943   140      │  . feeds enemy deployed
│              │  Nikolay777      801.  447   354   345   149      │
│              │  (Arm)_tigers... 969.  839   130   635    52      │
│              │  Skolotoi        873.  710   163   691   228      │
│              │                                                  │
│              │ Kills           1 value · total 982              │
│              │ Enemy deployed  4 values · total 3,452           │
│              │ > Stats JSON                                     │
│              │ > Report JSON                                    │
└──────────────┴──────────────────────────────────────────────────┘
```

- The table mirrors the screenshot's column order, so a misread is visible against the
  image beside it.
- Team blocks are separated by a labelled rule, matching the game panel's own rules.
- The submitter row is highlighted; the `men_deployed` cells that feed
  `enemy_deployed_values` are marked, so the derivation is visible rather than implied.
- The existing kills and enemy-deployed chip groups stay, fed from `report`.
- The single `Raw JSON` block becomes `Stats JSON` and `Report JSON`, both rendered
  through the existing `colorizeJson`.

### Dropdown and Apply

A `<select>` with one option per row, labelled `T{team} · {player}`, preselected to
`submitter_index`. Apply is disabled until the selection changes. On Apply, the page
`PATCH`es `/results/{id}` and re-renders the tiles, chips, table marks, and both JSON
blocks from the response. A failed request shows an inline message beside the button and
leaves the previous state intact.

### Warhammer 3 and Napoleon

`stats` is null, so the table, the dropdown, and the Stats JSON block are hidden and the
modal behaves exactly as it does today, with one section renamed to `Report JSON`. The
Warhammer `kill_rows` chip grid must keep working — this is the main regression risk.

### Files touched

`static/index.html` (table, select, second details block), `static/app.js`
(`renderStatsTable`, `renderSubmitterSelect`, `applySubmitter`, reworked `fillModal`),
`static/styles.css` (table, team rule, submitter highlight, marked cell).

## Testing

There is no test setup in the repository today. This design adds `pytest` as a development
dependency and unit tests for `derive.py`, which is pure and needs no API key or database:

- default submitter (row 0) on a two-team table
- a mid-block submitter on the same table
- a team-2 submitter, asserting the enemy set flips to team 1
- a three-team table, asserting enemies are every row outside the submitter's team
- out-of-range `submitter_index` raises `ValueError`
- a single-team table yields empty `enemy_deployed_values` and `total_deployed: 0`
- null numeric cells are excluded from sums and do not raise

Manual verification, since the model call is not mocked:

- `assets/test_data/M2TW_0.webp` and `M2TW_1.webp` through `/analyze`, checking every
  transcribed cell against the image in the modal
- the 8-player, 2-team Desktop screenshot that motivated this work: expect
  `total_deployed: 3452` with the default submitter, and `3456` after selecting a team-2
  player
- one Warhammer 3 and one Napoleon screenshot, confirming no behaviour change
- `PATCH /results/{id}` against a Warhammer record, expecting `409`

## Rollout

1. `derive.py` plus its tests.
2. `prompts.py` stats prompt and `STATS_GAMES`.
3. `ocr.py` stats branch.
4. `db.py` columns, migration statements, and envelope.
5. `main.py` envelope and `PATCH` endpoint.
6. Frontend table, dropdown, and two JSON blocks.

Steps 1-5 are verifiable without frontend work; step 6 is where the Warhammer regression
risk sits.

## Implementation notes

Two things the design did not anticipate, both found while verifying against real
screenshots:

**Small screenshots merged the team blocks.** A 1256x515 screenshot-of-the-app read all
eight players as `team 1`, so `enemy_deployed_values` came back empty, while the same
battle as a 1219x686 game screenshot (`M2TW_1.webp`) split 4/4 correctly. Sharpening the
prompt's description of a separator did not fix it; doubling the image did. `ocr.py` now
enlarges any upload whose short side is under 600px by a whole-number factor
(`upscale_small`), which leaves every real screenshot untouched — the smallest asset in
the repo is 686px — and is input preparation, not output correction. The prompt also
gained a `WHAT TO READ` section, because that upload was a screenshot of the parser's own
UI with the game panel inside it.

**A merged transcription has no correction path.** The dropdown re-derives the report from
a different *row*, but if the model puts every row in one team, no choice of submitter
produces a non-empty enemy set. The upscaling removes the only case seen so far, but the
gap is real: correcting team assignment would need the table cells themselves to be
editable, which is not in this design.

## Open items

- The meaning of `prisoners` is taken from the user, not verified arithmetically: team 2's
  losses (2,368) do not equal team 1's kills plus brackets (2,174 + 487) on the reference
  screenshot. If a later screenshot contradicts the label, only the field name changes —
  the transcribed number is already preserved.
- Whether more than two teams also changes the panel's visual separators (extra rules,
  different spacing) is unverified: no multi-team screenshot is available yet. The prompt
  is written to count separators rather than assume a count, and a real screenshot should
  be tested when one exists.
