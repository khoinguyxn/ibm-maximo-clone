from typing import Protocol

from app.common.errors import Error
from app.common.result import Result


class CommandHandler[**P, T](Protocol):
    def handle(self, *args: P.args, **kwargs: P.kwargs) -> Result[T, Error]: ...


class QueryHandler[**P, T](Protocol):
    def handle(self, *args: P.args, **kwargs: P.kwargs) -> Result[T, Error]: ...
