# Panel Digital Twin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transcribe Warhammer 3 and Attila battle panels into structures shaped like those panels, and render the result inline beside the screenshot as a geometric twin, with the score moving behind a button.

**Architecture:** The model returns a per-game `panel` object mirroring its own screen. `ocr.py` coerces it generically without clipping any key. `derive.py` projects it into the existing flat `stats` structure, reproducing today's numbers exactly, so nothing downstream of `report_from_stats` changes. A new `static/twin.js` renders the panel's geometry inline on the upload page; the tiles, formula values, rank line and submitter picker move into the modal behind a `Score` button.

**Tech Stack:** Python 3.12+, FastAPI, SQLAlchemy 2, Postgres (JSONB), pytest, vanilla ES modules-free JS in `backend/app/static/`.

**Spec:** `docs/superpowers/specs/2026-08-26-panel-digital-twin-design.md`

## Global Constraints

- All commands run from `backend/`. Tests: `poetry run pytest`, configured by `[tool.pytest.ini_options]` with `pythonpath = ["."]` and `testpaths = ["tests"]`.
- **The backend never corrects a value.** `ocr.py` coerces types only; `derive.py` selects and sums only. A misread number stays visibly misread and the fix belongs in `prompts.py`.
- **No score may move.** The `stats` projection must reproduce today's numbers for every game. Task 3's fidelity test is the guarantee and must not be skipped.
- **Null is never 0.** An unreadable cell stays `None` through coercion, projection and rendering, where it shows as `—`.
- `panel` is nullable. Records written before this work keep `stats` and no `panel`, and the page must still render them through today's generic table.
- Scope is Warhammer 3 and Attila only. Medieval 2, Rome, Shogun 2 and Napoleon keep their current prompts, their current `stats`, and the legacy rendering path. They are a second plan.
- `IDENTITY_COLUMNS` in `db.py` is **not** extended with `panel`.

### Two names that differ from the spec

The spec calls the projection `rows_from_panel`. This plan defines two functions rather than one: `rows_from_panel(game, panel) -> list[dict]` for the per-game adapters, and `stats_from_panel(game, panel) -> dict` wrapping them with `outcome` and `duration`. Same design, sharper boundary.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `backend/app/ocr.py` | Modify. `coerce_panel` replaces `stats_from_answer` for the two card games; `extract_results` returns `panel`; `parse_image` projects it. |
| `backend/app/derive.py` | Modify. Gains `rows_from_panel`, `stats_from_panel`, `card_kills`. `report_from_stats`, `card_grid_team`, `CARD_KILL_GAMES` untouched. |
| `backend/app/db.py` | Modify. One nullable `panel` JSONB column; `to_dict` returns it. |
| `backend/app/prompts.py` | Modify. `PROMPT_WARHAMMER3` and `PROMPT_ATTILA` return panel schemas. |
| `backend/app/static/twin.js` | Create. Renderer core plus the three-region layout for the two card games. |
| `backend/app/static/index.html` | Modify. Twin inline beside the screenshot; score content moves into the modal. |
| `backend/app/static/app.js` | Modify. Render the twin on upload; the modal becomes the score view. |
| `backend/app/static/styles.css` | Modify. Twin geometry. |
| `backend/tests/test_panel_shape.py` | Create. Coercion. |
| `backend/tests/test_panel_projection.py` | Create. Projection fidelity for both games. |
| `backend/tests/test_pages.py` | Modify. Script count, twin.js presence, descriptor coverage. |

---

### Task 1: Generic panel coercion

**Files:**
- Modify: `backend/app/ocr.py:173-200` (`stats_from_answer` stays; `coerce_panel` is added beside it)
- Test: `backend/tests/test_panel_shape.py`

**Interfaces:**
- Consumes: `ExtractionError` from `app.ocr`
- Produces: `coerce_panel(answer: dict) -> dict`, `NUMERIC_FIELDS: frozenset[str]`

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_panel_shape.py`:

```python
"""Exercises the shaping of one transcribed panel, before anything is projected.

Types are the only thing coerce_panel is allowed to touch, and only for the fields
that hold counts. Every string the panel showed is carried through verbatim, and —
unlike the stats_from_answer it replaces — every key the model returned is kept.
"""

import pytest

from app.ocr import ExtractionError, coerce_panel


def panel(**extra):
    return {
        "left": {"faction": "Hochelfen", "lord": "Imrik",
                 "grid": [[42, 0, 3, 3, 63], [0, 61, 35, 114, None]]},
        "columns": [{"label": "Aufgestellt", "field": "men_deployed"}],
        "blocks": [
            {"mark": "victor",
             "rows": [{"player": "(Arm)_Katragon", "cards": "left",
                       "men_deployed": "500", "men_lost": 356,
                       "men_remaining": None}]},
        ],
        **extra,
    }


def test_counts_are_coerced_to_int_wherever_they_sit():
    row = coerce_panel(panel())["blocks"][0]["rows"][0]
    assert row["men_deployed"] == 500
    assert row["men_lost"] == 356


def test_an_unread_cell_stays_null_and_never_becomes_zero():
    row = coerce_panel(panel())["blocks"][0]["rows"][0]
    assert row["men_remaining"] is None


def test_an_empty_card_slot_stays_null_beside_a_genuine_zero():
    grid = coerce_panel(panel())["left"]["grid"]
    assert grid == [[42, 0, 3, 3, 63], [0, 61, 35, 114, None]]
    assert grid[1][4] is None and grid[0][1] == 0


def test_every_string_the_panel_showed_is_carried_through_verbatim():
    shaped = coerce_panel(panel())
    assert shaped["left"]["faction"] == "Hochelfen"
    assert shaped["left"]["lord"] == "Imrik"
    assert shaped["columns"][0]["label"] == "Aufgestellt"
    assert shaped["blocks"][0]["mark"] == "victor"
    assert shaped["blocks"][0]["rows"][0]["cards"] == "left"


def test_a_key_the_coercer_has_never_heard_of_is_kept():
    """The clipping stats_from_answer did was a quiet editorial decision."""
    shaped = coerce_panel(panel(duration="00:09:25", tabs=["Battle Results"]))
    assert shaped["duration"] == "00:09:25"
    assert shaped["tabs"] == ["Battle Results"]


def test_a_field_name_that_is_a_value_is_not_coerced():
    """"men_deployed" as a column's field name is text, not a count."""
    assert coerce_panel(panel())["columns"][0]["field"] == "men_deployed"


def test_an_answer_that_is_not_an_object_is_refused():
    with pytest.raises(ExtractionError):
        coerce_panel(["not", "a", "panel"])
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_panel_shape.py -v`
Expected: FAIL — `ImportError: cannot import name 'coerce_panel' from 'app.ocr'`

- [ ] **Step 3: Write the implementation**

In `backend/app/ocr.py`, add directly below `stats_from_answer`:

```python
# Every field name whose value is a count. Everything else a panel holds — column
# labels, group headings, faction and lord names, the verdict, the clock, which side
# a row's cards are on — is text, and text is carried through exactly as the panel
# wrote it.
NUMERIC_FIELDS = frozenset(
    {
        "men_deployed",
        "men_lost",
        "men_remaining",
        "enemies_killed",
        "prisoners",
        "skill_rating",
        "rating_change",
    }
)


def _coerce(value, key=None):
    """Walk one transcribed value, coercing counts and leaving everything else alone.

    The key travels down through lists so that a grid's rows of card kills are
    coerced by the name of the field holding them, not by their own position.
    """
    if isinstance(value, dict):
        return {name: _coerce(cell, name) for name, cell in value.items()}
    if isinstance(value, list):
        return [_coerce(item, key) for item in value]
    if key in NUMERIC_FIELDS or key == "grid":
        return None if value is None else int(value)
    return value


def coerce_panel(answer: dict) -> dict:
    """Shape one transcribed panel, coercing its counts to int or None.

    Only types are touched, and only for the fields that hold counts. A cell the model
    could not read stays null instead of becoming 0, so an unreadable value keeps
    looking unread.

    Unlike stats_from_answer, this keeps every key the model returned. Clipping the
    answer to a known field list was a quiet decision about what the model is allowed
    to have seen, and a twin cannot be drawn from an answer that has been trimmed.
    """
    if not isinstance(answer, dict):
        raise ExtractionError(f"Model response is not a panel object: {answer!r}")
    return _coerce(answer)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_panel_shape.py -v`
Expected: PASS, 7 tests

- [ ] **Step 5: Run the whole suite for regressions**

Run: `cd backend && poetry run pytest`
Expected: PASS (dedupe tests may report `skipped` with no database — that is fine)

- [ ] **Step 6: Commit**

```bash
git add backend/app/ocr.py backend/tests/test_panel_shape.py
git commit -m "Coerce a panel's counts without trimming what it holds"
```

---

### Task 2: The `panel` column

**Files:**
- Modify: `backend/app/db.py:28` (column), `db.py:38-68` (`to_dict`), `db.py:88-96` (`init_db`)
- Test: `backend/tests/test_panel_shape.py` (append)

**Interfaces:**
- Consumes: nothing from earlier tasks
- Produces: `AnalysisResult.panel: dict | None`; `to_dict()["panel"]`

- [ ] **Step 1: Write the failing test**

Append to `backend/tests/test_panel_shape.py`:

```python
from datetime import datetime, timezone

from app.db import IDENTITY_COLUMNS, AnalysisResult


def record(**overrides):
    fields = {
        "id": 1,
        "created_at": datetime(2026, 8, 26, tzinfo=timezone.utc),
        "player": "(Arm)_Katragon",
        "filename": "WH3_9.webp",
        "game": "Warhammer 3 Total War",
        "kill_values": [42, 0, 3],
        "kill_rows": [[42, 0, 3]],
        "enemy_deployed_values": [904, 533],
        "total_killed": 45,
        "total_deployed": 1437,
        "stats": {"outcome": None, "duration": None, "rows": []},
        "submitter_index": 0,
        "panel": None,
    }
    fields.update(overrides)
    return AnalysisResult(**fields)


def test_a_record_carries_its_panel_to_the_page():
    shaped = record(panel={"left": {"faction": "Hochelfen"}}).to_dict()
    assert shaped["panel"] == {"left": {"faction": "Hochelfen"}}


def test_a_record_written_before_the_twin_reports_no_panel():
    assert record().to_dict()["panel"] is None


def test_deduplication_does_not_partition_on_the_panel():
    """Two reads of one screenshot can differ in a verbatim string while agreeing on
    every number. Partitioning on panel would stop dedupe firing on exactly that."""
    assert "panel" not in IDENTITY_COLUMNS
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_panel_shape.py -k panel_or_dedup -v`
Then run the whole file: `cd backend && poetry run pytest tests/test_panel_shape.py -v`
Expected: FAIL — `TypeError: 'panel' is an invalid keyword argument for AnalysisResult`

- [ ] **Step 3: Write the implementation**

In `backend/app/db.py`, add the column immediately after `kill_rows` (line 28):

```python
    # The panel as the model transcribed it, shaped like the screen it came from, so
    # the page can draw a twin of that screen. Null for the games whose prompt does
    # not return one yet, and for rows written before it existed.
    panel: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
```

In `to_dict`, add `panel` beside `stats` at the top of the returned dict:

```python
        return {
            "panel": self.panel,
            "stats": self.stats,
```

In `init_db`, add to the column list:

```python
        for column in (
            "kill_rows JSONB",
            "stats JSONB",
            "submitter_index INTEGER",
            "panel JSONB",
        ):
```

Leave `IDENTITY_COLUMNS` exactly as it is.

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_panel_shape.py -v`
Expected: PASS, 10 tests

- [ ] **Step 5: Commit**

```bash
git add backend/app/db.py backend/tests/test_panel_shape.py
git commit -m "Keep the panel a screenshot was read as"
```

---

### Task 3: Projecting a panel into today's stats

**Files:**
- Modify: `backend/app/derive.py` (append after `card_grid_team`)
- Test: `backend/tests/test_panel_projection.py`

**Interfaces:**
- Consumes: `INT_FIELDS`, `CARD_KILL_GAMES`, `report_from_stats` from `app.derive`
- Produces:
  - `rows_from_panel(game: str, panel: dict) -> list[dict]`
  - `stats_from_panel(game: str, panel: dict) -> dict` returning `{"outcome", "duration", "rows"}`
  - `card_kills(panel: dict) -> tuple[list | None, list | None]` returning `(kill_rows, kill_values)`
  - All three raise `ValueError` on a panel shaped wrong for its game.

- [ ] **Step 1: Write the failing test**

Create `backend/tests/test_panel_projection.py`:

```python
"""The load-bearing test of the twin work: a panel projects to the stats the old
prompts produced, so adding the twin moves no score.

The fixtures are hand-written from assets/test_data rather than recorded from the
model — recording would spend extraction calls on a borrowed key, and the numbers are
legible in the screenshots. WH3_9's card digits are exact; ATW_0's are illustrative,
because the projection is what is being tested, not the reading.
"""

import pytest

from app.derive import card_kills, report_from_stats, rows_from_panel, stats_from_panel

WARHAMMER = "Warhammer 3 Total War"
ATTILA = "Attila Total War"

# WH3_9: a 2v2. Hochelfen/Imrik on the left, Dunkelelfen/Lokhir on the right, and one
# highlighted row per block — Katragon owns the left grid, SirPrize the right.
WH3_9 = {
    "left": {"faction": "Hochelfen", "lord": "Imrik",
             "grid": [[42, 0, 3, 3, 63], [0, 61, 35, 114, None]]},
    "right": {"faction": "Dunkelelfen", "lord": "Lokhir Teufelsherz",
              "grid": [[0, 7, 0, 0, 0], [50, 53, 14, 26, 10], [0, 25, 26, None, None]]},
    "columns": [
        {"label": "Kommandant", "field": "player"},
        {"label": "Aufgestellt", "field": "men_deployed"},
        {"label": "Verluste", "field": "men_lost"},
        {"label": "Verbleibend", "field": "men_remaining"},
    ],
    "blocks": [
        {"mark": "victor", "rows": [
            {"player": "(Arm)_Katragon", "cards": "left",
             "men_deployed": 500, "men_lost": 356, "men_remaining": 144},
            {"player": "(Arm)_Paul the Llama", "cards": None,
             "men_deployed": 1004, "men_lost": 448, "men_remaining": 556},
        ]},
        {"mark": "defeated", "rows": [
            {"player": "(Arm)_SirPrize", "cards": "right",
             "men_deployed": 904, "men_lost": 641, "men_remaining": 263},
            {"player": "Eyjafjallajökull", "cards": None,
             "men_deployed": 533, "men_lost": 533, "men_remaining": 0},
        ]},
    ],
}

# ATW_0: a 3v3, verdict and clock in the centre panel, faction names over the grids.
ATW_0 = {
    "verdict": "Close Victory",
    "duration": "00:09:25",
    "left": {"faction": "Himyar", "grid": [[17, 31, 76, 131], [63, 90, 50, None]]},
    "right": {"faction": "Tanukhids", "grid": [[129, 54, 0, 94], [61, 78, 16, None]]},
    "columns": [
        {"label": "General", "field": "player"},
        {"label": "Deployed", "field": "men_deployed"},
        {"label": "Losses", "field": "men_lost"},
        {"label": "Remaining", "field": "men_remaining"},
    ],
    "blocks": [
        {"mark": "victor", "rows": [
            {"player": "Zoroastrian King", "cards": "left",
             "men_deployed": 2040, "men_lost": 740, "men_remaining": 1300},
            {"player": "(Arm)_Katragon", "cards": None,
             "men_deployed": 1620, "men_lost": 391, "men_remaining": 1229},
            {"player": "Never lose", "cards": None,
             "men_deployed": 1998, "men_lost": 1492, "men_remaining": 506},
        ]},
        {"mark": "defeated", "rows": [
            {"player": "(Arm)_Persian Prince", "cards": "right",
             "men_deployed": 2040, "men_lost": 1820, "men_remaining": 220},
            {"player": "(Arm)_the_legionnair", "cards": None,
             "men_deployed": 1800, "men_lost": 1657, "men_remaining": 143},
            {"player": "jpb91698", "cards": None,
             "men_deployed": 1800, "men_lost": 1666, "men_remaining": 134},
        ]},
    ],
}


def test_blocks_are_numbered_top_to_bottom():
    rows = rows_from_panel(WARHAMMER, WH3_9)
    assert [row["team"] for row in rows] == [1, 1, 2, 2]


def test_every_row_of_every_block_survives_in_screen_order():
    rows = rows_from_panel(ATTILA, ATW_0)
    assert [row["player"] for row in rows] == [
        "Zoroastrian King", "(Arm)_Katragon", "Never lose",
        "(Arm)_Persian Prince", "(Arm)_the_legionnair", "jpb91698",
    ]


def test_a_column_the_panel_does_not_show_projects_as_null():
    """Neither panel has a kills column: their kills are on the unit cards."""
    row = rows_from_panel(WARHAMMER, WH3_9)[0]
    assert row["enemies_killed"] is None
    assert row["prisoners"] is None
    assert row["skill_rating"] is None


def test_the_panels_verdict_and_clock_reach_stats():
    stats = stats_from_panel(ATTILA, ATW_0)
    assert stats["outcome"] == "Close Victory"
    assert stats["duration"] == "00:09:25"


def test_a_panel_with_no_verdict_reports_none():
    """Warhammer's screen carries no verdict text; the block marks say who won."""
    stats = stats_from_panel(WARHAMMER, WH3_9)
    assert stats["outcome"] is None and stats["duration"] is None


def test_kills_still_come_from_the_left_grid():
    kill_rows, kill_values = card_kills(WH3_9)
    assert kill_rows == [[42, 0, 3, 3, 63], [0, 61, 35, 114, None]]
    assert kill_values == [42, 0, 3, 3, 63, 0, 61, 35, 114]
    assert sum(kill_values) == 321


def test_an_empty_card_slot_contributes_nothing_and_a_zero_contributes_zero():
    _, kill_values = card_kills(WH3_9)
    assert len(kill_values) == 9
    assert 0 in kill_values


def test_the_projected_report_is_the_one_todays_prompt_produces():
    """WH3_9 read the old way: kills are the left grid, enemies are the other block."""
    stats = stats_from_panel(WARHAMMER, WH3_9)
    kill_rows, kill_values = card_kills(WH3_9)
    report = report_from_stats(stats, 0, kill_values=kill_values, kill_rows=kill_rows)
    assert report["player"] == "(Arm)_Katragon"
    assert report["total_killed"] == 321
    assert report["enemy_deployed_values"] == [904, 533]
    assert report["total_deployed"] == 1437


def test_a_panel_with_no_blocks_is_refused():
    with pytest.raises(ValueError):
        rows_from_panel(WARHAMMER, {"left": {"grid": []}})


def test_a_block_with_no_rows_list_is_refused():
    with pytest.raises(ValueError):
        rows_from_panel(WARHAMMER, {"blocks": [{"mark": "victor"}]})


def test_a_panel_whose_blocks_hold_nothing_is_refused():
    with pytest.raises(ValueError):
        rows_from_panel(WARHAMMER, {"blocks": [{"rows": []}]})


def test_a_game_with_no_adapter_is_refused():
    with pytest.raises(ValueError):
        rows_from_panel("Medieval 2 Total War", WH3_9)


def test_a_panel_with_no_left_grid_yields_no_kills():
    kill_rows, kill_values = card_kills({"blocks": []})
    assert kill_rows is None and kill_values is None
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_panel_projection.py -v`
Expected: FAIL — `ImportError: cannot import name 'card_kills' from 'app.derive'`

- [ ] **Step 3: Write the implementation**

Append to `backend/app/derive.py`, after `card_grid_team`:

```python
def _stats_row(team: int, row: dict) -> dict:
    """One panel row as the flat stats row derive already reads.

    Seeded so that team and player lead, matching the screenshot's own order. A column
    the panel does not show is absent from the row and lands here as None — never 0.
    """
    if not isinstance(row, dict):
        raise ValueError(f"block row is not an object: {row!r}")
    cells = {"team": team, "player": str(row.get("player") or "")}
    for field in INT_FIELDS:
        cells[field] = row.get(field)
    cells["team"] = team
    return cells


def _rows_from_blocks(panel: dict) -> list[dict]:
    """Flatten a panel whose rows are grouped into stacked blocks.

    Blocks are numbered 1, 2, 3 strictly top to bottom, which is the same numbering
    the prompts used to emit themselves.
    """
    blocks = panel.get("blocks") if isinstance(panel, dict) else None
    if not isinstance(blocks, list) or not blocks:
        raise ValueError("panel holds no blocks to project")
    rows = []
    for team, block in enumerate(blocks, start=1):
        block_rows = block.get("rows") if isinstance(block, dict) else None
        if not isinstance(block_rows, list):
            raise ValueError(f"block {team} holds no rows list")
        rows.extend(_stats_row(team, row) for row in block_rows)
    if not rows:
        raise ValueError("panel holds no rows to project")
    return rows


# One adapter per game, because a panel's shape is that panel's own. The two here
# stack their rows in blocks; the games whose panels group differently join this map
# with their own adapters.
_ADAPTERS = {
    "Warhammer 3 Total War": _rows_from_blocks,
    "Attila Total War": _rows_from_blocks,
}


def rows_from_panel(game: str, panel: dict) -> list[dict]:
    """Project one transcribed panel into the flat row list report_from_stats reads.

    Selects and renumbers; it never corrects. Raises ValueError when the panel is
    shaped wrong for its game, which parse_image turns into an ExtractionError: a twin
    drawn from a misread structure is worse than a refused upload, because it looks
    right.
    """
    adapter = _ADAPTERS.get(game)
    if adapter is None:
        raise ValueError(f"no panel adapter for {game!r}")
    return adapter(panel)


def stats_from_panel(game: str, panel: dict) -> dict:
    """The whole stats structure, projected from a panel.

    outcome and duration are whatever the panel carries. Warhammer's screen has no
    verdict text at all — its block marks say who won — so its outcome is None.
    """
    outcome = panel.get("verdict")
    duration = panel.get("duration")
    return {
        "outcome": None if outcome is None else str(outcome),
        "duration": None if duration is None else str(duration),
        "rows": rows_from_panel(game, panel),
    }


def card_kills(panel: dict) -> tuple[list | None, list | None]:
    """The kills a card-grid panel credits, as the grid and as a flat list.

    Still the LEFT grid, still the whole of it — the same numbers today's prompt
    produces. The panel now also holds the right grid, and says on each row which side
    that row's cards are on, but nothing reads either yet: crediting a grid to the
    player who earned it is the step after this one.
    """
    grid = (panel.get("left") or {}).get("grid") if isinstance(panel, dict) else None
    if not isinstance(grid, list) or not grid:
        return None, None
    return grid, [cell for row in grid for cell in row if cell is not None]
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_panel_projection.py -v`
Expected: PASS, 13 tests

- [ ] **Step 5: Run the whole suite for regressions**

Run: `cd backend && poetry run pytest`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/derive.py backend/tests/test_panel_projection.py
git commit -m "Project a panel into the stats the old prompts produced"
```

---

### Task 4: The Warhammer 3 panel prompt

**Files:**
- Modify: `backend/app/prompts.py:108-218` (`PROMPT_WARHAMMER3`)
- Test: `backend/tests/test_pages.py` (append a prompt-content test)

**Interfaces:**
- Consumes: nothing
- Produces: `PROMPT_WARHAMMER3` returning `{left, right, columns, blocks}` instead of `{left_rows, right_rows, rows}`

Keep every existing instruction about *reading* — the card-banner rules, the digit-shape warnings, the "do not use tooltips" list, the language-independence rule. What changes is the shape it returns and one new thing to see.

- [ ] **Step 1: Write the failing test**

Append to `backend/tests/test_pages.py`:

```python
from app.prompts import PROMPT_ATTILA, PROMPT_WARHAMMER3

# The two prompts that return a panel rather than a flat table. Each key here is one
# the projection in derive.py or the renderer in twin.js goes looking for, so a prompt
# that stops asking for one breaks a twin with no error anywhere.
PANEL_KEYS = ('"left"', '"right"', '"columns"', '"blocks"', '"cards"', '"mark"')


@pytest.mark.parametrize("prompt", [PROMPT_WARHAMMER3, PROMPT_ATTILA])
@pytest.mark.parametrize("key", PANEL_KEYS)
def test_a_panel_prompt_asks_for_every_key_its_twin_reads(prompt, key):
    assert key in prompt


@pytest.mark.parametrize("prompt", [PROMPT_WARHAMMER3, PROMPT_ATTILA])
def test_a_panel_prompt_no_longer_returns_the_flat_table(prompt):
    assert "left_rows" not in prompt and "right_rows" not in prompt
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_pages.py -k panel -v`
Expected: FAIL — `"left"` is absent and `left_rows` is present

- [ ] **Step 3: Write the implementation**

In `backend/app/prompts.py`, replace the schema block of `PROMPT_WARHAMMER3` with:

```
Return ONLY JSON matching this schema:

{
  "left":  {"faction": "Hochelfen",   "lord": "Imrik",
            "grid": [[42, 0, 3, 3, 63], [0, 61, 35, 114, null]]},
  "right": {"faction": "Dunkelelfen", "lord": "Lokhir Teufelsherz",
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
```

Rename TASK 1's targets: the LEFT column's kills go to `"left"."grid"` and the RIGHT column's to `"right"."grid"`, keeping every existing rule about rows of up to 5 slots, nulls after the last card, and reading the glyph rather than defaulting to 0. Add above them:

```
Above each column is that army's FACTION name, and below it the LORD's name. Report
them as "faction" and "lord", verbatim. If either is not legible, report null for it
rather than guessing.
```

Add to TASK 2, after the block-numbering rules:

```
- "columns": the block's own header row, left to right, exactly as many entries as the
  header shows and in the header's order. "label" is the header word VERBATIM in the
  screenshot's language — "Kommandant", "Aufgestellt", "Verluste", "Verbleibend" in
  German, "Lord", "Deployed", "Losses", "Remaining" in English. "field" says which
  value that column holds: "player", "men_deployed", "men_lost" or "men_remaining".
  Report the name column too, as {"label": <the header word>, "field": "player"};
  where the panel leaves that header blank, report "label": null;

- "mark": which emblem sits above the block. A laurel wreath around an axe marks the
  VICTOR; a torn, bloodied banner marks the DEFEATED. Report "victor" or "defeated",
  or null if you cannot tell the two apart. This panel carries no verdict TEXT — the
  emblems are the whole outcome, so do not invent a verdict string;

- "cards": which side's unit cards are that row's. Exactly ONE row in each block is
  drawn differently from the rows around it — a coloured outline is drawn around it
  while its neighbours have only a fill. The colour varies (cyan, magenta, red); it is
  a UI theme, not a meaning, so identify the row by the OUTLINE, not the colour. That
  outlined row is the army whose unit cards fill one of the side columns: report
  "left" for the row in the top block and "right" for the row in the bottom block.
  Every other row gets null. A block where one row holds every commander — a
  one-against-one battle — still has that row outlined, and it still gets "left" or
  "right". If no row in a block is outlined, give every row in it null rather than
  guessing which one it would be.
```

Replace the FINAL VERIFICATION list's items 1, 2, 3 and 6 with the same statements phrased against `"left"."grid"` and `"right"."grid"`, and append:

```
13. "columns" holds one entry per column the block's header shows, in header order,
    including the name column, with every label verbatim in the screenshot's language.
14. Exactly one row per block carries a "cards" value, or none at all if no row in that
    block is outlined. Two rows in one block may never both carry one.
15. "mark" is "victor", "defeated" or null, and no verdict string is invented.
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_pages.py -k panel -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/prompts.py backend/tests/test_pages.py
git commit -m "Read Warhammer's panel as the panel it is"
```

---

### Task 5: The Attila panel prompt

**Files:**
- Modify: `backend/app/prompts.py:576-720` (`PROMPT_ATTILA`)
- Test: covered by Task 4's parametrised tests, which already include `PROMPT_ATTILA`

**Interfaces:**
- Consumes: nothing
- Produces: `PROMPT_ATTILA` returning `{verdict, duration, left, right, columns, blocks}`

- [ ] **Step 1: Run the existing test to verify it fails for Attila**

Run: `cd backend && poetry run pytest tests/test_pages.py -k "panel and ATTILA" -v`
Run without the filter if the id does not match: `cd backend && poetry run pytest tests/test_pages.py -k panel -v`
Expected: FAIL for the `PROMPT_ATTILA` parameters — `"left"` absent, `left_rows` present

- [ ] **Step 2: Write the implementation**

In `backend/app/prompts.py`, replace the schema block of `PROMPT_ATTILA` with:

```
Return ONLY JSON matching this schema:

{
  "verdict": "Close Victory",
  "duration": "00:09:25",
  "left":  {"faction": "Himyar",    "grid": [[17, 31, 76, 131, 80, 47, 52, 75]]},
  "right": {"faction": "Tanukhids", "grid": [[129, 54, 0, 94, 22, 6, 24, 0]]},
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
```

Rename the card-grid targets to `"left"."grid"` and `"right"."grid"`, keeping every existing rule — including that a card row holds up to EIGHT slots, which is Attila's width and not Warhammer's five. Add:

```
Each side panel carries its army's FACTION name as its own header, above the cards.
Report it as "faction", verbatim. Report null if it is not legible.

The centre panel's header is the battle's VERDICT — "Close Victory", "Knapper Sieg" —
and a "battle duration" line sits at its foot. Report them as "verdict" and "duration",
each verbatim, and null where absent. The clock is a reading, not a count of seconds.
```

Add to the centre-panel task, after the block-numbering rules:

```
- "columns": the block's own header row, left to right, exactly as many entries as the
  header shows and in the header's order. "label" is the header word VERBATIM in the
  screenshot's language — "General", "Deployed", "Losses", "Remaining" in English, and
  their equivalents in any other. "field" says which value that column holds:
  "player", "men_deployed", "men_lost" or "men_remaining". Report the name column too,
  as {"label": <the header word>, "field": "player"}; where the panel leaves that
  header blank, report "label": null;
```

and:

```
- "mark": which round emblem sits above the block, marking that team the VICTOR or the
  DEFEATED. Report "victor" or "defeated", or null if you cannot tell;

- "cards": which side's unit cards are that row's. Exactly ONE row in each block is
  drawn differently from the rows around it: its row is filled PALE CREAM while its
  neighbours are a darker taupe. That paler row is the army whose unit cards fill one
  of the side panels — report "left" for the row in the top block and "right" for the
  row in the bottom block. Every other row gets null. A block holding a single row
  still has that row filled paler, and it still gets "left" or "right". If no row in a
  block is paler than the rest, give every row in it null rather than guessing.
```

Keep the existing statement that this table has no kills, prisoners or rating column,
and append to the FINAL VERIFICATION list:

```
13. "columns" holds one entry per column the block's header shows, in header order,
    including the name column, with every label verbatim in the screenshot's language.
14. Exactly one row per block carries a "cards" value, or none at all if no row in that
    block is filled paler than its neighbours. Two rows in one block may never both
    carry one.
15. "mark" is "victor", "defeated" or null.
16. "verdict" is the centre panel's header text verbatim, and "duration" the clock
    reading at its foot. Neither is invented when absent.
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_pages.py -k panel -v`
Expected: PASS, all parameters for both prompts

- [ ] **Step 4: Run the whole suite**

Run: `cd backend && poetry run pytest`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/prompts.py
git commit -m "Read Attila's three panels as three panels"
```

---

### Task 6: Wiring the panel through the read

**Files:**
- Modify: `backend/app/ocr.py:203-325` (`extract_results`, `parse_image`)
- Modify: `backend/app/main.py:85-101` (`/analyze` record construction)
- Test: `backend/tests/test_panel_projection.py` (append)

**Interfaces:**
- Consumes: `coerce_panel` (Task 1), `AnalysisResult.panel` (Task 2), `stats_from_panel` and `card_kills` (Task 3)
- Produces: `parse_image` returns a dict gaining `"panel"`; `PANEL_GAMES: frozenset[str]` in `app.prompts`

- [ ] **Step 1: Write the failing test**

Append to `backend/tests/test_panel_projection.py`:

```python
from app.ocr import ExtractionError, panel_result
from app.prompts import PANEL_GAMES


def test_the_two_card_games_are_the_ones_read_as_panels():
    assert PANEL_GAMES == {WARHAMMER, ATTILA}


def test_a_panel_read_carries_the_panel_the_stats_and_the_report():
    result = panel_result(WARHAMMER, WH3_9)
    assert result["panel"] == WH3_9
    assert result["submitter_index"] == 0
    assert result["stats"]["rows"][0]["player"] == "(Arm)_Katragon"
    assert result["total_killed"] == 321
    assert result["total_deployed"] == 1437


def test_a_panel_shaped_wrong_for_its_game_is_an_extraction_failure():
    """A twin drawn from a misread structure is worse than a refused upload."""
    with pytest.raises(ExtractionError):
        panel_result(WARHAMMER, {"rows": [{"player": "nobody"}]})
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_panel_projection.py -v`
Expected: FAIL — `ImportError: cannot import name 'panel_result' from 'app.ocr'`

- [ ] **Step 3: Write the implementation**

In `backend/app/prompts.py`, beside `STATS_GAMES`:

```python
# Games whose prompt returns a panel shaped like its own screen, rather than a flat
# table. The rest still return a table and still render through the old path.
PANEL_GAMES = frozenset({"Warhammer 3 Total War", "Attila Total War"})
```

In `backend/app/ocr.py`, import `PANEL_GAMES` alongside `STATS_GAMES`, and add:

```python
def panel_result(game: str, panel: dict) -> dict:
    """Everything a record needs, from one transcribed panel.

    The panel is kept as it came. stats is projected out of it and the report selected
    out of stats, so the three can never disagree about a number.
    """
    try:
        stats = derive.stats_from_panel(game, panel)
        kill_rows, kill_values = derive.card_kills(panel)
        report = derive.report_from_stats(
            stats, 0, kill_values=kill_values, kill_rows=kill_rows
        )
    except ValueError as exc:
        # A panel that cannot be projected is an extraction failure, not a server fault.
        raise ExtractionError(f"Could not read the panel: {exc}") from exc
    return {"panel": panel, "stats": stats, "submitter_index": 0, **report}
```

In `extract_results`, ahead of the `STATS_GAMES` branch:

```python
    if game in PANEL_GAMES:
        return {"panel": coerce_panel(answer)}
```

In `parse_image`, ahead of the `stats is not None` branch:

```python
    panel = extracted.get("panel")
    if panel is not None:
        return {"game": game, **panel_result(game, panel)}
```

and add `"panel": None` to both of the dicts `parse_image` already returns, so every
caller sees the same keys.

In `backend/app/main.py`, add to the `AnalysisResult(...)` construction in `/analyze`:

```python
        panel=result["panel"],
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_panel_projection.py -v`
Expected: PASS, 16 tests

- [ ] **Step 5: Run the whole suite**

Run: `cd backend && poetry run pytest`
Expected: PASS

- [ ] **Step 6: Read one real screenshot end to end**

With `MISTRAL_API_KEY` and `DATABASE_URL` set, and `docker compose up -d` running:

```bash
cd backend && poetry run uvicorn app.main:app --port 8001 &
curl -s -F file=@../assets/test_data/WH3_9.webp http://localhost:8001/analyze | python3 -m json.tool | head -40
```

Expected: a `panel` object with `left`, `right`, `columns` and two `blocks`; `report.total_killed` near 321; `report.total_deployed` 1437. Note any digit the model got wrong — that is a `prompts.py` fix, not a code fix, and it does not block this task.

- [ ] **Step 7: Commit**

```bash
git add backend/app/ocr.py backend/app/prompts.py backend/app/main.py backend/tests/test_panel_projection.py
git commit -m "Store the panel a card-grid screenshot was read as"
```

---

### Task 7: The twin renderer

**Files:**
- Create: `backend/app/static/twin.js`
- Modify: `backend/app/static/styles.css` (append a twin section)
- Test: `backend/tests/test_pages.py` (append)

**Interfaces:**
- Consumes: `el` and `fmtInt` from `common.js`, already loaded first on every page
- Produces: globals `TWIN_LAYOUTS`, `twinSupports(game) -> bool`, `renderTwin(game, panel, mount) -> void`

- [ ] **Step 1: Write the failing test**

Append to `backend/tests/test_pages.py`:

```python
from app.prompts import PANEL_GAMES


def test_the_upload_page_loads_the_twin_renderer():
    page = (STATIC_DIR / "index.html").read_text()
    assert "/static/twin.js" in page
    # common.js still goes first: twin.js calls el() and fmtInt() the moment it runs.
    assert page.index("/static/common.js") < page.index("/static/twin.js")


@pytest.mark.parametrize("game", sorted(PANEL_GAMES))
def test_every_game_read_as_a_panel_has_a_layout_to_draw_it(game):
    """A prompt that returns a panel with no descriptor renders nothing, silently."""
    assert f"'{game}'" in (STATIC_DIR / "twin.js").read_text()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_pages.py -k twin -v`
Expected: FAIL — `FileNotFoundError: .../static/twin.js`

- [ ] **Step 3: Write the implementation**

Create `backend/app/static/twin.js`:

```js
// A twin of the panel the screenshot came from.
//
// Nothing here derives anything. It draws the numbers the reader transcribed in the
// arrangement the game drew them in — same regions, same grouping, same column order,
// same cell composition — so a number can be checked against the screenshot by its
// position rather than by counting columns in your head.

// Geometry per game. Three-region panels put a card grid either side of the blocks.
const TWIN_LAYOUTS = {
  'Warhammer 3 Total War': { regions: 'three', lord: true, verdict: false },
  'Attila Total War': { regions: 'three', lord: false, verdict: true },
};

function twinSupports(game) {
  return Object.prototype.hasOwnProperty.call(TWIN_LAYOUTS, game);
}

// A cell as the panel composes it: one value, or two with the second in brackets.
function twinCell(row, column) {
  const value = fmtInt(row[column.field]);
  if (!column.bracketed) return value;
  const second = row[column.bracketed];
  return second === null || second === undefined ? value : `${value} (${second})`;
}

// The block's own header row, in the panel's order and the panel's words. A blank
// header stays blank: Rome and Medieval 2 label their name column with nothing.
function twinHeader(columns) {
  const head = el('div', 'twin-head');
  columns.forEach((column) => {
    const cell = el('span', column.field === 'player' ? 'twin-name' : 'twin-num');
    cell.textContent = column.label === null || column.label === undefined
      ? '' : column.label;
    head.appendChild(cell);
  });
  return head;
}

// One row. The row whose unit cards are shown carries the mark the panel gives it.
function twinRow(row, columns) {
  const line = el('div', `twin-row${row.cards ? ' twin-shown' : ''}`);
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
        : el('span', 'twin-slot', slot.toLocaleString()));
    });
  });
  return box;
}

// One side panel: the faction over its lord over its cards.
function twinSide(side, layout, className) {
  const box = el('div', `twin-side ${className}`);
  box.appendChild(el('div', 'twin-faction', side && side.faction ? side.faction : '—'));
  if (layout.lord) {
    box.appendChild(el('div', 'twin-lord', side && side.lord ? side.lord : '—'));
  }
  if (side && Array.isArray(side.grid) && side.grid.length) {
    box.appendChild(twinGrid(side.grid));
  }
  return box;
}

const MARKS = { victor: '◈ victor', defeated: '◇ defeated' };

function twinBlock(block, columns) {
  const box = el('div', 'twin-block');
  if (block.mark) box.appendChild(el('div', 'twin-mark', MARKS[block.mark] || block.mark));
  box.appendChild(twinHeader(columns));
  (block.rows || []).forEach((row) => box.appendChild(twinRow(row, columns)));
  return box;
}

// Attila heads its centre panel with the verdict and foots it with the clock;
// Warhammer has neither, and says who won with the block marks alone.
function twinCentre(panel, layout) {
  const centre = el('div', 'twin-centre');
  if (layout.verdict && panel.verdict) {
    centre.appendChild(el('div', 'twin-verdict', panel.verdict));
  }
  const columns = Array.isArray(panel.columns) ? panel.columns : [];
  centre.style.setProperty('--cols', columns.length);
  (panel.blocks || []).forEach((block) => centre.appendChild(twinBlock(block, columns)));
  if (layout.verdict && panel.duration) {
    centre.appendChild(el('div', 'twin-duration', panel.duration));
  }
  return centre;
}

function renderTwin(game, panel, mount) {
  mount.innerHTML = '';
  const layout = TWIN_LAYOUTS[game];
  if (!layout || !panel) return;
  const box = el('div', 'twin twin-three');
  box.appendChild(twinSide(panel.left, layout, 'twin-left'));
  box.appendChild(twinCentre(panel, layout));
  box.appendChild(twinSide(panel.right, layout, 'twin-right'));
  mount.appendChild(box);
}
```

Append to `backend/app/static/styles.css`:

```css
/* ── The twin ────────────────────────────────────────────────────────────────
   Geometry, not skin: the panel's arrangement in Armata's own type and colour. */
.twin-three { display: grid; grid-template-columns: auto 1fr auto; gap: 14px;
  align-items: start; }
.twin-side { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.twin-faction { font: 600 12px/1.2 'Barlow Condensed', sans-serif;
  letter-spacing: .06em; text-transform: uppercase; opacity: .85; }
.twin-lord { font: 400 11px/1.2 'Barlow Condensed', sans-serif; opacity: .6; }
.twin-grid { display: grid; grid-template-columns: repeat(var(--cols, 5), 1fr);
  gap: 2px; }
.twin-slot { font: 400 11px/1.6 'JetBrains Mono', monospace; text-align: right;
  padding: 0 4px; background: rgba(255,255,255,.04); border-radius: 2px; }
.twin-empty { background: none; }
.twin-block { margin-bottom: 10px; }
.twin-mark { font: 600 11px/1.4 'Barlow Condensed', sans-serif;
  letter-spacing: .08em; text-transform: uppercase; opacity: .7; }
.twin-head, .twin-row { display: grid;
  grid-template-columns: minmax(0, 1fr) repeat(calc(var(--cols, 4) - 1), auto);
  gap: 10px; align-items: baseline; }
.twin-head { font: 600 11px/1.6 'Barlow Condensed', sans-serif;
  letter-spacing: .06em; opacity: .6; }
.twin-row { font: 400 12px/1.7 'JetBrains Mono', monospace; }
.twin-shown { outline: 1px solid rgba(120, 200, 255, .55); outline-offset: 1px; }
.twin-name { min-width: 0; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; }
.twin-num { text-align: right; font-variant-numeric: tabular-nums; }
.twin-verdict { font: 600 14px/1.3 'Barlow Condensed', sans-serif;
  letter-spacing: .08em; text-transform: uppercase; margin-bottom: 8px; }
.twin-duration { font: 400 11px/1.4 'JetBrains Mono', monospace; opacity: .6; }
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_pages.py -k twin -v`
Expected: the descriptor tests PASS; `test_the_upload_page_loads_the_twin_renderer` still FAILS — `index.html` gets its script tag in Task 8

- [ ] **Step 5: Commit**

```bash
git add backend/app/static/twin.js backend/app/static/styles.css backend/tests/test_pages.py
git commit -m "Draw a panel in the shape the panel had"
```

---

### Task 8: Record to the front, score behind a button

**Files:**
- Modify: `backend/app/static/index.html:110-160` (the "Last parse" panel and the modal)
- Modify: `backend/app/static/app.js:280-300` and `:401-432` (`showResult`, `fillModal`)
- Modify: `backend/tests/test_pages.py:44-50` (`test_every_page_loads_the_shared_reckoning_first`)

**Interfaces:**
- Consumes: `renderTwin`, `twinSupports` (Task 7); `panel` on the `/analyze` envelope (Task 2)
- Produces: nothing later tasks rely on

- [ ] **Step 1: Fix the script-count test, which this task is about to break**

In `backend/tests/test_pages.py`, replace the assertion in
`test_every_page_loads_the_shared_reckoning_first`:

```python
    # The upload page also loads the twin renderer; the other two do not draw one.
    expected = 3 if filename == "index.html" else 2
    assert page.count("<script src=") == expected
```

- [ ] **Step 2: Run the tests to see the current state**

Run: `cd backend && poetry run pytest tests/test_pages.py -v`
Expected: `test_every_page_loads_the_shared_reckoning_first[index.html]` FAILS (2 ≠ 3),
`test_the_upload_page_loads_the_twin_renderer` FAILS

- [ ] **Step 3: Move the record to the front in `index.html`**

Load the renderer, after `common.js` and before `app.js`:

```html
<script src="/static/common.js" defer></script>
<script src="/static/twin.js" defer></script>
<script src="/static/app.js" defer></script>
```

Replace the contents of `.parse-body` with the screenshot and the twin's mount:

```html
            <div class="parse-body">
              <a id="thumb" class="empty" href="#" aria-label="Expand the submitted screenshot"><img alt="Submitted battle screenshot"></a>
              <div class="parse-data">
                <div id="twin" class="twin-mount"></div>
                <div id="legacy-table" class="card-table" hidden>
                  <div class="ch r-card">
                    <span></span><span>Player</span><span>Team</span><span>Deployed</span><span>Lost</span><span>Kills</span>
                  </div>
                  <div id="card-rows"></div>
                </div>
                <div class="record-actions">
                  <details id="panel-json-block" hidden>
                    <summary>Panel JSON</summary><pre id="panel-json"></pre>
                  </details>
                  <details id="stats-json-block" hidden>
                    <summary>Stats JSON</summary><pre id="stats-json"></pre>
                  </details>
                  <details><summary>Report JSON</summary><pre id="report-json"></pre></details>
                  <button type="button" class="gtab" id="inspect" disabled>Score</button>
                </div>
              </div>
            </div>
```

Move the four tiles, the formula values, the rank line, the picker table and
**Change submitter** into `.modal-data`, replacing its Battle table, Kills and
Enemies deployed groups:

```html
    <div class="modal-data">
      <div class="group-head" style="margin-bottom:14px">
        <span class="hd" id="modal-game"></span>
        <span class="meta" id="meta-outcome"></span>
      </div>
      <div class="tiles four">
        <div class="tile"><div class="kl">Enemies slain</div><div class="kv" id="stat-killed">—</div></div>
        <div class="tile"><div class="kl">Enemies deployed</div><div class="kv" id="stat-deployed">—</div></div>
        <div class="tile"><div class="kl">K / E</div><div class="kv" id="stat-ke">—</div></div>
        <div class="tile hot"><div class="kl">Score</div><div class="kv" id="stat-score">—</div></div>
      </div>
      <div class="mi formula-values">
        <span id="formula-terms"></span><span id="formula-score"></span>
      </div>
      <div class="group">
        <div class="group-head"><span class="hd">Whose battle is this?</span></div>
        <div class="card-table">
          <div class="ch r-card">
            <span></span><span>Player</span><span>Team</span><span>Deployed</span><span>Lost</span><span>Kills</span>
          </div>
          <div id="picker-rows"></div>
        </div>
        <div class="card-actions">
          <button type="button" class="gtab" id="change-submitter" disabled>Change submitter</button>
          <span class="submitter-status" id="submitter-status" role="status"></span>
          <span class="mi" id="rank-line">no battle to rank yet</span>
        </div>
      </div>
    </div>
```

Delete the `.modal-image` block: the screenshot is already on the page beside the
twin, and the score does not need it.

- [ ] **Step 4: Point `app.js` at the new arrangement**

There are now **two** places a row table can be drawn — the legacy record table and
the modal's picker — so `renderCardRows` takes its mount rather than closing over one.
Replace the `cardRows` handle at the top of `app.js` with:

```js
const twinMount = document.getElementById('twin');
const legacyTable = document.getElementById('legacy-table');
const legacyRows = document.getElementById('card-rows');
const pickerRows = document.getElementById('picker-rows');
```

Change `renderCardRows(envelope)` to `renderCardRows(envelope, target)`, and inside it
replace every `cardRows.innerHTML` with `target.innerHTML` and every
`cardRows.appendChild` with `target.appendChild`. Its one existing caller inside
`pick()` becomes `renderCardRows(current, pickerRows)` — picking happens in the modal
now, so it redraws the picker.

Delete `modalImageBox` and `modalImg`, the two listeners that used them
(`app.js:53-56`), and the `modalImg.src` line inside `upload`. Give the thumbnail a
plain `target="_blank"` in `index.html` instead of a click handler, so the screenshot
still enlarges in a tab; delete the `thumb` click listener.

The inspect button now reads `Score`; `inspectBtn.disabled` stays driven exactly as it
is today.

Add, beside `renderCardRows`:

```js
// The record, drawn as the panel it came from — or, for a record read before the twin
// existed, the generic table it was always drawn as.
function renderRecord(envelope) {
  const panel = envelope.panel;
  const game = envelope.report.game;
  const drawable = panel && twinSupports(game);
  twinMount.hidden = !drawable;
  legacyTable.hidden = Boolean(drawable);
  if (drawable) renderTwin(game, panel, twinMount);
  else renderCardRows(envelope, legacyRows);

  const panelBlock = document.getElementById('panel-json-block');
  panelBlock.hidden = !panel;
  if (panel) document.getElementById('panel-json').innerHTML = colorizeJson(panel);

  // The JSON blocks moved out of the modal with the record, so the record fills them.
  const statsBlock = document.getElementById('stats-json-block');
  statsBlock.hidden = !envelope.stats;
  if (envelope.stats) {
    document.getElementById('stats-json').innerHTML = colorizeJson(envelope.stats);
  }
  document.getElementById('report-json').innerHTML = colorizeJson(envelope.report);
}
```

Replace `fillModal` entirely. The Battle table, the two chip groups and the JSON
blocks have all left the modal, so what remains is the heading and the picker:

```js
// The modal is the derivation now: the tiles and terms renderTiles wrote, the rank
// renderRank wrote, and the question those two depend on — which row is you.
function fillModal(envelope) {
  const stats = envelope.stats;
  document.getElementById('modal-game').textContent = envelope.report.game;
  document.getElementById('meta-outcome').textContent =
    [stats && stats.outcome, stats && stats.duration].filter(Boolean).join(' · ');
  renderCardRows(envelope, pickerRows);
}
```

Delete `renderStatsTable`, `renderChips`, `chip` and `STAT_COLUMNS`/`presentColumns`
along with it — nothing calls them once the modal's table and chip groups are gone.
Keep `colorizeJson` and `cellText`. `renderTiles` and `renderRank` are unchanged; they
now write into the modal.

In `showResult`, call `renderRecord(envelope)` where it currently calls
`renderCardRows(envelope)`, keeping the `renderTiles` and `renderRank` calls exactly
as they are.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_pages.py -v`
Expected: PASS, including both twin tests and the script-count test

- [ ] **Step 6: Run the whole suite**

Run: `cd backend && poetry run pytest`
Expected: PASS

- [ ] **Step 7: See it in the browser**

```bash
cd backend && poetry run uvicorn app.main:app --reload --port 8001
```

Open <http://localhost:8001/> and drop `assets/test_data/WH3_9.webp`. Check, against
the screenshot beside it:

- the twin appears with no click;
- the two card grids sit left and right, under `Hochelfen / Imrik` and
  `Dunkelelfen / Lokhir Teufelsherz`;
- the centre holds two blocks, the German column headers `Kommandant / Aufgestellt /
  Verluste / Verbleibend`, and one outlined row per block — Katragon and SirPrize;
- `Score` opens the tiles, the terms, the rank line and the picker;
- **Change submitter** still re-derives without a re-read.

Then drop `assets/test_data/M2TW_0.webp` and check the legacy table still renders and
`Score` still works — Medieval 2 has no panel prompt yet.

- [ ] **Step 8: Commit**

```bash
git add backend/app/static/index.html backend/app/static/app.js backend/tests/test_pages.py
git commit -m "Show the record first, and put the score behind the button"
```

---

## What this plan leaves for the next one

Medieval 2, Rome, Shogun 2 and Napoleon: four prompts, four adapters (`groups` for
Rome, `blocks` for Medieval 2 and Shogun 2, `teams` for Napoleon), and two more twin
archetypes — single-frame-with-groups and separately-framed-blocks. `PANEL_GAMES`
grows, `_ADAPTERS` grows, `TWIN_LAYOUTS` grows, and the `regions: 'three'` branch in
`renderTwin` gains siblings. Nothing in this plan needs revisiting to add them.

After that, the work the twin exists to make safe: crediting each card grid to the
player who earned it via the `cards` field this plan stores but does not read, and
per-player scores for the four games that carry an `enemies_killed` column on every row.
