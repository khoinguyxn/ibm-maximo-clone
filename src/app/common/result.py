from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Result[T, E]:
    value: T | None
    error: E | None

    @classmethod
    def ok(cls, value: T) -> Result[T, E]:
        return cls(value=value, error=None)

    @classmethod
    def err(cls, error: E) -> Result[T, E]:
        return cls(value=None, error=error)

    @property
    def is_ok(self) -> bool:
        return self.error is None
