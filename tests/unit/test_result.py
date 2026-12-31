from app.common.errors import Error
from app.common.result import Result


def test_ok_result_carries_value_and_no_error() -> None:
    result: Result[int, Error] = Result.ok(7)
    assert result.is_ok and result.value == 7 and result.error is None


def test_err_result_carries_error_and_no_value() -> None:
    error = Error(code="X", message="bad", http_status=422)
    result: Result[int, Error] = Result.err(error)
    assert not result.is_ok and result.value is None and result.error == error
