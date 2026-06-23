from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .errors import install_error_handlers
from .logging_setup import configure_logging
from .middleware import RequestIdMiddleware, SecurityHeadersMiddleware, SimpleRateLimitMiddleware
from .routers.achievements import router as achievements_router
from .routers.admin import router as admin_router
from .routers.auth import router as auth_router
from .routers.blocks import router as blocks_router
from .routers.debug import router as debug_router
from .routers.history import router as history_router
from .routers.learning import router as learning_router
from .routers.me import router as me_router
from .routers.ratings import router as ratings_router
from .routers.social import router as social_router
from .routers.tasks import router as tasks_router
from .routers.teacher import router as teacher_router


configure_logging(settings.log_level)
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting app env=%s db=%s", settings.app_env, settings.db_url)
    init_db()
    log.info("DB initialized")
    yield


app = FastAPI(title="Volter Backend", version="1.0.0", lifespan=lifespan)

app.add_middleware(RequestIdMiddleware)
app.add_middleware(SimpleRateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "volter-backend",
        "env": settings.app_env,
        "version": app.version,
    }


app.include_router(debug_router, prefix="/api/_debug", tags=["debug"])
app.include_router(admin_router, prefix="/api/admin", tags=["admin"])
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(me_router, prefix="/api", tags=["me"])
app.include_router(blocks_router, prefix="/api/blocks", tags=["blocks"])
app.include_router(achievements_router, prefix="/api/achievements", tags=["achievements"])
app.include_router(history_router, prefix="/api/history", tags=["history"])
app.include_router(learning_router, prefix="/api/learning", tags=["learning"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(ratings_router, prefix="/api/ratings", tags=["ratings"])
app.include_router(social_router, prefix="/api/social", tags=["social"])
app.include_router(teacher_router, prefix="/api/teacher", tags=["teacher"])

if settings.frontend_dir:
    frontend_path = os.path.abspath(settings.frontend_dir)
    if os.path.isdir(frontend_path):
        app.mount("/static", StaticFiles(directory=frontend_path), name="static")

        @app.get("/")
        def root_index():
            index_file = os.path.join(frontend_path, "index.html")
            if os.path.exists(index_file):
                return FileResponse(index_file)
            return JSONResponse(
                status_code=404,
                content={"error": "index.html not found in FRONTEND_DIR"},
            )

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str):
            if full_path.startswith("api/") or full_path.startswith("static/"):
                raise HTTPException(status_code=404, detail="Not found")
            index_file = os.path.join(frontend_path, "index.html")
            if os.path.exists(index_file):
                return FileResponse(index_file)
            return JSONResponse(
                status_code=404,
                content={"error": "index.html not found in FRONTEND_DIR"},
            )
