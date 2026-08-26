"""Turn a transcribed battle table into the report record.

This module selects and sums; it never corrects. Whichever numbers the model read
off the screenshot are the numbers that reach the report, so a misread cell stays
visibly misread in both structures and the fix belongs in prompts.py.

"Enemy" means "not on the submitter's team", never "the block below" — which is
why a battle with three or more teams needs no special handling here.
"""

# One row shape across the games that transcribe a table. Each game fills the columns
# its panel actually shows and leaves the rest null: Medieval 2 has no rating, Napoleon
# has no survivors or prisoners column, and Shogun 2 shows deployed, losses and kills
# alone.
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


# Games whose panel reports kills on unit cards instead of in a table column. Their
# kills belong to one army rather than to one row, so choosing a different submitter
# leaves the kill total alone — and may only choose within that army's team.
CARD_KILL_GAMES = {
    "Attila Total War",
    "Warhammer 3 Total War",
}


def card_grid_team(stats: dict) -> int | None:
    """Which team the card grid was read from: the one in the top block.

    These panels draw the submitting player's own army in the LEFT column, and that
    army is the table's top block. The screenshots settle it arithmetically: a
    Warhammer battle whose left column shows 772 kills sits above a top block that
    lost 42 men, so the left column cannot be the lower block's — no army kills more
    than the enemy lost. Attila reads the same way.

    Returns None when there are no rows to read a team from.
    """
    rows = stats.get("rows") if isinstance(stats, dict) else None
    if not isinstance(rows, list) or not rows:
        return None
    first = rows[0]
    return first.get("team") if isinstance(first, dict) else None


def report_from_stats(
    stats: dict,
    submitter_index: int,
    kill_values: list | None = None,
    kill_rows: list | None = None,
) -> dict:
    """Build the report fields from a stats transcription and a chosen submitter.

    kill_values and kill_rows are for the games that report kills on unit cards
    instead of in the table: pass the card grid and its flattened values, and they
    stand in for the submitter's kills column. Left out, the kills come from the
    submitter's own row.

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
    if kill_values is None:
        killed = submitter.get("enemies_killed")
        kill_values = [] if killed is None else [killed]
    enemy_deployed_values = [
        row["men_deployed"] for row in enemies if row.get("men_deployed") is not None
    ]

    return {
        "player": submitter.get("player") or "",
        "kill_values": kill_values,
        # The card grid as the model read it, kept so the page can lay the kills out in
        # the screenshot's own rows. None for the games that report kills in a column.
        "kill_rows": kill_rows,
        "enemy_deployed_values": enemy_deployed_values,
        "total_killed": sum(kill_values),
        "total_deployed": sum(enemy_deployed_values),
    }
