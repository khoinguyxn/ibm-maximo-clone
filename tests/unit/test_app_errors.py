import json
from typing import cast

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.common.errors import Error
from app.http_errors import error_response
from app.main import create_app

DATABASE_URL = "postgresql+psycopg://unused:unused@127.0.0.1:1/unused"


class Payload(BaseModel):
    count: int


def build_test_app() -> FastAPI:
    app = create_app(database_url=DATABASE_URL)

    @app.post("/_test/validate")
    def validate(payload: Payload) -> dict[str, int]:
        return {"count": payload.count}

    @app.get("/_test/boom")
    def boom() -> None:
        raise RuntimeError("kaboom")

    return app


def test_error_response_returns_status_and_body() -> None:
    response = error_response(Error("NOT_FOUND", "missing", 404))

    assert response.status_code == 404
    assert json.loads(bytes(response.body)) == {"code": "NOT_FOUND", "message": "missing"}


def test_registered_validation_handler_returns_invalid_input_envelope() -> None:
    # Starlette types TestClient against uninstalled httpx2 under TYPE_CHECKING; tests use httpx.
    client = cast(httpx.Client, TestClient(build_test_app()))

    response = client.post("/_test/validate", json={"count": "not-an-int"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "INVALID_INPUT"
    assert isinstance(body["message"], str) and body["message"]


def test_registered_unexpected_exception_handler_returns_internal_error_envelope() -> None:
    client = cast(httpx.Client, TestClient(build_test_app(), raise_server_exceptions=False))

    response = client.get("/_test/boom")

    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "Unexpected internal error.",
    }
