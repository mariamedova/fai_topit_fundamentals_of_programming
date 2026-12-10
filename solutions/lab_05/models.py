from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterator

from .exceptions import (
    DuplicateError,
    NotFoundError,
    ValidationError,
)


SUBMISSION_STATUSES = {"submitted", "accepted", "rejected"}


@dataclass
class Student:
    student_id: str
    full_name: str
    group: str
    registered_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not self.student_id or any(c.isspace() for c in self.student_id):
            raise ValidationError(
                "student_id не должен быть пустым и не содержать пробелов"
            )
        if not self.full_name or not self.full_name.strip():
            raise ValidationError("full_name не должен быть пустым")
        if not self.group or not self.group.strip():
            raise ValidationError("group не должен быть пустым")


@dataclass
class Laboratory:
    lab_id: str
    title: str
    description: str
    max_score: float
    deadline: date
    tags: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not self.lab_id or not self.lab_id.strip():
            raise ValidationError("lab_id не должен быть пустым")
        if not self.title or not self.title.strip():
            raise ValidationError("title не должен быть пустым")
        if self.max_score <= 0:
            raise ValidationError("max_score должен быть положительным")
        normalized: set[str] = set()
        for tag in self.tags:
            if not tag or not tag.strip():
                raise ValidationError("теги не должны содержать пустых значений")
            normalized.add(tag.strip().lower())
        self.tags = normalized


@dataclass
class Submission:
    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=datetime.now)
    comment: str = ""
    status: str = "submitted"
    max_score: float = 100.0

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not self.student_id:
            raise ValidationError("student_id не должен быть пустым")
        if not self.laboratory_id:
            raise ValidationError("laboratory_id не должен быть пустым")
        if self.attempt <= 0:
            raise ValidationError("attempt должен быть положительным")
        if self.max_score <= 0:
            raise ValidationError("max_score должен быть положительным")
        if not (0 <= self.score <= self.max_score):
            raise ValidationError(
                f"score должен быть в диапазоне [0, {self.max_score}]"
            )
        if self.status not in SUBMISSION_STATUSES:
            raise ValidationError(f"недопустимый статус: {self.status}")


class Course:
    """Учебный курс: студенты, работы, попытки."""

    def __init__(self) -> None:
        self._students: dict[str, Student] = {}
        self._labs: dict[str, Laboratory] = {}
        self._submissions: list[Submission] = []

    # ---------- итерационная модель ----------
    def __iter__(self) -> Iterator[Student]:
        return iter(list(self._students.values()))

    def __len__(self) -> int:
        return len(self._students)

    def __contains__(self, student_id: object) -> bool:
        return student_id in self._students

    @property
    def students(self) -> dict[str, Student]:
        return self._students

    @property
    def labs(self) -> dict[str, Laboratory]:
        return self._labs

    @property
    def submissions(self) -> list[Submission]:
        return self._submissions

    # ---------- студенты ----------
    def add_student(self, student_id: str, full_name: str, group: str) -> Student:
        if student_id in self._students:
            raise DuplicateError(f"студент {student_id} уже зарегистрирован")
        student = Student(student_id, full_name, group)
        self._students[student_id] = student
        return student

    def get_student(self, student_id: str) -> Student:
        try:
            return self._students[student_id]
        except KeyError:
            raise NotFoundError(f"студент {student_id} не найден") from None

    def deactivate_student(self, student_id: str) -> None:
        self.get_student(student_id).is_active = False

    def activate_student(self, student_id: str) -> None:
        self.get_student(student_id).is_active = True

    def list_students(self, sort_by: str = "name") -> list[Student]:
        keys = {
            "name": lambda s: (s.full_name.lower(), s.student_id),
            "group": lambda s: (s.group.lower(), s.full_name.lower()),
            "id": lambda s: s.student_id,}
        
        return sorted(self._students.values(), key=keys.get(sort_by, keys["name"]))

    def search_students(self, query: str) -> list[Student]:
        q = query.lower()
        return [
            s
            for s in self._students.values()
            if q in s.full_name.lower()
            or q in s.student_id.lower()
            or q in s.group.lower()]

    # ---------- лабораторные ----------
    def add_lab(
        self,
        lab_id: str,
        title: str,
        description: str,
        max_score: float,
        deadline: date,
        tags: set[str] | None = None) -> Laboratory:
        if lab_id in self._labs:
            raise DuplicateError(f"работа {lab_id} уже существует")
        lab = Laboratory(
            lab_id, title, description, float(max_score), deadline, set(tags or ()))
        self._labs[lab_id] = lab
        return lab

    def get_lab(self, lab_id: str) -> Laboratory:
        try:
            return self._labs[lab_id]
        except KeyError:
            raise NotFoundError(f"работа {lab_id} не найдена") from None

    def list_labs(self) -> list[Laboratory]:
        return sorted(self._labs.values(), key=lambda lab: lab.lab_id)

    def search_labs(self, query: str) -> list[Laboratory]:
        q = query.lower()
        result: list[Laboratory] = []
        for lab in self._labs.values():
            if (
                q in lab.title.lower()
                or q in lab.description.lower()
                or any(q in t for t in lab.tags)):
                result.append(lab)
        return result

    # ---------- попытки ----------
    def _next_attempt(self, student_id: str, lab_id: str) -> int:
        attempts = [
            s.attempt
            for s in self._submissions
            if s.student_id == student_id and s.laboratory_id == lab_id]
        
        return max(attempts, default=0) + 1

    def submit(
        self, student_id: str, lab_id: str, score: float, comment: str = "") -> Submission:
        student = self.get_student(student_id)
        if not student.is_active:
            raise ValidationError(f"студент {student_id} деактивирован")
        lab = self.get_lab(lab_id)
        attempt = self._next_attempt(student_id, lab_id)
        submission = Submission(
            student_id=student_id,
            laboratory_id=lab_id,
            attempt=attempt,
            score=float(score),
            comment=comment,
            max_score=lab.max_score,)
        self._submissions.append(submission)
        return submission

    def add_submission_record(
        self,
        student_id: str,
        lab_id: str,
        attempt: int | None,
        score: float,
        submitted_at: datetime,
        comment: str,
        status: str) -> Submission:
        self.get_student(student_id)
        lab = self.get_lab(lab_id)
        if attempt is None:
            attempt = self._next_attempt(student_id, lab_id)
        else:
            for existing in self._submissions:
                if existing.student_id == student_id and existing.laboratory_id == lab_id and existing.attempt == attempt:
                    raise DuplicateError(
                        f"попытка {attempt} для {student_id}/{lab_id} уже есть"
                    )
        submission = Submission(
            student_id, lab_id, attempt, float(score),
            submitted_at, comment, status, lab.max_score,
        )
        self._submissions.append(submission)
        return submission

    def get_submission(self, student_id: str, lab_id: str, attempt: int) -> Submission:
        for s in self._submissions:
            if s.student_id == student_id and s.laboratory_id == lab_id and s.attempt == attempt:
                return s
        raise NotFoundError(f"попытка {attempt} для {student_id}/{lab_id} не найдена")

    def accept_submission(self, student_id: str, lab_id: str, attempt: int) -> Submission:
        s = self.get_submission(student_id, lab_id, attempt)
        s.status = "accepted"
        return s

    def reject_submission(
        self, student_id: str, lab_id: str, attempt: int, reason: str = "") -> Submission:
        s = self.get_submission(student_id, lab_id, attempt)
        s.status = "rejected"
        if reason:
            s.comment = (s.comment + " | " + reason) if s.comment else reason
        return s

    def submissions_of(self, student_id: str) -> list[Submission]:
        return [s for s in self._submissions if s.student_id == student_id]

    def iter_submissions(self, student_id: str | None = None) -> Iterator[Submission]:
        for s in list(self._submissions):
            if student_id is None or s.student_id == student_id:
                yield s

    # ---------- статистика ----------
    def best_score(self, student_id: str, lab_id: str | None = None) -> float | None:
        subs = [
            s.score
            for s in self._submissions
            if s.student_id == student_id
            and (lab_id is None or s.laboratory_id == lab_id)]
        
        return max(subs) if subs else None

    def average_score(self, student_id: str) -> float:
        subs = [s.score for s in self._submissions if s.student_id == student_id]
        return sum(subs) / len(subs) if subs else 0.0

    def missing_labs(self, student_id: str) -> list[Laboratory]:
        done = {
            s.laboratory_id
            for s in self._submissions
            if s.student_id == student_id and s.status == "accepted"}
        return [lab for lab in self._labs.values() if lab.lab_id not in done]

    def ranking(self) -> list[tuple[Student, float]]:
        ranked = [
            (st, self.average_score(st.student_id))
            for st in self._students.values()]
        ranked.sort(key=lambda x: (-x[1], x[0].full_name.lower()))
        return ranked

    # ---------- снимки ----------
    def create_snapshot(self):
        return copy.deepcopy(
            (self._students, self._labs, self._submissions))

    def restore_snapshot(self, snapshot) -> None:
        students, labs, submissions = copy.deepcopy(snapshot)
        self._students = students
        self._labs = labs
        self._submissions = submissions