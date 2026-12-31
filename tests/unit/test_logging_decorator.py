import logging

from pytest import LogCaptureFixture

from app.common.errors import Error
from app.common.logging import logged
from app.common.result import Result


class Handler:
    @logged
    def handle(self) -> Result[int, Error]:
        return Result.err(Error("BMXAA3229E", "over", 422))


def test_logged_logs_rejection_code_and_status(caplog: LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        result: Result[int, Error] = Handler().handle()
    assert not result.is_ok
    assert result.error == Error("BMXAA3229E", "over", 422)
    assert "BMXAA3229E" in caplog.text
    assert "422" in caplog.text
