"""The load-bearing test of the twin work: a panel projects to the stats the old
prompts produced, so adding the twin moves no score.

The fixtures are hand-written from assets/test_data rather than recorded from the
model — recording would spend extraction calls on a borrowed key, and the numbers are
legible in the screenshots. WH3_9's card digits are exact; ATW_0's are illustrative,
because the projection is what is being tested, not the reading.
"""

import pytest

from app.derive import (
    card_kills_for, report_from_stats, rows_from_panel, scorable_reports,
    stats_from_panel,
)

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
    kill_rows, kill_values = card_kills_for(WH3_9, 0)
    assert kill_rows == [[42, 0, 3, 3, 63], [0, 61, 35, 114, None]]
    assert kill_values == [42, 0, 3, 3, 63, 0, 61, 35, 114]
    assert sum(kill_values) == 321


def test_an_empty_card_slot_contributes_nothing_and_a_zero_contributes_zero():
    _, kill_values = card_kills_for(WH3_9, 0)
    assert len(kill_values) == 9
    assert 0 in kill_values


def test_every_visible_card_owner_gets_a_report_and_other_rows_do_not():
    reports = scorable_reports(WARHAMMER, WH3_9, stats_from_panel(WARHAMMER, WH3_9))
    assert [report["submitter_index"] for report in reports] == [0, 2]
    assert [report["player"] for report in reports] == [
        "(Arm)_Katragon", "(Arm)_SirPrize",
    ]


def test_the_projected_report_is_the_one_todays_prompt_produces():
    """WH3_9 read the old way: kills are the left grid, enemies are the other block."""
    stats = stats_from_panel(WARHAMMER, WH3_9)
    kill_rows, kill_values = card_kills_for(WH3_9, 0)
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
        rows_from_panel("Napoleon Total War", WH3_9)


def test_a_panel_with_no_left_grid_yields_no_kills():
    kill_rows, kill_values = card_kills_for({"blocks": []}, 0)
    assert kill_rows is None and kill_values is None


# ── The read, end to end ──────────────────────────────────────────────────────

from app.ocr import ExtractionError, panel_result  # noqa: E402
from app.prompts import EXTRACTION_PROMPTS, PANEL_GAMES, STATS_GAMES  # noqa: E402


def test_every_game_with_an_adapter_is_read_as_a_panel():
    """The two lists are one fact stated twice, so they cannot drift apart."""
    from app.derive import _ADAPTERS

    assert PANEL_GAMES == set(_ADAPTERS)


def test_a_game_is_read_as_a_table_or_as_a_panel_but_never_both():
    """The two sets partition the readable games; a game moves across, never joins."""
    assert PANEL_GAMES.isdisjoint(STATS_GAMES)
    assert PANEL_GAMES | STATS_GAMES == set(EXTRACTION_PROMPTS)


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


# ── Medieval 2: one frame, blocks split by a bare rule ────────────────────────

MEDIEVAL2 = "Medieval 2 Total War"

# M2TW_1, the 4v4 whose rows test_derive.py already reckons over as TWO_TEAMS. The
# projection of this panel must equal those rows exactly, which is what makes the twin
# a change of shape and not a change of number.
M2TW_1 = {
    "title": "Battle Results",
    "verdict": "Clear Defeat",
    "columns": [
        {"label": None, "field": "player"},
        {"label": "Men Deployed", "field": "men_deployed"},
        {"label": "Men Lost", "field": "men_lost"},
        {"label": "Men Remaining", "field": "men_remaining"},
        {"label": "Enemies Killed", "field": "enemies_killed", "bracketed": "prisoners"},
    ],
    "blocks": [
        {"rows": [
            {"player": "(Arm)_Pdawg", "men_deployed": 905, "men_lost": 863,
             "men_remaining": 42, "enemies_killed": 982, "prisoners": 180},
            {"player": "alishamsya725", "men_deployed": 833, "men_lost": 766,
             "men_remaining": 67, "enemies_killed": 357, "prisoners": 47},
            {"player": "titansteen196", "men_deployed": 905, "men_lost": 847,
             "men_remaining": 58, "enemies_killed": 403, "prisoners": 228},
            {"player": "Burak Khan", "men_deployed": 813, "men_lost": 733,
             "men_remaining": 80, "enemies_killed": 432, "prisoners": 32},
        ]},
        {"rows": [
            {"player": "Mitsubishi lung cancer for 3$", "men_deployed": 809,
             "men_lost": 372, "men_remaining": 437, "enemies_killed": 943,
             "prisoners": 140},
            {"player": "Nikolay777", "men_deployed": 801, "men_lost": 447,
             "men_remaining": 354, "enemies_killed": 345, "prisoners": 149},
            {"player": "(Arm)_tigersharkwoo", "men_deployed": 969, "men_lost": 839,
             "men_remaining": 130, "enemies_killed": 635, "prisoners": 52},
            {"player": "Skolotoi", "men_deployed": 873, "men_lost": 710,
             "men_remaining": 163, "enemies_killed": 691, "prisoners": 228},
        ]},
    ],
}


def test_medieval2_projects_to_what_the_old_flat_prompt_produced():
    """The fidelity claim, stated exactly: shaping M2TW_1's answer the old way and
    projecting the new panel yield the same rows, field for field."""
    from app.ocr import stats_from_answer

    flat = {"outcome": "Clear Defeat", "rows": [
        {**row, "team": team}
        for team, block in enumerate(M2TW_1["blocks"], start=1)
        for row in block["rows"]
    ]}
    assert rows_from_panel(MEDIEVAL2, M2TW_1) == stats_from_answer(flat)["rows"]


def test_medieval2_projects_the_rows_derive_already_reckons_over():
    """The same rows test_derive.py runs its whole reckoning over, read off M2TW_1."""
    from tests.test_derive import TWO_TEAMS

    projected = rows_from_panel(MEDIEVAL2, M2TW_1)
    assert len(projected) == len(TWO_TEAMS["rows"])
    for got, want in zip(projected, TWO_TEAMS["rows"]):
        # The fixture is shorthand: it names the seven columns this panel shows and
        # leaves out the rating pair, which Medieval 2 has no column for.
        assert {k: got[k] for k in want} == want
        assert got["skill_rating"] is None and got["rating_change"] is None


def test_medieval2_carries_its_verdict_and_has_no_clock():
    stats = stats_from_panel(MEDIEVAL2, M2TW_1)
    assert stats["outcome"] == "Clear Defeat"
    assert stats["duration"] is None


def test_medieval2_kills_come_from_the_submitters_own_row():
    """No unit cards on this panel, so card_kills_for finds nothing and derive falls
    back to the kills column — which is where Medieval 2 has always read them."""
    assert card_kills_for(M2TW_1, 0) == (None, None)
    stats = stats_from_panel(MEDIEVAL2, M2TW_1)
    report = report_from_stats(stats, 0)
    assert report["player"] == "(Arm)_Pdawg"
    assert report["total_killed"] == 982
    assert report["total_deployed"] == 3452


# ── Rome: one frame, groups under headings that name whose army they are ──────

ROME = "Rome Total War"

# RTW_1, the only sample carrying all three headings. An ally fights on the
# submitter's side, so own and allied both project to team 1 — which is what makes
# Rome's split semantic rather than positional.
RTW_1 = {
    "title": "Schlachtresultate",
    "verdict": "NORMALER SIEG",
    "columns": [
        {"label": None, "field": "player"},
        {"label": "Einges. Männer", "field": "men_deployed"},
        {"label": "Besiegte Gegner", "field": "enemies_killed"},
        {"label": "Überlebende", "field": "men_remaining"},
    ],
    "groups": [
        {"heading": "Eure Armee", "role": "own", "rows": [
            {"player": "(Arm)_Katragon", "men_deployed": 845,
             "enemies_killed": 415, "men_remaining": 249}]},
        {"heading": "Verbündete Armee", "role": "allied", "rows": [
            {"player": "(Arm)_HMS Artibella", "men_deployed": 761,
             "enemies_killed": 602, "men_remaining": 386}]},
        {"heading": "Gegnerische Armeen", "role": "enemy", "rows": [
            {"player": "(Arm)_Necromancer from Enroth", "men_deployed": 662,
             "enemies_killed": 797, "men_remaining": 40},
            {"player": "elpaseante", "men_deployed": 430,
             "enemies_killed": 314, "men_remaining": 25}]},
    ],
}


def test_an_ally_lands_on_the_submitters_own_team():
    teams = [row["team"] for row in rows_from_panel(ROME, RTW_1)]
    assert teams == [1, 1, 2, 2]


def test_rome_keeps_the_panels_row_order_across_its_groups():
    assert [row["player"] for row in rows_from_panel(ROME, RTW_1)] == [
        "(Arm)_Katragon", "(Arm)_HMS Artibella",
        "(Arm)_Necromancer from Enroth", "elpaseante",
    ]


def test_rome_projects_to_what_the_old_flat_prompt_produced():
    from app.ocr import stats_from_answer

    ROLE_TEAMS = {"own": 1, "allied": 1, "enemy": 2}
    flat = {"outcome": "NORMALER SIEG", "rows": [
        {**row, "team": ROLE_TEAMS[group["role"]]}
        for group in RTW_1["groups"] for row in group["rows"]
    ]}
    assert rows_from_panel(ROME, RTW_1) == stats_from_answer(flat)["rows"]


def test_the_enemy_total_counts_both_opposing_armies_and_not_the_ally():
    stats = stats_from_panel(ROME, RTW_1)
    report = report_from_stats(stats, 0)
    assert report["player"] == "(Arm)_Katragon"
    assert report["total_killed"] == 415
    assert report["enemy_deployed_values"] == [662, 430]
    assert report["total_deployed"] == 1092


def test_a_group_naming_no_role_is_refused():
    """The heading is the only thing that says which side a Rome row is on."""
    with pytest.raises(ValueError):
        rows_from_panel(ROME, {"groups": [{"heading": "Eure Armee", "rows": [{}]}]})


def test_a_group_naming_an_unknown_role_is_refused():
    with pytest.raises(ValueError):
        rows_from_panel(ROME, {"groups": [{"role": "spectator", "rows": [{}]}]})


# ── Rome II: two positional blocks between two unit-card grids ───────────────

ROME2 = "Rome 2 Total War"
ROME2_PANEL = {
    "verdict": "Pyrrhussieg", "duration": "00:16:20",
    "left": {"faction": "Pontos", "grid": [[141, 125], [149, 137]]},
    "right": {"faction": "Rom", "grid": [[159, 121], [169, 257]]},
    "columns": [
        {"label": "Wichtiger Charakter", "field": "player"},
        {"label": "Aufgestellt", "field": "men_deployed"},
        {"label": "Verluste", "field": "men_lost"},
        {"label": "Getötet", "field": "enemies_killed"},
    ],
    "blocks": [
        {"rows": [
            {"player": "(Arm)_Eigesl", "men_deployed": 2240,
             "men_lost": 1678, "enemies_killed": 2443},
            {"player": "(Arm)_Katragon", "men_deployed": 2680,
             "men_lost": 1739, "enemies_killed": 2587},
        ]},
        {"rows": [
            {"player": "RandomBrother", "men_deployed": 2840,
             "men_lost": 2236, "enemies_killed": 2453},
        ]},
    ],
}


def test_rome2_blocks_project_to_two_teams():
    rows = rows_from_panel(ROME2, ROME2_PANEL)
    assert [row["team"] for row in rows] == [1, 1, 2]
    assert rows[0]["enemies_killed"] == 2443


def test_rome2_report_uses_table_kills_not_side_card_kills():
    from app.ocr import panel_result

    result = panel_result(ROME2, ROME2_PANEL)
    assert result["total_killed"] == 2443
    assert result["kill_rows"] is None
    assert result["enemy_deployed_values"] == [2840]


# ── Shogun 2: a header strip, then blocks in frames of their own ──────────────

SHOGUN2 = "Shogun 2 Total War"

# S2TW_0. The margin labels are the blocks' own names for themselves and do NOT
# follow position: this panel puts the loser first, and S2TW_1 puts the winner first.
S2TW_0 = {
    "verdict": "Niederlage",
    "duration": "00:16:58",
    "columns": [
        {"label": "General", "field": "player"},
        {"label": "Aufgestellt", "field": "men_deployed"},
        {"label": "Verluste", "field": "men_lost"},
        {"label": "Feinde getötet", "field": "enemies_killed"},
    ],
    "blocks": [
        {"mark": "defeated", "label": "Verlierer", "rows": [
            {"player": "(Arm)_HMS Artibella", "men_deployed": 2220,
             "men_lost": 1534, "enemies_killed": 760},
            {"player": "(Arm)_Katragon", "men_deployed": 1760,
             "men_lost": 1561, "enemies_killed": 1181},
        ]},
        {"mark": "victor", "label": "Sieger", "rows": [
            {"player": "Romeo", "men_deployed": 2104,
             "men_lost": 435, "enemies_killed": 1172},
            {"player": "Strategist 2", "men_deployed": 2000,
             "men_lost": 1603, "enemies_killed": 1892},
        ]},
    ],
}


def test_shogun2_projects_to_what_the_old_flat_prompt_produced():
    from app.ocr import stats_from_answer

    flat = {"outcome": "Niederlage", "duration": "00:16:58", "rows": [
        {**row, "team": team}
        for team, block in enumerate(S2TW_0["blocks"], start=1)
        for row in block["rows"]
    ]}
    assert rows_from_panel(SHOGUN2, S2TW_0) == stats_from_answer(flat)["rows"]


def test_shogun2_carries_both_its_verdict_and_its_clock():
    stats = stats_from_panel(SHOGUN2, S2TW_0)
    assert stats["outcome"] == "Niederlage"
    assert stats["duration"] == "00:16:58"


def test_a_shogun2_block_is_numbered_by_position_not_by_its_label():
    """The panel puts the loser first here and the winner first in S2TW_1, so the
    label cannot be what numbers a block."""
    rows = rows_from_panel(SHOGUN2, S2TW_0)
    assert [row["team"] for row in rows] == [1, 1, 2, 2]
    assert rows[0]["player"] == "(Arm)_HMS Artibella"


def test_shogun2_has_no_survivors_column_so_it_projects_as_null():
    row = rows_from_panel(SHOGUN2, S2TW_0)[0]
    assert row["men_remaining"] is None
    assert row["enemies_killed"] == 760


def test_the_shogun2_report_reads_kills_from_the_submitters_row():
    stats = stats_from_panel(SHOGUN2, S2TW_0)
    report = report_from_stats(stats, 1)
    assert report["player"] == "(Arm)_Katragon"
    assert report["total_killed"] == 1181
    assert report["total_deployed"] == 4104


# ── Napoleon: teams marked in the gutter, under two tabs ──────────────────────

NAPOLEON = "Napoleon Total War"

# NTW_0. This table is ONE run of rows, and a team is an annotation on a row rather
# than a container around it: a full-width rule marks where the number changes, and a
# gutter marker sits beside each team's first row. Asking the model to nest the rows
# instead made it split a team in two; asking it to number each row does not.
NTW_0 = {
    "verdict": "Victory",
    "tabs": ["Battle Results", "Unit Statistics"],
    "active_tab": "Battle Results",
    "columns": [
        {"label": "Players", "field": "player"},
        {"label": "Deployed", "field": "men_deployed"},
        {"label": "Losses", "field": "men_lost"},
        {"label": "Enemy Killed", "field": "enemies_killed"},
        {"label": "Skill Rating", "field": "skill_rating",
         "bracketed": "rating_change", "signed": True},
        {"label": "Achievements", "field": "achievements"},
    ],
    "rows": [
        {"team": 1, "marker": "victor", "player": "(Arm)_Starkill",
         "men_deployed": 2204, "men_lost": 1755, "enemies_killed": 2044,
         "skill_rating": 26582, "rating_change": 384, "achievements": None},
        {"team": 1, "marker": None, "player": "LaGarde",
         "men_deployed": 2044, "men_lost": 1379, "enemies_killed": 1189,
         "skill_rating": 23330, "rating_change": 416, "achievements": None},
        {"team": 2, "marker": "defeated", "player": "*VGS* boulet",
         "men_deployed": 2344, "men_lost": 1903, "enemies_killed": 948,
         "skill_rating": 27605, "rating_change": -371, "achievements": None},
        {"team": 2, "marker": None, "player": "(Arm)_HMS Artibella",
         "men_deployed": 2004, "men_lost": 1705, "enemies_killed": 1447,
         "skill_rating": 31981, "rating_change": -430, "achievements": None},
    ],
}


def test_napoleon_projects_to_what_the_old_flat_prompt_produced():
    from app.ocr import stats_from_answer

    flat = {"outcome": "Victory", "rows": NTW_0["rows"]}
    assert rows_from_panel(NAPOLEON, NTW_0) == stats_from_answer(flat)["rows"]


def test_a_gutter_marker_groups_a_team_the_way_a_rule_would():
    assert [row["team"] for row in rows_from_panel(NAPOLEON, NTW_0)] == [1, 1, 2, 2]


def test_the_rating_and_its_change_survive_as_two_numbers():
    row = rows_from_panel(NAPOLEON, NTW_0)[0]
    assert row["skill_rating"] == 26582
    assert row["rating_change"] == 384


def test_a_losing_players_rating_change_stays_negative():
    row = rows_from_panel(NAPOLEON, NTW_0)[2]
    assert row["rating_change"] == -371


def test_achievements_is_the_panels_business_and_not_the_reports():
    """It is a column the twin draws, not a number the score is reckoned from, so it
    stays in the panel and never reaches the projected row."""
    assert "achievements" not in rows_from_panel(NAPOLEON, NTW_0)[0]


def test_the_napoleon_report_reads_its_own_row_and_the_other_team():
    stats = stats_from_panel(NAPOLEON, NTW_0)
    report = report_from_stats(stats, 0)
    assert report["player"] == "(Arm)_Starkill"
    assert report["total_killed"] == 2044
    assert report["enemy_deployed_values"] == [2344, 2004]
    assert report["total_deployed"] == 4348


def test_each_card_grid_is_credited_to_the_row_that_owns_it():
    """The second identifiable player on a card panel earns their own kills, not the
    first player's. This is what the "cards" field was transcribed for."""
    left_rows, left = card_kills_for(WH3_9, 0)     # (Arm)_Katragon, cards: left
    right_rows, right = card_kills_for(WH3_9, 2)   # (Arm)_SirPrize, cards: right
    assert sum(left) == 321 and sum(right) == 211
    assert left_rows is not right_rows


def test_a_row_the_panel_never_marked_earns_nothing():
    """Their army's cards were not drawn, so there is nothing to credit them."""
    assert card_kills_for(WH3_9, 1) == (None, None)
    assert card_kills_for(WH3_9, 3) == (None, None)


def test_an_unmarked_panel_still_credits_its_first_row_the_left_grid():
    """A panel with no highlight read is a reader that missed one, not a battle
    nobody fought: the old positional rule stands so the record reads as it did."""
    blind = {
        "left": WH3_9["left"], "right": WH3_9["right"], "columns": WH3_9["columns"],
        "blocks": [
            {"rows": [dict(row, cards=None) for row in block["rows"]]}
            for block in WH3_9["blocks"]
        ],
    }
    _, first = card_kills_for(blind, 0)
    assert sum(first) == 321
    assert card_kills_for(blind, 2) == (None, None)


def test_the_second_player_scores_from_their_own_grid_and_their_own_enemies():
    stats = stats_from_panel(WARHAMMER, WH3_9)
    rows, values = card_kills_for(WH3_9, 2)
    report = report_from_stats(stats, 2, kill_values=values, kill_rows=rows)
    assert report["player"] == "(Arm)_SirPrize"
    assert report["total_killed"] == 211
    assert report["enemy_deployed_values"] == [500, 1004]
    assert report["total_deployed"] == 1504
