"""Exercises the shaping of one transcribed table, before any report is derived.

Types are the only thing stats_from_answer is allowed to touch: a cell the model
could not read stays null, and the panel's own text is carried through verbatim.
"""

import pytest

from app.ocr import ExtractionError, stats_from_answer


def answer(**extra):
    return {
        "outcome": "Niederlage",
        "rows": [
            {"player": "(Arm)_Katragon", "men_deployed": 1760, "men_lost": 1561,
             "enemies_killed": 1181, "team": 1},
        ],
        **extra,
    }


def test_a_duration_is_carried_through_as_the_panel_wrote_it():
    stats = stats_from_answer(answer(duration="00:16:58"))
    assert stats["duration"] == "00:16:58"
    assert stats["outcome"] == "Niederlage"


def test_a_panel_without_a_duration_reports_none():
    assert stats_from_answer(answer())["duration"] is None
    assert stats_from_answer(answer(duration=None))["duration"] is None


def test_the_row_cells_are_coerced_to_int_and_missing_ones_stay_null():
    row = stats_from_answer(answer())["rows"][0]
    assert row["team"] == 1
    assert row["player"] == "(Arm)_Katragon"
    assert row["men_deployed"] == 1760
    # Shogun 2's panel has no survivors, prisoners or rating column.
    assert row["men_remaining"] is None
    assert row["prisoners"] is None
    assert row["skill_rating"] is None


def test_a_table_with_no_rows_is_refused():
    with pytest.raises(ExtractionError):
        stats_from_answer({"outcome": "Niederlage", "rows": []})
