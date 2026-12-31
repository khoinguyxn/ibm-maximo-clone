import logging
from collections.abc import Callable
from functools import wraps

from app.common.errors import Error
from app.common.result import Result

logger = logging.getLogger(__name__)


def logged[**P, T](
    method: Callable[P, Result[T, Error]],
) -> Callable[P, Result[T, Error]]:
    @wraps(method)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> Result[T, Error]:
        result = method(*args, **kwargs)
        error = result.error
        if error is not None:
            logger.warning(
                "handler %s rejected: code=%s status=%s",
                wrapper.__qualname__,
                error.code,
                error.http_status,
            )
        return result

    return wrapper
