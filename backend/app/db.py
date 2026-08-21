import os
from datetime import datetime

from sqlalchemy import DateTime, Integer, Text, create_engine, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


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
    enemy_deployed_values: Mapped[list] = mapped_column(JSONB)
    total_killed: Mapped[int] = mapped_column(Integer)
    total_deployed: Mapped[int] = mapped_column(Integer)

    def to_dict(self) -> dict:
        return {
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
        conn.execute(
            text(
                "ALTER TABLE analysis_results "
                "ADD COLUMN IF NOT EXISTS kill_rows JSONB"
            )
        )


def get_session():
    with Session(get_engine()) as session:
        yield session
