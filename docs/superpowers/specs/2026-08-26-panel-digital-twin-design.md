# The panel digital twin — per-game transcription and layout

Date: 2026-08-26
Status: designed
Scope: all six readable games. Transcription, and the parsed record as shown on the
upload page. No score, ranking or per-player derivation changes.

## Why

The reader transcribes a battle panel and the page renders what it made of it. But the
rendering is generic: one table with a `team N` rule between blocks, a chip grid of the
submitter's kills, and a chip row of enemy deployed values. Three things follow from
that.

A number cannot be checked by position. To verify that `1004` was read off the right
row you have to read the screenshot, find the row, and count columns in your head,
because the twin's column order, column labels and grouping are the app's, not the
panel's.

Half the transcription is discarded. Warhammer 3 and Attila return both card grids and
`ocr.py` keeps one (`ocr.py:248-253`). `stats_from_answer` clips every row to seven
known fields, so anything a prompt learns to read that is not already in `INT_FIELDS`
is dropped on the floor.

Two of the four things it shows are derivations, not transcription. "Enemies deployed"
is a submitter-relative list the panel never displays, and the `feeds` underline marks
a sum. They belong to checking the *report*, not the *record*.

And the two are the wrong way round. A finished upload shows four derived tiles and a
six-column summary; the full parsed record only appears if you press a button. The
transcription is the thing being checked, so it is the thing that should be on screen,
and the score — which is one line of arithmetic over it — is what can be a click away.

The twin is the verification surface everything else stands on. Until a transcription
can be checked against its screenshot by eye, every number derived from it is
confidently unfalsifiable.

## Goals

- Transcribe each of the six panels into a structure shaped like that panel, keeping
  every value and every label it shows — column headers verbatim in the screenshot's
  own language, group headings, faction and lord names, verdict, clock, tabs.
- Keep both unit-card grids for Warhammer 3 and Attila, and record which table row owns
  each, as the transcription's own assertion rather than a positional rule.
- Render the "Full parsed record" view as a geometric twin of the panel: the same
  regions, the same grouping, the same column order, the same cell composition.
- Change no stored score. The projection into `stats` reproduces today's numbers
  exactly, for every game.

## Non-goals

- **Any calculation.** Per-player scoring, crediting the right card grid to the right
  player, and fixing `stats` are the step after this one. `cards` is transcribed and
  stored; nothing reads it yet.
- **Persisting the screenshot.** It stays a browser object URL (`app.js:469-471`), so
  the twin sits beside an image only in the session that uploaded it. Older records
  render the twin alone.
- **Per-game visual skins.** Geometry is reproduced; palette and texture are Armata's
  throughout. (Level B of three considered; see Decisions.)
- **Rome 2.** Still classified, still unreadable, still no prompt.

## Decisions taken during design

| Question | Decision |
| --- | --- |
| How faithful is "exact"? | **Same geometry, not same skin.** The twin reproduces the panel's arrangement — regions, grouping, column order, cell composition — in Armata's own typography and colours. Reproducing each game's art buys recognition, not verification, and creates six art directions to keep in sync. |
| One shared shape, a layout descriptor in JSON, or per-game schemas? | **Per-game schemas end to end.** Each game returns its own panel shape and gets its own renderer. Rejected: a shared shape (forces Rome's 3 columns and Medieval 2's 4 into one list), and a `layout` object in the answer (makes the model emit structure as well as values, so a misread structure yields a confidently wrong twin). |
| What happens to `stats`? | **It becomes a projection of `panel`,** produced by per-game adapters in `derive.py`, and is left otherwise untouched. Everything from `report_from_stats` down keeps working unchanged. Fixing `stats` properly is deferred. |
| Does the twin have to work for stored records? | **No — current behaviour is kept.** The screenshot is not persisted. |
| Where does the twin live? | **Inline on the upload page, beside the screenshot, rendered the moment `/analyze` answers** — no button, no click. The record is what a finished upload shows. |
| What is behind the button, then? | **The score.** The page inverts: the record comes to the front and the derivation goes behind a click. The button — today "Full parsed record" — becomes "Score", and opens the tiles (K, E, K/E, Score), this battle's terms in the formula, the rank line, and the submitter picker with its **Change submitter** action. |
| Where does picking the submitter live? | **With the score.** Choosing which row is you is what decides K, E and N, so it belongs to the derivation, not to the transcription. That keeps the twin free of interactive marks, which matters because it already draws one marker for the card-grid highlight. |
| Which row owns a card grid? | **`"cards": "left" \| "right" \| null` on the row,** transcribed from the panel's own highlight. Replaces the positional "left grid belongs to the top block" rule as a *display* fact; the rule survives inside the projection so no score moves. |
| Wide panels beside the screenshot | **Stack for the three-region games only.** Attila and Warhammer put the screenshot above the twin so the three regions get full width; the other four keep image-left / twin-right. |

## Reaffirmed constraint

The project holds that the backend interprets nothing the model returns: `ocr.py`
coerces types, `derive.py` selects and sums, and a wrong number is fixed in
`prompts.py` so a bad read stays visible.

This design *strengthens* that rule rather than amending it. `stats_from_answer` today
silently discards any key outside `INT_FIELDS`, which is a quiet editorial decision
about what the model is allowed to have seen. Its replacement keeps everything.

## § 1 — The panel schemas

Three conventions repeat across all six, so one renderer core can be shared.

**`columns`** — every column the panel shows, in panel order, each carrying the header
verbatim in the screenshot's language and the field its values land in. That includes
the name column, whose `label` is the panel's own word for it — `General`, `Players`,
`Kommandant` — or null where the panel leaves it blank, as Rome and Medieval 2 do. A
column may declare a second value drawn bracketed inside the same cell.

**A grouping key** — every panel groups its rows somehow, and each schema names its
grouping after what that panel groups *by*.

**Rows with named fields**, not positional cells. The prompts already identify columns
by meaning; named fields are what the adapters project from.

### Medieval 2 — `blocks`, unlabelled

```jsonc
{ "title": "Battle Results", "verdict": "Clear Victory",
  "columns": [ {"label": null,             "field": "player"},
               {"label": "Men Deployed",   "field": "men_deployed"},
               {"label": "Men Lost",       "field": "men_lost"},
               {"label": "Men Remaining",  "field": "men_remaining"},
               {"label": "Enemies Killed", "field": "enemies_killed",
                "bracketed": "prisoners"} ],
  "blocks": [ {"rows": [{"player": "(Arm)_Starkill", "men_deployed": 1061,
                         "men_lost": 728, "men_remaining": 333,
                         "enemies_killed": 817, "prisoners": 174}, … ]},
              {"rows": [ … ]} ] }
```

The panel labels nothing: two groups of three rows split by a bare rule.

### Rome — `groups`, with real headings

```jsonc
{ "title": "Schlachtresultate", "verdict": "KLARE NIEDERLAGE",
  "columns": [ {"label": null,              "field": "player"},
               {"label": "Einges. Männer",  "field": "men_deployed"},
               {"label": "Besiegte Gegner", "field": "enemies_killed"},
               {"label": "Überlebende",     "field": "men_remaining"} ],
  "groups": [ {"heading": "Eure Armee",        "role": "own",
               "rows": [{"player": "(Arm)_Katragon", "men_deployed": 427,
                         "enemies_killed": 160, "men_remaining": 16}]},
              {"heading": "Gegnerische Armee", "role": "enemy", "rows": [ … ]} ] }
```

`role` is `own | allied | enemy`, from the heading's meaning as the current prompt
already reads it. `heading` is what the twin prints. Note the column order — deployed,
*killed*, remaining — which is not Medieval 2's, and is why `columns` cannot be shared.

### Shogun 2 — `blocks`, labelled in the margin

```jsonc
{ "verdict": "Niederlage", "duration": "00:16:58",
  "columns": [ {"label": "General",       "field": "player"},
               {"label": "Aufgestellt",    "field": "men_deployed"},
               {"label": "Verluste",       "field": "men_lost"},
               {"label": "Feinde getötet", "field": "enemies_killed"} ],
  "blocks": [ {"label": "Verlierer",
               "rows": [{"player": "(Arm)_HMS Artibella", "men_deployed": 3220,
                         "men_lost": 1534, "enemies_killed": 760}, … ]},
              {"label": "Sieger", "rows": [ … ]} ] }
```

### Napoleon — `teams`, from the gutter marker

```jsonc
{ "verdict": "Victory",
  "tabs": ["Battle Results", "Unit Statistics"], "active_tab": "Battle Results",
  "columns": [ {"label": "Players",      "field": "player"},
               {"label": "Deployed",     "field": "men_deployed"},
               {"label": "Losses",       "field": "men_lost"},
               {"label": "Enemy Killed", "field": "enemies_killed"},
               {"label": "Skill Rating", "field": "skill_rating",
                "bracketed": "rating_change"},
               {"label": "Achievements", "field": "achievements"} ],
  "teams": [ {"rows": [{"player": "(Arm)_Starkill", "men_deployed": 2204,
                        "men_lost": 1755, "enemies_killed": 2044,
                        "skill_rating": 26582, "rating_change": 384,
                        "achievements": null}, … ]},
             {"rows": [ … ]} ] }
```

Napoleon marks teams with an icon in the far-left gutter spanning that team's rows —
no rule and no heading — so `teams` is the grouping and the marker is what the twin
draws in the gutter. `rating_change` is a signed integer. `achievements` is carried
verbatim as a string or null; it is empty in every sample.

### Attila — `blocks` with a winner/loser mark, plus two card grids

```jsonc
{ "verdict": "Close Victory", "duration": "00:09:25",
  "left":  {"faction": "Himyar",    "grid": [[17,31,76,131,80,47,52,75], … ]},
  "right": {"faction": "Tanukhids", "grid": [ … ]},
  "columns": [ {"label": "General",   "field": "player"},
               {"label": "Deployed",  "field": "men_deployed"},
               {"label": "Losses",    "field": "men_lost"},
               {"label": "Remaining", "field": "men_remaining"} ],
  "blocks": [ {"mark": "victor",
               "rows": [{"player": "Zoroastrian King_(IM…", "cards": "left",
                         "men_deployed": 2040, "men_lost": 740,
                         "men_remaining": 1300},
                        {"player": "(Arm)_Katragon", "cards": null, … },
                        {"player": "Never lose",     "cards": null, … }]},
              {"mark": "defeated", "rows": [ … ]} ] }
```

### Warhammer 3 — the same skeleton, no verdict

```jsonc
{ "left":  {"faction": "Hochelfen",   "lord": "Imrik",
            "grid": [[42,0,3,3,63],[0,61,35,114,null]]},
  "right": {"faction": "Dunkelelfen", "lord": "Lokhir Teufelsherz",
            "grid": [[0,7,0,0,0],[50,53,14,26,10],[0,25,26,null,null]]},
  "columns": [ {"label": "Kommandant",  "field": "player"},
               {"label": "Aufgestellt", "field": "men_deployed"},
               {"label": "Verluste",    "field": "men_lost"},
               {"label": "Verbleibend", "field": "men_remaining"} ],
  "blocks": [ {"mark": "victor",
               "rows": [{"player": "(Arm)_Katragon", "cards": "left",
                         "men_deployed": 500, "men_lost": 356, "men_remaining": 144},
                        {"player": "(Arm)_Paul the Llama", "cards": null,
                         "men_deployed": 1004, "men_lost": 448,
                         "men_remaining": 556}]},
              {"mark": "defeated",
               "rows": [{"player": "(Arm)_SirPrize", "cards": "right", … },
                        {"player": "Eyjafjallajökull", "cards": null, … }]} ] }
```

Warhammer's panel carries no verdict text; winner and loser are the emblems above each
block, so `mark` is the only outcome the schema holds. `mark` is `victor | defeated |
null`, and null when the model cannot tell — the twin then draws no mark.

**The highlight.** Exactly one row per block is drawn differently from the others, and
that is the army whose card column is shown: Warhammer draws a coloured outline (cyan,
magenta or red — the colour is a UI theme, not a meaning), Attila fills the row pale
cream against the others' taupe. This is the only new thing the prompts have to learn
to see. Verified on `WH3_9` and `WH3_1` (2v2) and `ATW_0` (3v3). In every sample the
highlighted row is also the first row of its block, so the two rules cannot be told
apart from this sample set; the highlight is what the UI means, and first-row is a
coincidence not worth betting on.

**A ceiling this makes explicit:** a screenshot can never yield more than two players'
kills, whatever the player count. `ATW_0` has six players and draws twenty cards a
side — one full army each. The other four players' cards are not on screen.

## § 2 — Where each piece lives

```
/analyze → classify ─→ extract  ─→ coerce_panel ─→ rows_from_panel ─→ report_from_stats
                       prompts.py    ocr.py          derive.py           derive.py
                                        │                │                   │
                                     panel ──────────► stats ──────────► report fields
                                        └───────────── all three stored on the record
```

**`prompts.py`** — six panel prompts, each an evolution of the one already there rather
than a rewrite. Every existing verification checklist survives; what is added is the
verbatim column labels in panel order, the grouping key that panel uses, the panel
chrome, both card grids, and `cards` for the highlighted row.

**`ocr.py`** — `stats_from_answer` is replaced by a single generic `coerce_panel`, not
six. It walks whatever JSON came back, coerces the known numeric field names and grid
cells to int-or-null, and carries every string through verbatim. No game branches, no
selection, no correction, and — unlike today — no clipping of keys it does not
recognise.

**`db.py`** — one new nullable `panel` JSONB column, added through the existing
`ADD COLUMN IF NOT EXISTS` list in `init_db`. `stats` stays and keeps being written.
`to_dict` gains `panel`. `IDENTITY_COLUMNS` is deliberately **not** extended: two reads
of one screenshot may differ in a verbatim string while agreeing on every number, and
adding `panel` to the partition would stop deduplication firing on exactly the case it
exists for.

**`derive.py`** — gains `rows_from_panel(game, panel)`: six small adapters flattening a
panel into the row list `report_from_stats` already consumes, numbering groups 1, 2, 3
top to bottom, with Rome mapping own + allied → 1 and enemy → 2 as it does now.
`CARD_KILL_GAMES`, `card_grid_team` and `report_from_stats` are untouched.

The load-bearing property: **`stats` is a projection of `panel`, and the projection
reproduces today's numbers exactly.** Kills still come from the left grid, the
card-grid team still comes from the top block. This step adds the twin and moves no
score.

## § 3 — The renderers

A new `static/twin.js` holds one core and six layout descriptors. The core supplies the
primitives every panel needs: a header row built from `columns` in panel order with the
labels verbatim; a row line that composes bracketed cells (`817 (174)`, `26582 (+384)`);
a card grid that keeps empty slots holding their column so the rows below stay aligned;
and a framed block with an optional heading, margin label, gutter marker or
winner/loser mark.

The six panels fall into three archetypes.

**Three-region — Warhammer 3, Attila.** Grids flank the blocks, each under its faction
header, and the row that owns a grid carries the highlight the panel gives it:

```
┌───────────┬──────────────────────────┬────────────┐
│ Hochelfen │        ▣ victor          │ Dunkelelfen│
│   Imrik   │  Kommandant  Aufg  Verl  │   Lokhir   │
│ ┌──┬──┬──┐│ ▸(Arm)_Katragon 500  356 │ ┌──┬──┬──┐ │
│ │42│ 0│ 3││  (Arm)_Paul…   1004  448 │ │ 0│ 7│ 0│ │
│ ├──┼──┼──┤│        ▣ defeated        │ ├──┼──┼──┤ │
│ │ 0│61│35││ ▸(Arm)_SirPrize 904  641 │ │50│53│14│ │
│ └──┴──┴──┘│  Eyjafjallajökull 533 533│ └──┴──┴──┘ │
└───────────┴──────────────────────────┴────────────┘
```

Attila is the same skeleton with the verdict as the centre header and the clock at its
foot; Warhammer has no verdict, only the block marks. These two stack — screenshot
above, twin below — so the three regions get full width.

**Single frame, grouped rows — Rome, Medieval 2, Napoleon.** One frame, one column
header row, groups rendered the way that panel groups them: Rome under its verbatim
headings, Medieval 2 split by a bare rule with no labels at all, Napoleon with a gutter
marker spanning each team's rows and its two tabs above, the active one lit.

**Separately framed blocks — Shogun 2.** Verdict and clock in a header strip, then each
block in its own frame with its margin label.

**Where it renders.** The twin replaces the body of the "Last parse" panel and appears
as soon as `/analyze` answers — no click. The screenshot sits beside it for the four
single-frame games and above it for the two three-region games, which need the width.
The Stats, Report and new Panel JSON blocks become collapsed `<details>` below it.

What the twin never shows: K/E, the enemy-deployed list, the score, the `feeds`
underline, and the submitter picker. Those all move behind the **Score** button, which
reuses the existing modal — the same shell that holds the record today, holding the
derivation instead. Its contents are the four tiles, the formula with this battle's
terms substituted in, the rank line, and the compact table whose names are clickable,
with **Change submitter** below it. `PATCH /results/{id}` is unchanged.

## § 4 — Error handling

- **A panel with no rows** is an extraction failure: `ExtractionError`, 502, as today.
- **A panel shaped wrong for its game** — `groups` where `blocks` were asked for — is
  likewise an `ExtractionError`. `coerce_panel` cannot detect this, being deliberately
  game-agnostic; the adapter in `derive.py` is what knows the shape, so it raises
  `ValueError` and `parse_image` turns that into an `ExtractionError`, exactly as it
  already does for `report_from_stats` (`ocr.py:296-300`). A twin drawn from a misread
  structure is worse than a refused upload, because it looks right.
- **Missing chrome** — no verdict, no faction name, an unread column label — never
  fails a read. It renders blank. A twin with a blank header is still verifiable; a
  refused upload is not.
- **An unreadable numeric cell** stays null and renders as `—`. Gaps stay visible as
  gaps; that is the point of a verification surface, and it is what `coerce_panel`
  already guarantees by never turning null into 0.
- **`cards` absent, or naming a side with no grid**: the twin draws the grid unlinked
  rather than guessing. The projection into `stats` keeps the positional rule
  regardless, so a missing highlight costs a display link, never a number.
- **A legacy record** has `stats` and no `panel`. The panel branches once: twin when
  `panel` is present, today's generic table otherwise.

## § 5 — Testing

The project has no JavaScript test runner; `test_pages.py` verifies the frontend by
reading files as text. These follow that idiom.

1. **Projection fidelity** — `test_panel_projection.py`. For a hand-written panel
   fixture per game, `rows_from_panel` produces exactly the row list the current prompt
   shape produces, and `report_from_stats` over it yields identical report fields. This
   is the "no score moves" guarantee, and it is the test that must not be skipped.
2. **Coercion** — `test_panel_shape.py`, superseding `test_stats_shape.py`.
   `coerce_panel` carries strings verbatim, coerces numerics to int-or-null, never
   turns null into 0, and — unlike its predecessor — keeps keys it does not recognise.
3. **Adapters** — extending `test_derive.py`. Group numbering runs top to bottom;
   Rome maps own + allied to team 1; a heading with no rows under it emits nothing.
4. **Descriptor coverage** — extending `test_pages.py`. Every game in
   `EXTRACTION_PROMPTS` has a layout descriptor in `twin.js`, and every page that
   renders a twin loads it.

Fixtures are hand-written from the screenshots in `assets/test_data` rather than
recorded from the model: recording six would cost six extraction calls against a
borrowed API key (see `TODO.md`), and the numbers are already legible in the
screenshots.

## Rolling it out

Nothing here has to land in one commit. `panel` is nullable and the page branches on
its presence, so a game is done when its prompt, its adapter and its renderer exist —
and until then it keeps producing today's `stats` and today's generic table. Warhammer 3
and Attila are the natural first pair: they are the two whose transcription is currently
half-discarded, and they exercise the hardest parts of the design — two grids, the
highlight, and the three-region geometry.

## What this deliberately leaves for later

- Crediting each card grid to the player who earned it, so both identifiable players in
  a Warhammer or Attila screenshot can be scored. `cards` is stored for exactly this.
- Reworking `stats` from a projection into the thing derive actually reads.
- Per-player scores for every player in a table-kills panel, which needs no new
  extraction at all — Medieval 2, Rome, Shogun 2 and Napoleon already carry an
  `enemies_killed` column for every row.
- Persisting screenshots, without which none of the above can be verified after the
  session that uploaded them.
