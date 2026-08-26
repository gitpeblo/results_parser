from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import Body, Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import derive, ocr
from .db import AnalysisResult, get_session, init_db, remove_duplicates

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Battle Archive", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# The three pages, each its own file over the same header, stylesheet and scripts.
# Which one is served is all that changes between them; the data every one of them
# shows comes from the same /analyze and /results answers.
PAGES = {
    "/": "index.html",
    "/stats": "stats.html",
    "/players": "players.html",
}


@app.middleware("http")
async def revalidate_page_assets(request, call_next):
    """Make the browser re-check the page and its assets on every load.

    The page and the API answer have to agree about the shape of a record, so a
    stylesheet or script left in the cache across a deploy breaks the page with a
    stale-field error. StaticFiles still answers a revalidation with 304, so this
    costs a request, not a download.
    """
    response = await call_next(request)
    if request.url.path in PAGES or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / PAGES["/"])


@app.get("/stats")
def stats_page():
    return FileResponse(STATIC_DIR / PAGES["/stats"])


@app.get("/players")
def players_page():
    return FileResponse(STATIC_DIR / PAGES["/players"])


@app.post("/analyze")
async def analyze(file: UploadFile, session: Session = Depends(get_session)):
    data = await file.read()
    try:
        result = ocr.parse_image(data)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    # The provider being down is not this upload's fault: 503, with the reason, rather
    # than an unhandled 500 whose body the page cannot even parse.
    except ocr.ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ocr.InvalidImageError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except (ocr.UnknownGameError, ocr.ExtractionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    reports = derive.scorable_reports(result["game"], result["panel"], result["stats"])
    if not reports:
        raise HTTPException(
            status_code=502,
            detail="The panel was transcribed, but contains no player with enough data to score.",
        )

    records = []
    for report in reports:
        record = AnalysisResult(
            player=report["player"],
            filename=file.filename or "",
            game=result["game"],
            kill_values=report["kill_values"],
            kill_rows=report["kill_rows"],
            panel=result["panel"],
            enemy_deployed_values=report["enemy_deployed_values"],
            total_killed=report["total_killed"],
            total_deployed=report["total_deployed"],
            stats=result["stats"],
            submitter_index=report["submitter_index"],
        )
        session.add(record)
        records.append(record)
    session.commit()
    # The same screenshot read twice leaves two identical rows, which would count
    # twice in the distribution. The newest survives, so this record's id stands.
    remove_duplicates(session)
    session.commit()
    # Keep the upload card on the parser's default row when it is scorable; otherwise
    # show the first scorable row. Every other scorable row is already in /results.
    shown = next(
        (record for record in records
         if record.submitter_index == result["submitter_index"]),
        records[0],
    )
    session.refresh(shown)
    return shown.to_dict()


@app.patch("/results/{result_id}")
def set_submitter(
    result_id: int,
    submitter_index: int = Body(embed=True),
    session: Session = Depends(get_session),
):
    """Re-derive one record's report from a different row of its own transcription.

    No model call and no re-upload: the table was stored when the screenshot was
    read, so correcting who submitted it is pure selection over what is already there.
    """
    record = session.get(AnalysisResult, result_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"No result with id {result_id}.")
    if record.stats is None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This {record.game} result holds no transcribed table, "
                "so its report cannot be re-derived."
            ),
        )
    # New uploads already hold one sibling record per scorable player. Switching the
    # card should select that row rather than mutate one sibling into a duplicate.
    sibling = session.scalar(
        select(AnalysisResult).where(
            AnalysisResult.id != record.id,
            AnalysisResult.filename == record.filename,
            AnalysisResult.game == record.game,
            AnalysisResult.stats == record.stats,
            AnalysisResult.submitter_index == submitter_index,
        ).order_by(AnalysisResult.id.desc())
    )
    if sibling is not None:
        return sibling.to_dict()
    # A game that reads kills off unit cards credits the CHOSEN row's own grid. Both
    # grids are transcribed and each says which row it belongs to, so a record no
    # longer holds one army's kills to be handed to whoever is picked — and there is
    # no longer a team to be barred from choosing.
    kill_values = None
    kill_rows = None
    if record.game in derive.CARD_KILL_GAMES and record.panel is not None:
        kill_rows, kill_values = derive.card_kills_for(record.panel, submitter_index)
    try:
        report = derive.report_from_stats(
            record.stats, submitter_index, kill_values=kill_values, kill_rows=kill_rows
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    record.player = report["player"]
    record.kill_values = report["kill_values"]
    record.kill_rows = report["kill_rows"]
    record.enemy_deployed_values = report["enemy_deployed_values"]
    record.total_killed = report["total_killed"]
    record.total_deployed = report["total_deployed"]
    record.submitter_index = submitter_index
    session.commit()
    session.refresh(record)
    return record.to_dict()


@app.get("/results")
def results(session: Session = Depends(get_session)):
    rows = session.scalars(
        select(AnalysisResult).order_by(AnalysisResult.created_at.desc())
    ).all()
    return [row.to_dict() for row in rows]
