from __future__ import annotations

import os
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()


def _as_bool(v: str, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


class Settings(BaseModel):
    # app
    app_env: str = os.getenv("APP_ENV", "dev")  # dev|prod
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

    # db
    db_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/volter.db")
    db_echo: bool = _as_bool(os.getenv("DB_ECHO", "false"))
    auto_create_schema: bool = _as_bool(os.getenv("AUTO_CREATE_SCHEMA", "true"))

    # seeds (обычно включены в dev, выключены в prod)
    seed_test_users: bool = _as_bool(os.getenv("SEED_TEST_USERS", "true"))
    seed_content: bool = _as_bool(os.getenv("SEED_CONTENT", "true"))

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
