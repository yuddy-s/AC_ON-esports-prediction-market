import logging

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base, engine, get_session
from app.fixture_api import router as fixture_router
from app.indexed_api import router as indexed_router
from app.m4_api import router as m4_router
from app.models import SampleMatch
from app.schemas import HealthResponse, SampleMatchRead

settings = get_settings()
logger = logging.getLogger(__name__)


def _frontend_origins(origin: str) -> list[str]:
    """Treat localhost and 127.0.0.1 as equivalent only for local dev."""
    origins = {origin}
    if "localhost" in origin:
        origins.add(origin.replace("localhost", "127.0.0.1"))
    elif "127.0.0.1" in origin:
        origins.add(origin.replace("127.0.0.1", "localhost"))
    return sorted(origins)

app = FastAPI(
    title="AC_ON Backend",
    description="FastAPI reads for non-authoritative indexed Ethereum projections.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_frontend_origins(settings.frontend_origin),
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(indexed_router)
app.include_router(m4_router)
app.include_router(fixture_router)


@app.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Database unavailable"}},
)
def health(response: Response, session: Session = Depends(get_session)) -> HealthResponse:
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("Database readiness check failed (%s)", type(exc).__name__)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status="degraded",
            database="unavailable",
            message="Database is temporarily unavailable.",
        )

    return HealthResponse(
        status="ok",
        database="available",
        message="Backend and database connection are healthy.",
    )


@app.get(
    "/api/sample-matches",
    response_model=list[SampleMatchRead],
    deprecated=True,
    description="Milestone 2 fake fallback data. Use /api/markets for indexed on-chain projections.",
)
def list_sample_matches(session: Session = Depends(get_session)) -> list[SampleMatch]:
    statement = select(SampleMatch).order_by(SampleMatch.start_time)
    return list(session.scalars(statement).all())


@app.get(
    "/api/sample-matches/{slug}",
    response_model=SampleMatchRead,
    deprecated=True,
    description="Milestone 2 fake fallback data. Use /api/markets/{market_id} for indexed projections.",
)
def get_sample_match(slug: str, session: Session = Depends(get_session)) -> SampleMatch:
    match = session.get(SampleMatch, slug)
    if match is None:
        raise HTTPException(status_code=404, detail="Sample match not found")
    return match


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)
