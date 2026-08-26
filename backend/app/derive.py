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


# Games whose panel reports kills on unit cards instead of in a table column. Both
# columns are transcribed and each row says which one is its own, so choosing a
# different submitter now moves the kills with it rather than leaving them behind.
CARD_KILL_GAMES = {
    "Attila Total War",
    "Warhammer 3 Total War",
}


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
    # INT_FIELDS carries "team", and a panel row does not: the block it sits in is
    # what numbers it, so the seeded value is put back after the loop clears it.
    cells["team"] = team
    return cells


def _stacked(key: str):
    """An adapter for a panel whose groups are stacked and numbered by position.

    The key is whatever that panel calls them, because a schema names its grouping
    after what the panel groups by: Medieval 2 and Shogun 2 draw "blocks", Napoleon
    marks "teams" in its gutter. What they share is that the order on screen IS the
    numbering — 1, 2, 3 top to bottom — which is what the prompts used to emit
    themselves.
    """

    def adapter(panel: dict) -> list[dict]:
        groups = panel.get(key) if isinstance(panel, dict) else None
        if not isinstance(groups, list) or not groups:
            raise ValueError(f"panel holds no {key} to project")
        rows = []
        for team, group in enumerate(groups, start=1):
            group_rows = group.get("rows") if isinstance(group, dict) else None
            if not isinstance(group_rows, list):
                raise ValueError(f"{key[:-1]} {team} holds no rows list")
            rows.extend(_stats_row(team, row) for row in group_rows)
        if not rows:
            raise ValueError("panel holds no rows to project")
        return rows

    return adapter


_rows_from_blocks = _stacked("blocks")


# Which side each of Rome's group headings puts a row on. An ally fights on the
# submitting player's side, so "own" and "allied" are one team — this is the whole
# reason Rome's split is semantic where every other panel's is positional.
_ROLE_TEAMS = {"own": 1, "allied": 1, "enemy": 2}


def _rows_from_groups(panel: dict) -> list[dict]:
    """Flatten a panel whose rows sit under headings naming whose army they are.

    The heading decides the team, never the position on screen: a battle with no
    allies simply has no allied group, and the enemy group is team 2 either way.
    """
    groups = panel.get("groups") if isinstance(panel, dict) else None
    if not isinstance(groups, list) or not groups:
        raise ValueError("panel holds no groups to project")
    rows = []
    for index, group in enumerate(groups):
        role = group.get("role") if isinstance(group, dict) else None
        if role not in _ROLE_TEAMS:
            raise ValueError(
                f"group {index} names the role {role!r}, which says nothing about "
                f"which side its rows are on; expected one of {sorted(_ROLE_TEAMS)}"
            )
        group_rows = group.get("rows")
        if not isinstance(group_rows, list):
            raise ValueError(f"group {index} holds no rows list")
        rows.extend(_stats_row(_ROLE_TEAMS[role], row) for row in group_rows)
    if not rows:
        raise ValueError("panel holds no rows to project")
    return rows


def _rows_from_flat(panel: dict) -> list[dict]:
    """Flatten a panel that was never nested: one run of rows, each naming its team.

    Napoleon's table is a single stack of rows whose teams are an annotation — a rule
    across the table and a marker in the gutter — rather than a container. Asking the
    model to nest them made it split a team in two; asking it to number each row does
    not, so the shape here follows what the panel actually is.
    """
    rows = panel.get("rows") if isinstance(panel, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("panel holds no rows to project")
    projected = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"row {index} is not an object: {row!r}")
        team = row.get("team")
        if not isinstance(team, int) or isinstance(team, bool):
            raise ValueError(f"row {index} carries no team number, got {team!r}")
        projected.append(_stats_row(team, row))
    return projected


# One adapter per game, because a panel's shape is that panel's own. These three stack
# their rows in blocks and so share an adapter, though not a renderer: Medieval 2
# divides one frame with a bare rule where the other two draw separate blocks. The
# game that groups by meaning rather than position — Rome, under its word headings —
# has an adapter of its own.
_ADAPTERS = {
    "Warhammer 3 Total War": _rows_from_blocks,
    "Attila Total War": _rows_from_blocks,
    "Medieval 2 Total War": _rows_from_blocks,
    "Rome Total War": _rows_from_groups,
    "Rome 2 Total War": _rows_from_blocks,
    "Shogun 2 Total War": _rows_from_blocks,
    "Napoleon Total War": _rows_from_flat,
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


def _panel_rows(panel: dict) -> list[dict]:
    """Every panel row flattened in the order rows_from_panel produces them."""
    if not isinstance(panel, dict):
        return []
    for key in ("blocks", "groups", "teams"):
        groups = panel.get(key)
        if isinstance(groups, list):
            return [row for group in groups for row in (group.get("rows") or [])]
    rows = panel.get("rows")
    return rows if isinstance(rows, list) else []


def _grid(panel: dict, side: str | None) -> list | None:
    grid = (panel.get(side) or {}).get("grid") if side else None
    return grid if isinstance(grid, list) and grid else None


def card_kills_for(panel: dict, index: int) -> tuple[list | None, list | None]:
    """The kills one row of a card panel earned, as the grid and as a flat list.

    A card panel draws one army's cards per side and marks the row each side belongs
    to, so which grid a player is credited is that row's own business — not the
    record's. This is what makes both identifiable players on such a screenshot
    scoreable, and what stops the second one being handed the first one's kills.

    A row the panel did not mark earns nothing: its army's cards were never drawn.
    The one exception is a panel where NO row is marked, which is a highlight the
    reader failed to see rather than a battle nobody fought — there the old positional
    rule stands, and the first row takes the left grid, so such a record reads as it
    always did instead of silently scoring zero.
    """
    rows = _panel_rows(panel)
    if not 0 <= index < len(rows):
        return None, None

    side = rows[index].get("cards")
    if side is None and not any(row.get("cards") for row in rows):
        side = "left" if index == 0 else None

    grid = _grid(panel, side)
    if grid is None:
        return None, None
    return grid, [cell for row in grid for cell in row if cell is not None]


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


def scorable_reports(game: str, panel: dict | None, stats: dict) -> list[dict]:
    """One indexed report for every player this screenshot contains a score for.

    A table-kill game can score a row when its kills cell was read. A card-kill game
    can score only rows explicitly linked to a visible side grid. In both cases an
    enemy deployed total is required, because N*K/E is undefined when E is zero.
    """
    rows = stats.get("rows") if isinstance(stats, dict) else None
    if not isinstance(rows, list):
        return []

    reports = []
    for index, row in enumerate(rows):
        kill_rows = None
        kill_values = None
        if game in CARD_KILL_GAMES:
            kill_rows, kill_values = card_kills_for(panel or {}, index)
            if kill_values is None:
                continue
        elif row.get("enemies_killed") is None:
            continue

        report = report_from_stats(
            stats, index, kill_values=kill_values, kill_rows=kill_rows
        )
        if report["total_deployed"] <= 0:
            continue
        reports.append({"submitter_index": index, **report})
    return reports
