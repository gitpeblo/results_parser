"""Exercises the dedupe DELETE against a real Postgres.

Everything runs inside one transaction that is rolled back, so the database is left
exactly as it was found — and the whole module skips when no database is reachable,
so the rest of the suite still runs without one.
"""

import os

import pytest
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import AnalysisResult, get_engine, remove_duplicates


@pytest.fixture
def session():
    try:
        engine = get_engine()
        connection = engine.connect()
    except Exception as exc:  # no DATABASE_URL, or nothing listening
        pytest.skip(f"no database to test against: {exc}")
    transaction = connection.begin()
    with Session(bind=connection) as session:
        yield session
    transaction.rollback()
    connection.close()


def battle(**overrides):
    row = {
        "player": "(Arm)_Pdawg",
        "filename": "M2TW_1.webp",
        "game": "Medieval 2 Total War",
        "kill_values": [982],
        "kill_rows": None,
        "enemy_deployed_values": [809, 801, 969, 873],
        "total_killed": 982,
        "total_deployed": 3452,
        "stats": {"outcome": "Clear Defeat", "rows": [{"team": 1, "player": "(Arm)_Pdawg"}]},
        "submitter_index": 0,
    }
    row.update(overrides)
    return AnalysisResult(**row)


def ids_of(session, **filters):
    query = select(AnalysisResult.id)
    for column, value in filters.items():
        query = query.where(getattr(AnalysisResult, column) == value)
    return sorted(session.scalars(query).all())


def test_the_older_copies_go_and_the_newest_survives(session):
    for _ in range(3):
        session.add(battle(filename="dedupe-test-a.webp"))
    session.flush()
    before = ids_of(session, filename="dedupe-test-a.webp")
    assert len(before) == 3

    removed = remove_duplicates(session)

    after = ids_of(session, filename="dedupe-test-a.webp")
    assert removed >= 2
    assert after == [max(before)], "the survivor must be the newest row"


def test_rows_differing_in_any_value_are_left_alone(session):
    session.add(battle(filename="dedupe-test-b.webp"))
    session.add(battle(filename="dedupe-test-b.webp", total_killed=403))
    session.add(battle(filename="dedupe-test-b.webp", enemy_deployed_values=[1, 2]))
    session.add(battle(filename="dedupe-test-b.webp", player="someone else"))
    session.add(battle(filename="dedupe-test-b.webp", submitter_index=2))
    session.add(battle(filename="dedupe-test-b.webp", stats=None))
    session.flush()
    assert len(ids_of(session, filename="dedupe-test-b.webp")) == 6

    remove_duplicates(session)

    assert len(ids_of(session, filename="dedupe-test-b.webp")) == 6


def test_a_null_column_still_groups_two_rows_as_the_same(session):
    # Napoleon and Warhammer rows carry nulls; SQL equality would not match them,
    # but PARTITION BY treats two nulls as one group, which is what we want here.
    session.add(battle(filename="dedupe-test-c.webp", stats=None, submitter_index=None))
    session.add(battle(filename="dedupe-test-c.webp", stats=None, submitter_index=None))
    session.flush()
    assert len(ids_of(session, filename="dedupe-test-c.webp")) == 2

    remove_duplicates(session)

    assert len(ids_of(session, filename="dedupe-test-c.webp")) == 1


def test_created_at_and_id_are_not_part_of_the_identity(session):
    # Two rows written seconds apart, identical otherwise, are still one battle.
    first = battle(filename="dedupe-test-d.webp")
    session.add(first)
    session.flush()
    second = battle(filename="dedupe-test-d.webp")
    session.add(second)
    session.flush()
    assert first.created_at != second.created_at or first.id != second.id

    remove_duplicates(session)

    assert ids_of(session, filename="dedupe-test-d.webp") == [second.id]


def test_a_row_with_no_copy_of_its_own_is_kept(session):
    session.add(battle(filename="dedupe-test-e.webp"))
    session.flush()
    kept = ids_of(session, filename="dedupe-test-e.webp")
    remove_duplicates(session)
    assert ids_of(session, filename="dedupe-test-e.webp") == kept


def test_the_sweep_covers_the_whole_table_not_only_the_new_row(session):
    # Worth pinning down: this is why the first submission after a deploy also clears
    # duplicates that were already stored.
    session.add(battle(filename="dedupe-test-f.webp"))
    session.add(battle(filename="dedupe-test-f.webp"))
    session.add(battle(filename="dedupe-test-g.webp"))
    session.add(battle(filename="dedupe-test-g.webp"))
    session.flush()

    removed = remove_duplicates(session)

    assert len(ids_of(session, filename="dedupe-test-f.webp")) == 1
    assert len(ids_of(session, filename="dedupe-test-g.webp")) == 1
    assert removed >= 2
