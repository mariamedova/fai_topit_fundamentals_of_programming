class CourseTrackerError(Exception):
    """Базовое исключение CourseTracker."""


class ValidationError(CourseTrackerError):
    """Нарушение инварианта модели."""


class NotFoundError(CourseTrackerError):
    """Объект не найден."""


class DuplicateError(CourseTrackerError):
    """Попытка создать дубликат."""


class StorageError(CourseTrackerError):
    """Ошибка загрузки/сохранения."""

class ImportFileError(CourseTrackerError):
    """Ошибка при импорте файла."""