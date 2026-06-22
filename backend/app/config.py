from __future__ import annotations

import os
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

_APP_ENV = os.getenv("APP_ENV", "dev")


def _as_bool(v: str, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


def _env_bool(name: str, *, dev_default: bool, prod_default: bool) -> bool:
    default = prod_default if _APP_ENV.lower() == "prod" else dev_default
    return _as_bool(os.getenv(name), default)


class Settings(BaseModel):
    # app
    app_env: str = _APP_ENV  # dev|prod
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()
    secret_key: str = os.getenv("SECRET_KEY", "dev-secret-change-me")

    # server
    host: str = os.getenv("BACKEND_HOST", "127.0.0.1")
    port: int = int(os.getenv("BACKEND_PORT", "8000"))

    # cors
    cors_origins: list[str] = os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500"
    ).split(",")

    # static frontend (optional)
    frontend_dir: str | None = os.getenv("FRONTEND_DIR") or None
    # S3-compatible video storage. In docker-compose this points to MinIO.
    s3_endpoint_url: str = os.getenv("S3_ENDPOINT_URL", "http://127.0.0.1:9000")
    s3_public_base_url: str = os.getenv("S3_PUBLIC_BASE_URL", "http://127.0.0.1:9000")
    s3_access_key: str = os.getenv("S3_ACCESS_KEY", "volter")
    s3_secret_key: str = os.getenv("S3_SECRET_KEY", "volter-secret")
    s3_bucket_videos: str = os.getenv("S3_BUCKET_VIDEOS", "volter-videos")
    s3_region: str = os.getenv("S3_REGION", "us-east-1")
    max_video_upload_bytes: int = int(os.getenv("MAX_VIDEO_UPLOAD_BYTES", str(250 * 1024 * 1024)))
    allowed_video_content_types: list[str] = [
        x.strip()
        for x in os.getenv("ALLOWED_VIDEO_CONTENT_TYPES", "video/mp4,video/webm,video/ogg,video/quicktime").split(",")
        if x.strip()
    ]

    # db
    db_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/volter.db")
    db_echo: bool = _as_bool(os.getenv("DB_ECHO", "false"))
    auto_create_schema: bool = _env_bool("AUTO_CREATE_SCHEMA", dev_default=True, prod_default=False)

    # seeds (обычно включены в dev, выключены в prod)
    seed_test_users: bool = _env_bool("SEED_TEST_USERS", dev_default=True, prod_default=False)
    seed_content: bool = _env_bool("SEED_CONTENT", dev_default=True, prod_default=False)

    # cookies
    session_cookie_name: str = os.getenv("SESSION_COOKIE_NAME", "volter_session")
    cookie_secure: bool = _as_bool(os.getenv("COOKIE_SECURE", "false"))
    cookie_samesite: str = os.getenv("COOKIE_SAMESITE", "lax")  # lax|strict|none

    # rate limit (auth)
    auth_rate_limit_count: int = int(os.getenv("AUTH_RATE_LIMIT_COUNT", "10"))
    auth_rate_limit_window_sec: int = int(os.getenv("AUTH_RATE_LIMIT_WINDOW_SEC", "60"))

    @property
    def is_prod(self) -> bool:
        return self.app_env.lower() == "prod"


settings = Settings()
