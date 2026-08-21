from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ocr
from .db import AnalysisResult, get_session, init_db

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Battle Results Parser", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/analyze")
async def analyze(file: UploadFile, session: Session = Depends(get_session)):
    data = await file.read()
    try:
        result = ocr.parse_image(data)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ocr.InvalidImageError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except (ocr.UnknownGameError, ocr.ExtractionError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    record = AnalysisResult(
        player="",
        filename=file.filename or "",
        game=result["game"],
        kill_values=result["kill_values"],
        kill_rows=result["kill_rows"],
        enemy_deployed_values=result["enemy_deployed_values"],
        total_killed=result["total_killed"],
        total_deployed=result["total_deployed"],
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record.to_dict()


@app.get("/results")
def results(session: Session = Depends(get_session)):
    rows = session.scalars(
        select(AnalysisResult).order_by(AnalysisResult.created_at.desc())
    ).all()
    return [row.to_dict() for row in rows]
