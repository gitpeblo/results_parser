"""Exercises the shaping of one transcribed panel, before anything is projected.

Types are the only thing coerce_panel is allowed to touch, and only for the fields
that hold counts. Every string the panel showed is carried through verbatim, and —
unlike the stats_from_answer it stands beside — every key the model returned is kept.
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
    """The clipping stats_from_answer does is a quiet editorial decision."""
    shaped = coerce_panel(panel(duration="00:09:25", tabs=["Battle Results"]))
    assert shaped["duration"] == "00:09:25"
    assert shaped["tabs"] == ["Battle Results"]


def test_a_field_name_that_is_a_value_is_not_coerced():
    """A column's field name says which count it holds; it is not itself a count."""
    assert coerce_panel(panel())["columns"][0]["field"] == "men_deployed"


def test_an_answer_that_is_not_an_object_is_refused():
    with pytest.raises(ExtractionError):
        coerce_panel(["not", "a", "panel"])


# ── The column the panel is kept in ───────────────────────────────────────────

from datetime import datetime, timezone  # noqa: E402

from app.db import IDENTITY_COLUMNS, AnalysisResult  # noqa: E402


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
