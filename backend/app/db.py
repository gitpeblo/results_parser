import os
from datetime import datetime

from sqlalchemy import DateTime, Integer, Text, create_engine, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from . import derive


class Base(DeclarativeBase):
    pass


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    player: Mapped[str] = mapped_column(Text, default="")
    filename: Mapped[str] = mapped_column(Text)
    game: Mapped[str] = mapped_column(Text)
    kill_values: Mapped[list] = mapped_column(JSONB)
    # The model's own card grid, kept so the page can lay the kills back out in
    # the screenshot's rows. Null for flat-list games and for pre-existing rows.
    kill_rows: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    # The panel as the model transcribed it, shaped like the screen it came from, so
    # the page can draw a twin of that screen. Null for the games whose prompt does not
    # return one yet, and for rows written before it existed.
    panel: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    enemy_deployed_values: Mapped[list] = mapped_column(JSONB)
    total_killed: Mapped[int] = mapped_column(Integer)
    total_deployed: Mapped[int] = mapped_column(Integer)
    # The whole results table as the model transcribed it. Null for the games whose
    # prompt returns a ready-made report, and for rows written before it existed.
    stats: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Which stats row the report was derived from, so the choice survives a reload
    # and the page can offer a different one.
    submitter_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    def to_dict(self) -> dict:
        """The three structures the page reads: the panel, the table, the report."""
        return {
            "panel": self.panel,
            "stats": self.stats,
            "submitter_index": self.submitter_index,
            # Whether a different row may be chosen: any transcribed table can name a
            # different submitter, so the page shows a dropdown; a record stored
            # before the table was transcribed shows a plain name instead.
            "submitter_selectable": self.stats is not None,
            # The team the choice is confined to, or null when it is free. The games
            # that read kills off unit cards hold only one army's grid, so the
            # submitter has to stay on that army's team.
            "submitter_team_only": (
                derive.card_grid_team(self.stats)
                if self.stats is not None and self.game in derive.CARD_KILL_GAMES
                else None
            ),
            "report": {
                "id": self.id,
                "created_at": self.created_at.isoformat(),
                "player": self.player,
                "filename": self.filename,
                "game": self.game,
                "kill_values": self.kill_values,
                "kill_rows": self.kill_rows,
                "enemy_deployed_values": self.enemy_deployed_values,
                "total_killed": self.total_killed,
                "total_deployed": self.total_deployed,
            },
        }


_engine = None


def get_engine():
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL")
        if not url:
            raise RuntimeError("DATABASE_URL not found.")
        _engine = create_engine(url)
    return _engine


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(engine)
    # create_all leaves existing tables alone, so columns added after the first
    # deploy need their own nudge.
    with engine.begin() as conn:
        for column in (
            "kill_rows JSONB",
            "stats JSONB",
            "submitter_index INTEGER",
            "panel JSONB",
        ):
            conn.execute(
                text(f"ALTER TABLE analysis_results ADD COLUMN IF NOT EXISTS {column}")
            )


# Everything a record is, apart from which row it is and when it arrived: two rows
# agreeing on all of these are the same battle read twice.
IDENTITY_COLUMNS = (
    "player",
    "filename",
    "game",
    "kill_values",
    "kill_rows",
    "enemy_deployed_values",
    "total_killed",
    "total_deployed",
    "stats",
    "submitter_index",
)

# Keeps the highest id of each group, so the row just submitted is the survivor and
# the id already handed to the page stays valid. Does not commit: the caller does,
# which also lets a test run it inside a transaction and roll back.
_DEDUPE = text(
    "DELETE FROM analysis_results WHERE id IN ("
    "  SELECT id FROM ("
    "    SELECT id, ROW_NUMBER() OVER ("
    f"      PARTITION BY {', '.join(IDENTITY_COLUMNS)}"
    "      ORDER BY id DESC"
    "    ) AS copy_number"
    "    FROM analysis_results"
    "  ) ranked"
    "  WHERE copy_number > 1"
    ")"
)


def remove_duplicates(session: Session) -> int:
    """Delete every row that repeats another, ignoring id and created_at.

    Returns how many were removed.
    """
    return session.execute(_DEDUPE).rowcount


def get_session():
    with Session(get_engine()) as session:
        yield session
