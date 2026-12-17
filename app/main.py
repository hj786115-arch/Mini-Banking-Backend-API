import logging

import sentry_sdk
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import models
from app.config.settings import settings
from app.db.session import engine
from app.routes import auth, accounts, transactions, webhook, branches, admin
from app.handlers.exception_handler import register_exception_handlers


logger = logging.getLogger(__name__)

app = FastAPI(title="Mini Banking API")


if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        send_default_pii=False,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
    )


# ==========================================================
# CORS CONFIGURATION
# ==========================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================================
# EXCEPTION HANDLERS
# ==========================================================
register_exception_handlers(app)


# ==========================================================
# HEALTH CHECK
# ==========================================================
@app.get("/", tags=["Health Check"])
def health_check():
    return {"message": "Banking API is running"}


@app.get("/health/live", tags=["Health Check"])
def liveness_check():
    return {"status": "ok"}


@app.get("/health/ready", tags=["Health Check"])
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.error(
            "Readiness check failed with database error type %s",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable",
        ) from exc

    return {"status": "ready"}


# ==========================================================
# ROUTERS
# ==========================================================
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)
app.include_router(webhook.router)
app.include_router(branches.router)
app.include_router(admin.router)
