import pytest

from app.derive import card_grid_team, report_from_stats


def row(team, player, deployed, lost, remaining, killed, prisoners):
    return {
        "team": team,
        "player": player,
        "men_deployed": deployed,
        "men_lost": lost,
        "men_remaining": remaining,
        "enemies_killed": killed,
        "prisoners": prisoners,
    }


# The 4v4 battle from the reference screenshot: team 1 fielded 3,456 men and
# team 2 fielded 3,452, so the two teams' totals tell each other apart.
TWO_TEAMS = {
    "outcome": "Clear Defeat",
    "rows": [
        row(1, "(Arm)_Pdawg", 905, 863, 42, 982, 180),
        row(1, "alishamsya725", 833, 766, 67, 357, 47),
        row(1, "titansteen196", 905, 847, 58, 403, 228),
        row(1, "Burak Khan", 813, 733, 80, 432, 32),
        row(2, "Mitsubishi lung cancer for 3$", 809, 372, 437, 943, 140),
        row(2, "Nikolay777", 801, 447, 354, 345, 149),
        row(2, "(Arm)_tigersharkwoo", 969, 839, 130, 635, 52),
        row(2, "Skolotoi", 873, 710, 163, 691, 228),
    ],
}

THREE_TEAMS = {
    "outcome": "Clear Victory",
    "rows": [
        row(1, "me", 100, 10, 90, 500, 5),
        row(2, "them", 200, 20, 180, 400, 4),
        row(2, "them too", 300, 30, 270, 300, 3),
        row(3, "third party", 400, 40, 360, 200, 2),
    ],
}


def test_default_submitter_is_the_first_row():
    report = report_from_stats(TWO_TEAMS, 0)
    assert report["player"] == "(Arm)_Pdawg"
    assert report["kill_values"] == [982]
    assert report["total_killed"] == 982
    assert report["enemy_deployed_values"] == [809, 801, 969, 873]
    assert report["total_deployed"] == 3452
    assert report["kill_rows"] is None


def test_mid_block_submitter_keeps_the_same_enemy_team():
    report = report_from_stats(TWO_TEAMS, 2)
    assert report["player"] == "titansteen196"
    assert report["kill_values"] == [403]
    # Team-mates never become enemies, however far down the block they sit.
    assert report["enemy_deployed_values"] == [809, 801, 969, 873]
    assert report["total_deployed"] == 3452


def test_submitter_on_the_other_team_flips_the_enemy_set():
    report = report_from_stats(TWO_TEAMS, 5)
    assert report["player"] == "Nikolay777"
    assert report["kill_values"] == [345]
    assert report["enemy_deployed_values"] == [905, 833, 905, 813]
    assert report["total_deployed"] == 3456


def test_three_teams_treats_every_other_team_as_the_enemy():
    report = report_from_stats(THREE_TEAMS, 0)
    assert report["enemy_deployed_values"] == [200, 300, 400]
    assert report["total_deployed"] == 900


def test_three_teams_from_a_middle_team_excludes_only_its_own():
    report = report_from_stats(THREE_TEAMS, 1)
    assert report["player"] == "them"
    assert report["enemy_deployed_values"] == [100, 400]
    assert report["total_deployed"] == 500


def test_single_team_has_no_enemies():
    solo = {"outcome": None, "rows": [row(1, "alone", 500, 100, 400, 250, 0)]}
    report = report_from_stats(solo, 0)
    assert report["kill_values"] == [250]
    assert report["enemy_deployed_values"] == []
    assert report["total_deployed"] == 0


def test_unreadable_cells_are_dropped_from_the_report_not_summed_as_zero():
    stats = {
        "outcome": None,
        "rows": [
            row(1, "me", 100, None, 90, None, None),
            row(2, "them", None, 20, 180, 400, 4),
            row(2, "them too", 300, 30, 270, 300, 3),
        ],
    }
    report = report_from_stats(stats, 0)
    assert report["kill_values"] == []
    assert report["total_killed"] == 0
    assert report["enemy_deployed_values"] == [300]
    assert report["total_deployed"] == 300


@pytest.mark.parametrize("index", [-1, 8, 99])
def test_submitter_index_outside_the_table_is_refused(index):
    with pytest.raises(ValueError):
        report_from_stats(TWO_TEAMS, index)


def test_empty_table_is_refused():
    with pytest.raises(ValueError):
        report_from_stats({"outcome": None, "rows": []}, 0)


def test_row_without_a_team_number_is_refused():
    stats = {"rows": [row(1, "me", 100, 10, 90, 50, 5), {"player": "orphan"}]}
    with pytest.raises(ValueError):
        report_from_stats(stats, 0)


# Napoleon's table has no survivors or prisoners column, but carries a skill rating.
NAPOLEON = {
    "outcome": "Victory",
    "rows": [
        {"team": 1, "player": "(Arm)_Starkill", "men_deployed": 2204, "men_lost": 1755,
         "men_remaining": None, "enemies_killed": 2044, "prisoners": None,
         "skill_rating": 26582, "rating_change": 384},
        {"team": 1, "player": "LaGarde", "men_deployed": 2044, "men_lost": 1379,
         "men_remaining": None, "enemies_killed": 1189, "prisoners": None,
         "skill_rating": 23330, "rating_change": 416},
        {"team": 2, "player": "*VGS* boulet", "men_deployed": 2344, "men_lost": 1903,
         "men_remaining": None, "enemies_killed": 948, "prisoners": None,
         "skill_rating": 27605, "rating_change": -371},
        {"team": 2, "player": "(Arm)_HMS Artibella", "men_deployed": 2004, "men_lost": 1705,
         "men_remaining": None, "enemies_killed": 1447, "prisoners": None,
         "skill_rating": 31981, "rating_change": -430},
    ],
}


def test_a_table_without_survivors_or_prisoners_still_derives():
    report = report_from_stats(NAPOLEON, 0)
    assert report["player"] == "(Arm)_Starkill"
    assert report["kill_values"] == [2044]
    # The two numbers the Napoleon path produced before it read the whole table.
    assert report["enemy_deployed_values"] == [2344, 2004]
    assert report["total_deployed"] == 4348


def test_ratings_are_never_mistaken_for_deployed_strength():
    report = report_from_stats(NAPOLEON, 2)
    assert report["enemy_deployed_values"] == [2204, 2044]
    assert report["total_deployed"] == 4248
    assert 27605 not in report["enemy_deployed_values"]


# Warhammer's table names the commanders and their strengths but has no kills column:
# kills live on the unit cards, one grid per army.
WARHAMMER_2V2 = {
    "outcome": None,
    "rows": [
        {"team": 1, "player": "(Arm)_Katragon", "men_deployed": 930, "men_lost": 908,
         "men_remaining": 22, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 1, "player": "NOK", "men_deployed": 1346, "men_lost": 1337,
         "men_remaining": 9, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "Gottfgf", "men_deployed": 1633, "men_lost": 763,
         "men_remaining": 870, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "goa85", "men_deployed": 1189, "men_lost": 829,
         "men_remaining": 360, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
    ],
}

CARD_GRID = [[20, 4, 2, 0, 1], [239, 170, 35, 27, 25], [0, 13, None, None, None]]
CARD_KILLS = [20, 4, 2, 0, 1, 239, 170, 35, 27, 25, 0, 13]


def test_card_kills_stand_in_for_a_missing_kills_column():
    report = report_from_stats(WARHAMMER_2V2, 0, kill_values=CARD_KILLS, kill_rows=CARD_GRID)
    assert report["player"] == "(Arm)_Katragon"
    assert report["kill_values"] == CARD_KILLS
    assert report["total_killed"] == 536
    assert report["kill_rows"] == CARD_GRID
    # Both enemy commanders count, which is the whole point of reading the 2v2 table.
    assert report["enemy_deployed_values"] == [1633, 1189]
    assert report["total_deployed"] == 2822


def test_an_ally_never_lands_in_the_enemy_set_in_a_2v2():
    report = report_from_stats(WARHAMMER_2V2, 0, kill_values=CARD_KILLS)
    assert 1346 not in report["enemy_deployed_values"]
    assert report["kill_rows"] is None


def test_without_card_kills_a_kill_less_table_yields_no_kills():
    report = report_from_stats(WARHAMMER_2V2, 0)
    assert report["kill_values"] == []
    assert report["total_killed"] == 0
    assert report["total_deployed"] == 2822


# Shogun 2's table shows deployed, losses and kills, and nothing else: no survivors
# column, no prisoners in brackets, no rating. The battle from the reference
# screenshot, where team 1 fielded 3,980 men and team 2 fielded 4,104.
SHOGUN_2V2 = {
    "outcome": "Niederlage",
    "duration": "00:16:58",
    "rows": [
        {"team": 1, "player": "(Arm)_HMS Artibella", "men_deployed": 2220, "men_lost": 1534,
         "men_remaining": None, "enemies_killed": 760, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 1, "player": "(Arm)_Katragon", "men_deployed": 1760, "men_lost": 1561,
         "men_remaining": None, "enemies_killed": 1181, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "Romeo", "men_deployed": 2104, "men_lost": 435,
         "men_remaining": None, "enemies_killed": 1172, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "Strategist 2", "men_deployed": 2000, "men_lost": 1603,
         "men_remaining": None, "enemies_killed": 1892, "prisoners": None,
         "skill_rating": None, "rating_change": None},
    ],
}


def test_a_table_of_deployed_losses_and_kills_alone_still_derives():
    report = report_from_stats(SHOGUN_2V2, 0)
    assert report["player"] == "(Arm)_HMS Artibella"
    assert report["kill_values"] == [760]
    assert report["total_killed"] == 760
    assert report["enemy_deployed_values"] == [2104, 2000]
    assert report["total_deployed"] == 4104
    assert report["kill_rows"] is None


def test_the_second_player_of_a_shogun_block_keeps_its_own_kills():
    report = report_from_stats(SHOGUN_2V2, 3)
    assert report["player"] == "Strategist 2"
    # Each row carries its own kills, which is why the submitter may be re-chosen.
    assert report["kill_values"] == [1892]
    assert report["enemy_deployed_values"] == [2220, 1760]
    assert report["total_deployed"] == 3980
    # The ally in the same block is never an enemy.
    assert 2104 not in report["enemy_deployed_values"]


# Attila reports kills on unit cards like Warhammer, but its table also names every
# commander's survivors and its rows come in blocks of three. The 3v3 from the
# reference screenshot, whose card grid is 8 slots wide.
ATTILA_3V3 = {
    "outcome": "Close Victory",
    "duration": "00:09:25",
    "rows": [
        {"team": 1, "player": "Zoroastrian King_(IM…", "men_deployed": 2040, "men_lost": 740,
         "men_remaining": 1300, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 1, "player": "(Arm)_Katragon", "men_deployed": 1620, "men_lost": 391,
         "men_remaining": 1229, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 1, "player": "Never lose", "men_deployed": 1998, "men_lost": 1492,
         "men_remaining": 506, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "(Arm)_Persian Prince…", "men_deployed": 2040, "men_lost": 1820,
         "men_remaining": 220, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "(Arm)_the_legionnair", "men_deployed": 1800, "men_lost": 1657,
         "men_remaining": 143, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "jpb91698", "men_deployed": 1800, "men_lost": 1666,
         "men_remaining": 134, "enemies_killed": None, "prisoners": None,
         "skill_rating": None, "rating_change": None},
    ],
}

ATTILA_GRID = [
    [17, 31, 76, 131, 80, 47, 52, 75],
    [63, 90, 50, 2, 29, 52, 502, 81],
    [255, 214, 271, 164, None, None, None, None],
]
ATTILA_KILLS = [v for row in ATTILA_GRID for v in row if v is not None]


def test_a_three_a_side_battle_counts_every_enemy_and_no_ally():
    report = report_from_stats(ATTILA_3V3, 0, kill_values=ATTILA_KILLS, kill_rows=ATTILA_GRID)
    assert report["player"] == "Zoroastrian King_(IM…"
    assert report["total_killed"] == 2282
    assert report["enemy_deployed_values"] == [2040, 1800, 1800]
    assert report["total_deployed"] == 5640
    # Both team-mates stay out of the enemy set.
    assert 1620 not in report["enemy_deployed_values"]
    assert 1998 not in report["enemy_deployed_values"]


def test_choosing_a_team_mate_keeps_the_card_kills_and_the_enemy_set():
    first = report_from_stats(ATTILA_3V3, 0, kill_values=ATTILA_KILLS, kill_rows=ATTILA_GRID)
    mate = report_from_stats(ATTILA_3V3, 1, kill_values=ATTILA_KILLS, kill_rows=ATTILA_GRID)
    # Only the name moves: the kills are the army's, not the row's.
    assert mate["player"] == "(Arm)_Katragon"
    assert mate["kill_values"] == first["kill_values"]
    assert mate["total_killed"] == first["total_killed"] == 2282
    assert mate["kill_rows"] == ATTILA_GRID
    assert mate["enemy_deployed_values"] == first["enemy_deployed_values"]


# Which team the stored card grid belongs to, so a submitter cannot be moved to a
# team whose kills the grid does not hold.
def test_the_card_grid_belongs_to_the_top_block():
    assert card_grid_team(ATTILA_3V3) == 1
    assert card_grid_team(WARHAMMER_2V2) == 1


def test_a_table_with_no_rows_has_no_card_grid_team():
    assert card_grid_team({"rows": []}) is None
    assert card_grid_team({}) is None


# Rome's scroll names each army's role instead of numbering blocks: your army and
# your allies read as team 1, the opposing armies as team 2. It shows deployed, kills
# and survivors — there is no losses column at all. The 2v2 from the reference
# screenshot, where the submitter's own army leads the table.
ROME_WITH_ALLY = {
    "outcome": "NORMALER SIEG",
    "rows": [
        {"team": 1, "player": "(Arm)_Katragon", "men_deployed": 845, "men_lost": None,
         "men_remaining": 249, "enemies_killed": 415, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 1, "player": "(Arm)_HMS Artibella", "men_deployed": 761, "men_lost": None,
         "men_remaining": 386, "enemies_killed": 602, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "(Arm)_Necromancer from Enroth", "men_deployed": 662,
         "men_lost": None, "men_remaining": 40, "enemies_killed": 797, "prisoners": None,
         "skill_rating": None, "rating_change": None},
        {"team": 2, "player": "elpaseante", "men_deployed": 430, "men_lost": None,
         "men_remaining": 25, "enemies_killed": 314, "prisoners": None,
         "skill_rating": None, "rating_change": None},
    ],
}


def test_a_table_without_a_losses_column_still_derives():
    report = report_from_stats(ROME_WITH_ALLY, 0)
    assert report["player"] == "(Arm)_Katragon"
    assert report["kill_values"] == [415]
    assert report["enemy_deployed_values"] == [662, 430]
    assert report["total_deployed"] == 1092


def test_the_ally_named_as_such_stays_out_of_the_enemy_set():
    report = report_from_stats(ROME_WITH_ALLY, 0)
    # 761 is the ally's army: the panel calls it allied, so it shares team 1.
    assert 761 not in report["enemy_deployed_values"]


def test_a_rome_submitter_may_be_moved_to_the_opposing_side():
    # Kills sit in a column here, so choosing another row is a plain re-selection —
    # nothing like the card-grid games, which hold only one army's cards.
    report = report_from_stats(ROME_WITH_ALLY, 3)
    assert report["player"] == "elpaseante"
    assert report["kill_values"] == [314]
    assert report["enemy_deployed_values"] == [845, 761]
    assert report["total_deployed"] == 1606
