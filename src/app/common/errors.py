from dataclasses import dataclass

from fastapi import Request
from fastapi.responses import JSONResponse


@dataclass(frozen=True, slots=True)
class Error:
    code: str
    message: str
    http_status: int


def error_response(error: Error) -> JSONResponse:
    return JSONResponse(
        status_code=error.http_status,
        content={"code": error.code, "message": error.message},
    )


# Starlette types handlers as taking Exception; registered only for RequestValidationError.
async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"code": "INVALID_INPUT", "message": str(exc)},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return error_response(Error("INTERNAL_ERROR", "Unexpected internal error.", 500))
