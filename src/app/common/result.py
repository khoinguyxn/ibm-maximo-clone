from dataclasses import dataclass
from typing import Never


@dataclass(frozen=True, slots=True)
class Result[T, E]:
    value: T | None
    error: E | None

    @staticmethod
    def ok[U, F = Never](value: U) -> Result[U, F]:
        return Result(value=value, error=None)

    @staticmethod
    def err[F, U = Never](error: F) -> Result[U, F]:
        return Result(value=None, error=error)

    @property
    def is_ok(self) -> bool:
        return self.error is None
