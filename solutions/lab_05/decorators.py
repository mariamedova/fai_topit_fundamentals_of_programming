from __future__ import annotations

import functools
import logging
import time
from typing import Callable, TypeVar

logger = logging.getLogger("course_tracker")

F = TypeVar("F", bound=Callable)


def logged(func: F) -> F:
    """Декоратор: пишет вызов и результат в лог."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        name = func.__qualname__
        logger.info("call %s", name)
        try:
            result = func(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            logger.exception("%s raised %s", name, exc)
            raise
        logger.info("%s -> %r", name, result)
        return result

    return wrapper  # type: ignore[return-value]


def timed(func: F) -> F:
    """Декоратор: измеряет время выполнения."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            logger.info("%s took %.4f s", func.__qualname__, elapsed)

    return wrapper  # type: ignore[return-value]