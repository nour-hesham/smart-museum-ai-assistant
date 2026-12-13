"""Application exceptions, request tracing, and safe FastAPI error envelopes."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


class ApplicationServiceError(RuntimeError):
    """A controlled API failure with a stable public error envelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details or {}


class FeatureNotReadyError(ApplicationServiceError):
    """Raised when a frozen API contract exists but its engine is not enabled."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        target_mission: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged_details = {
            "target_mission": target_mission,
            **(details or {}),
        }
        super().__init__(
            status_code=503,
            code=code,
            message=message,
            retryable=retryable,
            details=merged_details,
        )
        self.target_mission = target_mission


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Assign one safe request identifier and return it in every response."""

    async def dispatch(self, request: Request, call_next):
        supplied = request.headers.get("X-Request-ID", "").strip()
        try:
            request_id = str(UUID(supplied)) if supplied else str(uuid4())
        except ValueError:
            request_id = str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", uuid4()))


def _error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    retryable: bool,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            retryable=retryable,
            request_id=_request_id(request),
            details=details or None,
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(mode="json"),
        headers={"X-Request-ID": _request_id(request)},
    )


def register_error_handlers(app: FastAPI) -> None:
    """Register safe, stable errors without exposing traces or local paths."""

    @app.exception_handler(ApplicationServiceError)
    async def application_service_error_handler(
        request: Request,
        exc: ApplicationServiceError,
    ) -> JSONResponse:
        return _error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            retryable=exc.retryable,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        safe_errors = [
            {
                "field": ".".join(str(value) for value in error.get("loc", [])[1:]),
                "message": error.get("msg", "Invalid value."),
            }
            for error in exc.errors()
        ]
        return _error_response(
            request=request,
            status_code=422,
            code="request_validation_failed",
            message="The request contains invalid or missing information.",
            retryable=False,
            details={"errors": safe_errors},
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code") or f"http_{exc.status_code}")
            message = str(exc.detail.get("message") or "The request could not be completed.")
            retryable = bool(exc.detail.get("retryable", exc.status_code >= 500))
            details = exc.detail.get("details")
        else:
            code = f"http_{exc.status_code}"
            message = str(exc.detail or "The request could not be completed.")
            retryable = exc.status_code >= 500
            details = None
        return _error_response(
            request=request,
            status_code=exc.status_code,
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled API error request_id=%s", _request_id(request), exc_info=exc)
        return _error_response(
            request=request,
            status_code=500,
            code="internal_server_error",
            message="The service encountered an unexpected problem. Please try again.",
            retryable=True,
        )
