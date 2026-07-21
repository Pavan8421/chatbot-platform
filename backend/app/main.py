import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import engine
from app.middleware.request_id import RequestIdMiddleware

# Import models so metadata is registered before create_all.
import app.models  # noqa: F401


logger = logging.getLogger(__name__)


def init_db() -> None:
    """Create missing tables from SQLAlchemy models (no Alembic)."""
    logger.info("Initializing database schema")
    Base.metadata.create_all(bind=engine)
    # create_all does not add columns to existing tables.
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                ALTER TABLE conversation_files
                ADD COLUMN IF NOT EXISTS message_id UUID
                REFERENCES messages(id) ON DELETE SET NULL
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_conversation_files_message_id
                ON conversation_files (message_id)
                """
            )
        )
    logger.info("Database schema initialized")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Application startup")
    try:
        init_db()
    except Exception:
        logger.exception("Application startup failed")
        raise
    logger.info("Application startup complete")
    try:
        yield
    finally:
        logger.info("Application shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, log_format=settings.log_format)

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
