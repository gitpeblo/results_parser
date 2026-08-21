"""Turn a transcribed battle table into the report record.

This module selects and sums; it never corrects. Whichever numbers the model read
off the screenshot are the numbers that reach the report, so a misread cell stays
visibly misread in both structures and the fix belongs in prompts.py.

"Enemy" means "not on the submitter's team", never "the block below" — which is
why a battle with three or more teams needs no special handling here.
"""

# One row shape across the games that transcribe a table. Each game fills the columns
# its panel actually shows and leaves the rest null: Medieval 2 has no rating, Napoleon
# has no survivors or prisoners column.
INT_FIELDS = (
    "team",
    "men_deployed",
    "men_lost",
    "men_remaining",
    "enemies_killed",
    "prisoners",
    "skill_rating",
    "rating_change",
)


def report_from_stats(stats: dict, submitter_index: int) -> dict:
    """Build the report fields from a stats transcription and a chosen submitter.

    Raises ValueError when the table is empty, when submitter_index falls outside
    it, or when a row carries no team number — all three make the enemy set
    undefinable, so there is nothing sensible to return.
    """
    rows = stats.get("rows") if isinstance(stats, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("stats holds no rows to derive a report from")
    if isinstance(submitter_index, bool) or not isinstance(submitter_index, int):
        raise ValueError(f"submitter_index must be an integer, got {submitter_index!r}")
    if not 0 <= submitter_index < len(rows):
        raise ValueError(
            f"submitter_index {submitter_index} is outside the "
            f"{len(rows)} transcribed row(s)"
        )
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.get("team") is None:
            raise ValueError(f"row {index} carries no team number")

    submitter = rows[submitter_index]
    enemies = [row for row in rows if row["team"] != submitter["team"]]

    # An unreadable cell is dropped rather than counted as 0: the report's lists are
    # integer lists, and stats is where a gap should stay visible.
    killed = submitter.get("enemies_killed")
    kill_values = [] if killed is None else [killed]
    enemy_deployed_values = [
        row["men_deployed"] for row in enemies if row.get("men_deployed") is not None
    ]

    return {
        "player": submitter.get("player") or "",
        "kill_values": kill_values,
        # Only Warhammer 3 reports kills as a card grid; a table has no grid to keep.
        "kill_rows": None,
        "enemy_deployed_values": enemy_deployed_values,
        "total_killed": sum(kill_values),
        "total_deployed": sum(enemy_deployed_values),
    }
