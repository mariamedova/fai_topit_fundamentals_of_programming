from __future__ import annotations

import csv
import json
import sys
import tracemalloc
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

from .decorators import logged
from .exceptions import CourseTrackerError
from .models import Course, Submission
from .storage import JsonStorage


class CourseService:
    """Сервисный слой: доменные операции, снимки, undo, отчёты."""

    def __init__(self, storage: JsonStorage | None = None) -> None:
        self.course = Course()
        self.storage = storage
        self._undo_stack: list = []
        self._snapshots: list = []

    # ---------- транзакции и undo ----------
    @contextmanager
    def _modifying(self):
        snapshot = self.course.create_snapshot()
        try:
            yield
        except Exception:
            self.course.restore_snapshot(snapshot)   # откат
            raise
        else:
            self._undo_stack.append(snapshot)        # undo-точка

    def undo(self) -> None:
        if not self._undo_stack:
            raise CourseTrackerError("нет изменений для отмены")
        self.course.restore_snapshot(self._undo_stack.pop())

    def snapshot_create(self) -> int:
        self._snapshots.append(self.course.create_snapshot())
        return len(self._snapshots)

    def snapshot_restore(self) -> None:
        if not self._snapshots:
            raise CourseTrackerError("нет снимков для восстановления")
        self.course.restore_snapshot(self._snapshots[-1])

    # ---------- сохранение ----------
    @logged
    def save(self) -> None:
        if self.storage:
            self.storage.save(self.course)

    @logged
    def load(self) -> None:
        if self.storage:
            self.storage.load(self.course)

    # ---------- студенты ----------
    @logged
    def add_student(self, student_id: str, full_name: str, group: str) -> None:
        with self._modifying():
            self.course.add_student(student_id, full_name, group)

    def deactivate_student(self, student_id: str) -> None:
        with self._modifying():
            self.course.deactivate_student(student_id)

    def activate_student(self, student_id: str) -> None:
        with self._modifying():
            self.course.activate_student(student_id)

    def list_students(self, sort_by: str = "name"):
        return self.course.list_students(sort_by)

    def get_student(self, student_id: str):
        return self.course.get_student(student_id)

    def search_students(self, query: str):
        return self.course.search_students(query)

    # ---------- лабораторные ----------
    @logged
    def add_lab(
        self,
        lab_id: str,
        title: str,
        description: str,
        max_score: float,
        deadline,
        tags: Iterable[str],
    ) -> None:
        with self._modifying():
            self.course.add_lab(lab_id, title, description, max_score, deadline, set(tags))

    def list_labs(self):
        return self.course.list_labs()

    def get_lab(self, lab_id: str):
        return self.course.get_lab(lab_id)

    def search_labs(self, query: str):
        return self.course.search_labs(query)

    # ---------- попытки ----------
    @logged
    def submit(
        self, student_id: str, lab_id: str, score: float, comment: str = ""
    ) -> Submission:
        with self._modifying():
            return self.course.submit(student_id, lab_id, score, comment)

    def accept_submission(self, student_id: str, lab_id: str, attempt: int) -> None:
        with self._modifying():
            self.course.accept_submission(student_id, lab_id, attempt)

    def reject_submission(
        self, student_id: str, lab_id: str, attempt: int, reason: str = ""
    ) -> None:
        with self._modifying():
            self.course.reject_submission(student_id, lab_id, attempt, reason)

    def history(self, student_id: str) -> list[Submission]:
        return sorted(
            self.course.submissions_of(student_id),
            key=lambda s: (s.laboratory_id, s.attempt),
        )

    # ---------- импорт / экспорт ----------
    def import_students_csv(self, path: str) -> tuple[int, list[tuple[int, str]]]:
        accepted, rejected = 0, []
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, 2):
                try:
                    self.add_student(
                        (row.get("student_id") or "").strip(),
                        (row.get("full_name") or "").strip(),
                        (row.get("group") or "").strip(),
                    )
                    accepted += 1
                except CourseTrackerError as e:
                    rejected.append((i, str(e)))
        return accepted, rejected

    def import_submissions_csv(self, path: str) -> tuple[int, list[tuple[int, str]]]:
        accepted, rejected = 0, []
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader, 2):
                try:
                    sid = (row.get("student_id") or "").strip()
                    lid = (row.get("laboratory_id") or "").strip()
                    score = float(row["score"])
                    attempt_raw = row.get("attempt")
                    attempt = int(attempt_raw) if attempt_raw else None
                    when = row.get("submitted_at")
                    submitted_at = (
                        datetime.fromisoformat(when) if when else datetime.now()
                    )
                    comment = row.get("comment") or ""
                    status = row.get("status") or "submitted"
                    with self._modifying():
                        self.course.add_submission_record(
                            sid, lid, attempt, score, submitted_at, comment, status
                        )
                    accepted += 1
                except Exception as e:  # noqa: BLE001
                    rejected.append((i, str(e)))
        return accepted, rejected

    def export_json(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = self.storage.to_dict(self.course) if self.storage else self._to_dict()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def export_csv(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                ["student_id", "laboratory_id", "attempt", "score",
                 "submitted_at", "comment", "status"]
            )
            for s in self.course.submissions:
                w.writerow(
                    [s.student_id, s.laboratory_id, s.attempt, s.score,
                     s.submitted_at.isoformat(), s.comment, s.status]
                )

    def _to_dict(self) -> dict:
        # дублирует JsonStorage.to_dict, чтобы export работал без storage
        return JsonStorage("__unused__").to_dict(self.course)

    # ---------- отчёты ----------
    def report_student(self, student_id: str) -> str:
        st = self.course.get_student(student_id)
        accepted = {
            s.laboratory_id
            for s in self.course.submissions_of(student_id)
            if s.status == "accepted"
        }
        total = len(self.course.labs)
        best = self.course.best_score(student_id) or 0.0
        avg = self.course.average_score(student_id)
        return "\n".join(
            [
                st.full_name,
                f"Выполнено работ: {len(accepted)}/{total}",
                f"Лучший результат: {best:.2f}",
                f"Средний результат: {avg:.2f}",
            ]
        )

    def _group_report_lines(self):
        """Генератор строк отчёта по группе — единый источник для отчёта и профиля."""
        for st, avg in self.course.ranking():
            yield f"{st.student_id}  {st.full_name}  avg={avg:.2f}"

    def report_group(self) -> str:
        return "\n".join(self._group_report_lines()) or "нет данных"

    def report_lab(self, lab_id: str) -> str:
        lab = self.course.get_lab(lab_id)
        scores = [s.score for s in self.course.submissions if s.laboratory_id == lab_id]
        if not scores:
            return f"{lab.title}: нет попыток"
        buckets = {"0-49": 0, "50-69": 0, "70-84": 0, "85-100": 0}
        for sc in scores:
            if sc < 50:
                buckets["0-49"] += 1
            elif sc < 70:
                buckets["50-69"] += 1
            elif sc < 85:
                buckets["70-84"] += 1
            else:
                buckets["85-100"] += 1
        lines = [
            f"{lab.title} ({lab.lab_id})",
            f"Попыток: {len(scores)}",
            f"Средний: {sum(scores) / len(scores):.2f}",
            f"Лучший: {max(scores):.2f}",
            f"Худший: {min(scores):.2f}",
            "Распределение:",
        ]
        lines += [f"  {k}: {v}" for k, v in buckets.items()]
        return "\n".join(lines)

    def report_missing(self) -> str:
        lines = []
        for st in self.course.list_students():
            missing = self.course.missing_labs(st.student_id)
            if missing:
                ids = ", ".join(lab.lab_id for lab in missing)
                lines.append(f"{st.student_id} {st.full_name}: {ids}")
        return "\n".join(lines) or "все работы сданы"

    def top(self, n: int) -> list[str]:
        ranked = self.course.ranking()
        if not ranked:
            return []
        if n >= len(ranked):
            selected = ranked
        else:
            threshold = ranked[n - 1][1]
            selected = [(st, avg) for st, avg in ranked if avg >= threshold]
        return [f"{i}. {st.full_name} — {avg:.2f}"
                for i, (st, avg) in enumerate(selected, 1)]

    # ---------- память ----------
    def memory_report(self) -> str:
        if not tracemalloc.is_tracing():
            tracemalloc.start()
        cur, peak = tracemalloc.get_traced_memory()
        c = self.course
        return "\n".join(
            [
                f"Студенты: {len(c.students)}",
                f"Работы: {len(c.labs)}",
                f"Попытки: {len(c.submissions)}",
                f"Размер students dict: {sys.getsizeof(c.students)} байт",
                f"Размер labs dict: {sys.getsizeof(c.labs)} байт",
                f"Размер submissions list: {sys.getsizeof(c.submissions)} байт",
                f"Текущая память: {cur / 1024:.2f} KiB",
                f"Пиковая память: {peak / 1024:.2f} KiB",
            ]
        )

    def memory_profile(self) -> str:
        as_list = list(self._group_report_lines())     # материализация ОТЧЁТА
        as_gen  = self._group_report_lines()           # ленивый генератор ОТЧЁТА
        return "\n".join([
            f"list:      {sys.getsizeof(as_list):>6} байт ({len(as_list)} строк)",
            f"generator: {sys.getsizeof(as_gen):>6} байт",
        ])