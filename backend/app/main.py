"""FastAPI application entrypoint.

Phase 0: health + root routes and CORS only. Routers for tournaments, rosters,
matches, extraction, and standings are added in later phases.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import live, matches, scoring_schemes, tournaments

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scoring_schemes.router)
app.include_router(tournaments.router)
app.include_router(matches.router)
app.include_router(live.router)

# Serve locally-stored screenshots (no-op when using the Supabase backend).
if settings.storage_backend == "local":
    media_root = Path(settings.local_storage_dir)
    media_root.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=media_root), name="media")


@app.get("/health", tags=["meta"])
def health() -> dict:
    """Liveness probe used by docker-compose and the frontend shell."""
    return {
        "status": "ok",
        "service": "score-tracker-api",
        "version": app.version,
        "environment": settings.environment,
    }


@app.get("/", tags=["meta"])
def root() -> dict:
    return {
        "message": "Esports Score & Standings Tracker API",
        "docs": "/docs",
        "health": "/health",
    }
