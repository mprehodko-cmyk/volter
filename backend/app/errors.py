dfrom __future__ import annotations

import logging
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from .logging_setup import request_id_ctx

log = logging.getLogger("app.errors")


def _err(code: str, message: str, request: Request, details=None, status_code: int = 400) -> JSONResponse:
    rid = request_id_ctx.get("-")
    payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": rid,
        }
    }
    return JSONResponse(status_code=status_code, content=payload)


def install_error_handlers(app) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return _err(
            code="http_error",
            message=str(exc.detail),
            request=request,
            details={"status_code": exc.status_code},
            status_code=exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return _err(
            code="validation_error",
            message="Request validation failed",
            request=request,
            details=exc.errors(),
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        log.exception("Unhandled exception: %s", exc)
        return _err(
            code="internal_error",
            message="Internal server error",
            request=request,
            details=None,
            status_code=HTTP_500_INTERNAL_SERVER_ERROR,
        )
