import logging

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


logger = logging.getLogger(__name__)


def register_exception_handlers(app):
    """Register all custom exception handlers with the application."""

    # 1. HTTP Exceptions (400, 401, 403, 404, etc.) -> Clean JSON
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "status_code": exc.status_code,
                "detail": exc.detail,
                "path": str(request.url.path),
            },
            headers=exc.headers,
        )

    # 2. Pydantic Validation Errors (422) -> Clean JSON
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        errors = []
        for error in exc.errors():
            errors.append(
                {
                    "field": ".".join(str(loc) for loc in error.get("loc", [])),
                    "message": error.get("msg"),
                    "type": error.get("type"),
                }
            )

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "status_code": 422,
                "detail": "Validation failed",
                "errors": errors,
                "path": str(request.url.path),
            },
        )

    # 3. Unexpected / Internal Server Errors (500) -> Clean JSON
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled application error type=%s method=%s path=%s",
            type(exc).__name__,
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "status_code": 500,
                "detail": "Internal Server Error. Please try again later.",
                "path": str(request.url.path),
            },
        )
