from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, settings
from .database import Base, SessionLocal, engine
from .hospital_migrations import migrate_hospital_schema
from .user_migrations import migrate_user_profile_schema
from .routers import (
    analytics_router,
    assignments_router,
    assistant_router,
    auth_router,
    hospital_applications_router,
    leads_router,
    notifications_router,
    opportunities_router,
    settings_router,
    users_router,
)
from .seed import seed_database
from .services.scoring_engine import get_ml_model

FRONTEND_DIST_DIR = BASE_DIR.parent / "frontend" / "dist"
FALLBACK_STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    migrate_user_profile_schema(engine)
    migrate_hospital_schema(engine)
    get_ml_model()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Powered Lead Qualification, Intelligent Assignment and Opportunity Acceleration for the Life Sciences & Pharmaceutical Industry",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router, prefix="/api")
app.include_router(hospital_applications_router.router, prefix="/api")
app.include_router(leads_router.router, prefix="/api")
app.include_router(assignments_router.router, prefix="/api")
app.include_router(opportunities_router.router, prefix="/api")
app.include_router(assistant_router.router, prefix="/api")
app.include_router(analytics_router.router, prefix="/api")
app.include_router(notifications_router.router, prefix="/api")
app.include_router(users_router.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")


@app.get("/api/health")
def health_check():
    ui_mode = "vite-dist" if (FRONTEND_DIST_DIR / "index.html").exists() else "unified-built-in"
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ui_mode": ui_mode,
    }


# Serve built React/Vite assets if present
if (FRONTEND_DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_merged_frontend(full_path: str):
    """Serve merged frontend UI from FastAPI (Vite dist if built, otherwise built-in unified SPA)."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API endpoint not found")

    if (FRONTEND_DIST_DIR / "index.html").exists():
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve())):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")

    return FileResponse(FALLBACK_STATIC_DIR / "index.html")
