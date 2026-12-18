"""Consistent HTTP exception formatting and error handlers for DBES API."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class DBESError(HTTPException):
    """Domain-specific structured API exception."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message_en: str,
        message_hi: str | None = None,
        details: dict | list | None = None,
    ) -> None:
        self.code = code
        self.message_en = message_en
        self.message_hi = message_hi or message_en
        self.details = details
        super().__init__(
            status_code=status_code,
            detail={
                "code": code,
                "message": message_en,
                "message_en": message_en,
                "message_hi": self.message_hi,
                "details": details,
            },
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON error envelopes across all routes."""

    @app.exception_handler(DBESError)
    async def dbes_error_handler(request: Request, exc: DBESError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message_en,
                    "message_en": exc.message_en,
                    "message_hi": exc.message_hi,
                    "details": exc.details,
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": detail.get("code", f"http_{exc.status_code}"),
                    "message": detail.get("message", str(exc.detail)),
                    "message_en": detail.get("message_en", detail.get("message", str(exc.detail))),
                    "message_hi": detail.get("message_hi", detail.get("message", str(exc.detail))),
                    "details": detail.get("details"),
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Input validation failed.",
                    "message_en": "Input validation failed.",
                    "message_hi": "इनपुट सत्यापन विफल रहा।",
                    "details": exc.errors(),
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )
