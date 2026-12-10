"""QuickKart Compare API — app factory, router registration, CORS and the
standard error-shape handlers."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .core.config import settings
from .core.errors import ApiError, error_body
from .routers import (
    addresses,
    admin,
    auth,
    cart,
    catalog,
    compare,
    delivery,
    favourites,
    orders,
    payments,
    recommendations,
    scraper,
    vendor,
)

_HTTP_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
}


def create_app() -> FastAPI:
    app = FastAPI(title="QuickKart Compare API", version="0.1.0")

    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        # No endpoint accepts uploads or large documents; a ~2 MB
        # body used to sail through (final deep-dive C-1). Refuse
        # oversized bodies up front with the standard error shape.
        length = request.headers.get("content-length")
        if length is not None and length.isdigit() and int(length) > 1_048_576:
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content=error_body(
                    "payload_too_large", "Request body exceeds the 1 MB limit"
                ),
            )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        # CORS_ORIGINS env (comma-separated); the code default is the
        # production frontend origin + local dev origins — never "*"
        # (red-team F-07/D-8: fail closed if the env var is lost).
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status_code, content=error_body(exc.code, exc.message)
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        return JSONResponse(
            status_code=exc.status_code, content=error_body(code, message)
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        message = first.get("msg", "Validation failed")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_body("validation_error", message),
        )

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    @app.get("/", tags=["meta"])
    def root():
        return {"name": "QuickKart Compare API", "docs": "/docs", "health": "/health"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(addresses.router, prefix="/api/v1")
    app.include_router(catalog.router, prefix="/api/v1")
    app.include_router(compare.router, prefix="/api/v1")
    app.include_router(cart.router, prefix="/api/v1")
    app.include_router(orders.router, prefix="/api/v1")
    app.include_router(payments.router, prefix="/api/v1")
    app.include_router(vendor.router, prefix="/api/v1")
    app.include_router(delivery.router, prefix="/api/v1")
    app.include_router(favourites.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")
    app.include_router(scraper.router, prefix="/api/v1")
    app.include_router(recommendations.router, prefix="/api/v1")
    return app


app = create_app()
