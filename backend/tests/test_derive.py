import pytest

from app.derive import report_from_stats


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
