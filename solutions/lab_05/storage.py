from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime
from pathlib import Path

from .exceptions import StorageError
from .models import Course, Laboratory, Student, Submission


class JsonStorage:
    """Атомарное сохранение/загрузка состояния курса."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def to_dict(self, course: Course) -> dict:
        return {
            "students": [
                {
                    "student_id": s.student_id,
                    "full_name": s.full_name,
                    "group": s.group,
                    "registered_at": s.registered_at.isoformat(),
                    "is_active": s.is_active,
                }
                for s in course.students.values()
            ],
            "labs": [
                {
                    "lab_id": lab.lab_id,
                    "title": lab.title,
                    "description": lab.description,
                    "max_score": lab.max_score,
                    "deadline": lab.deadline.isoformat(),
                    "tags": sorted(lab.tags),
                }
                for lab in course.labs.values()
            ],
            "submissions": [
                {
                    "student_id": s.student_id,
                    "laboratory_id": s.laboratory_id,
                    "attempt": s.attempt,
                    "score": s.score,
                    "submitted_at": s.submitted_at.isoformat(),
                    "comment": s.comment,
                    "status": s.status,
                    "max_score": s.max_score,
                }
                for s in course.submissions
            ],
        }

    def save(self, course: Course) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = self.to_dict(course)
            fd, tmp = tempfile.mkstemp(
                dir=self.path.parent, prefix=".ct-", suffix=".tmp"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
            except Exception:
                if os.path.exists(tmp):
                    os.unlink(tmp)
                raise
        except OSError as e:
            raise StorageError(f"не удалось сохранить состояние: {e}") from e

    def load(self, course: Course) -> None:
        if not self.path.exists():
            return
        try:
            with self.path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise StorageError(f"не удалось загрузить состояние: {e}") from e

        for sd in data.get("students", []):
            student = Student(sd["student_id"], sd["full_name"], sd["group"])
            student.registered_at = datetime.fromisoformat(sd["registered_at"])
            student.is_active = bool(sd.get("is_active", True))
            course.students[student.student_id] = student

        for ld in data.get("labs", []):
            lab = Laboratory(
                ld["lab_id"],
                ld["title"],
                ld.get("description", ""),
                ld["max_score"],
                date.fromisoformat(ld["deadline"]),
                set(ld.get("tags", [])),
            )
            course.labs[lab.lab_id] = lab

        for sub in data.get("submissions", []):
            s = Submission(
                student_id=sub["student_id"],
                laboratory_id=sub["laboratory_id"],
                attempt=sub["attempt"],
                score=sub["score"],
                submitted_at=datetime.fromisoformat(sub["submitted_at"]),
                comment=sub.get("comment", ""),
                status=sub.get("status", "submitted"),
                max_score=sub.get("max_score", 100.0),
            )
            course.submissions.append(s)


class Transaction:
    """Контекстный менеджер транзакции: откат при ошибке."""

    def __init__(self, course: Course) -> None:
        self.course = course
        self._snapshot = None

    def __enter__(self) -> "Transaction":
        self._snapshot = self.course.create_snapshot()
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is not None and self._snapshot is not None:
            self.course.restore_snapshot(self._snapshot)
        return False