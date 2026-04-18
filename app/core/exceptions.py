"""
RFC 7807 Exception Handlers.
Maps FastAPI & domain exceptions to standardized Problem Detail responses.
"""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas.common import ProblemDetail
from app.services.auth_service import AuthServiceError

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content=ProblemDetail(
                type=f"https://api.edulearn.com/errors/{exc.status_code}",
                title=exc.detail if isinstance(exc.detail, str) else "HTTP Error",
                status=exc.status_code,
                detail=exc.detail if isinstance(exc.detail, str) else None,
                instance=request.url.path,
            ).model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        errors = [
            {
                "field": ".".join(str(loc) for loc in err["loc"] if loc != "body"),
                "message": err["msg"],
                "code": err.get("type"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=ProblemDetail(
                type="https://api.edulearn.com/errors/validation-error",
                title="Validation Error",
                status=422,
                detail="Request body or parameters failed validation",
                instance=request.url.path,
                errors=errors,
            ).model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    @app.exception_handler(AuthServiceError)
    async def auth_service_exception_handler(request: Request, exc: AuthServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content=ProblemDetail(
                type=f"https://api.edulearn.com/errors/{exc.status_code}",
                title=f"{exc.__class__.__name__.replace('Error', '')} Error",
                status=exc.status_code,
                detail=exc.message,
                instance=request.url.path,
                errors=exc.detail if exc.detail else None,
            ).model_dump(mode="json", by_alias=True, exclude_none=True),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled application exception")
        return JSONResponse(
            status_code=500,
            content=ProblemDetail(
                type="https://api.edulearn.com/errors/internal-server-error",
                title="Internal Server Error",
                status=500,
                detail="An unexpected error occurred. Please try again later.",
                instance=request.url.path,
            ).model_dump(mode="json", by_alias=True, exclude_none=True),
        )
