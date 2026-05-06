from __future__ import annotations

import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import init_db
from .logging_setup import configure_logging
from .middleware import RequestIdMiddleware, SecurityHeadersMiddleware, SimpleRateLimitMiddleware
from .errors import install_error_handlers

# Routers (из предыдущих шагов)
from .routers.debug import router as debug_router
from .routers.auth import router as auth_router
from .routers.me import router as me_router
from .routers.blocks import router as blocks_router
from .routers.achievements import router as achievements_router
from .routers.history import router as history_router
from .routers.learning import router as learning_router


configure_logging(settings.log_level)
log = logging.getLogger("app")

app = FastAPI(title="Papirus Backend", version="0.6.0")

# Middlewares: request_id -> rate limit -> security headers
app.add_middleware(RequestIdMiddleware)
app.add_middleware(SimpleRateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# CORS (на dev обычно нужно)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)


@app.on_event("startup")
def _startup():
    log.info("Starting app env=%s db=%s", settings.app_env, settings.db_url)
    init_db()
    log.info("DB initialized")


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "papirus-backend",
        "env": settings.app_env,
        "version": app.version,
    }


# API routers
app.include_router(debug_router, prefix="/api/_debug", tags=["debug"])
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(me_router, prefix="/api", tags=["me"])
app.include_router(blocks_router, prefix="/api/blocks", tags=["blocks"])
app.include_router(achievements_router, prefix="/api/achievements", tags=["achievements"])
app.include_router(history_router, prefix="/api/history", tags=["history"])
app.include_router(learning_router, prefix="/api/learning", tags=["learning"])


# Optional: serve frontend as static (удобно, чтобы не было CORS вообще)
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
