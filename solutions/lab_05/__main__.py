from __future__ import annotations

import logging
from pathlib import Path

from .cli import CLI
from .services import CourseService
from .storage import JsonStorage


def main() -> None:
    logging.basicConfig(
        filename="course_tracker.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        encoding="utf-8",
    )

    storage = JsonStorage(Path("state.json"))
    service = CourseService(storage=storage)
    try:
        service.load()
    except Exception as e:  # noqa: BLE001
        print(f"Ошибка загрузки состояния: {e}")

    CLI(service).run()


if __name__ == "__main__":
    main()