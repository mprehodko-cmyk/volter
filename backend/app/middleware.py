from __future__ import annotations

import time
import logging
from typing import Dict, Tuple

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from .logging_setup import request_id_ctx, new_request_id
from .config import settings

log = logging.getLogger("app.middleware")


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or new_request_id()
        token = request_id_ctx.set(rid)
        try:
            response: Response = await call_next(request)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            request_id_ctx.reset(token)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)

        # Базовые заголовки безопасности для API
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")

        # В проде можно включить HSTS (только если реально HTTPS)
        if settings.is_prod and settings.cookie_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

        return response


class SimpleRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Простейший in-memory rate limit.
    Важно: при нескольких воркерах лимит будет отдельный на процесс (Хуета конечно полная, но это норм для MVP).
    """

    def __init__(self, app):
        super().__init__(app)
        self._buckets: Dict[str, Tuple[float, int]] = {}
        self._count = settings.auth_rate_limit_count
        self._window = settings.auth_rate_limit_window_sec

        self._limited_prefixes = (
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/check-login",
        )

    def _client_ip(self, request: Request) -> str:
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            return xff.split(",")[0].strip()
        if request.client:
            return request.client.host
        return "unknown"

    def _should_limit(self, request: Request) -> bool:
        path = request.url.path
        return path.startswith(self._limited_prefixes)

    async def dispatch(self, request: Request, call_next):
        if not self._should_limit(request):
            return await call_next(request)

        ip = self._client_ip(request)
        key = f"{ip}:{request.url.path}"

        now = time.time()
        start, used = self._buckets.get(key, (now, 0))

        # окно истекло
        if now - start >= self._window:
            start, used = now, 0

        used += 1
        self._buckets[key] = (start, used)

        if used > self._count:
            retry_after = int(self._window - (now - start))
            rid = request_id_ctx.get("-")
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(max(retry_after, 1)), "X-Request-ID": rid},
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Try again later.",
                        "details": {"window_sec": self._window, "limit": self._count},
                        "request_id": rid,
                    }
                },
            )

        return await call_next(request)
