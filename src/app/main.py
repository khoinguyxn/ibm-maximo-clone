import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.clock import Clock, SystemClock
from app.common.errors import unhandled_exception_handler, validation_exception_handler


def create_app(*, database_url: str | None = None, clock: Clock | None = None) -> FastAPI:
    engine = create_engine(
        os.environ["DATABASE_URL"] if database_url is None else database_url,
        isolation_level="READ COMMITTED",
        pool_pre_ping=True,
    )
    app = FastAPI(title="Contract Release Service")
    app.state.engine = engine
    app.state.session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    app.state.clock = SystemClock() if clock is None else clock
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    return app
