from datetime import date

import pytest

from course_tracker.exceptions import ValidationError
from course_tracker.models import Laboratory, Student, Submission


def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.is_active is True


def test_student_with_empty_id_is_rejected():
    with pytest.raises(ValidationError):
        Student("", "Анна Смирнова", "P3120")


def test_student_with_whitespace_id_is_rejected():
    with pytest.raises(ValidationError):
        Student("s 01", "Анна Смирнова", "P3120")


def test_student_with_empty_name_is_rejected():
    with pytest.raises(ValidationError):
        Student("s001", "   ", "P3120")


def test_lab_is_created():
    lab = Laboratory(
        "lab_01",
        "Базовые типы",
        "Описание",
        100,
        date(2026, 10, 15),
        {"python", "types"},
    )

    assert lab.lab_id == "lab_01"
    assert lab.title == "Базовые типы"
    assert lab.max_score == 100
    assert lab.tags == {"python", "types"}


def test_lab_with_empty_title_is_rejected():
    with pytest.raises(ValidationError):
        Laboratory("lab_01", "", "d", 100, date(2026, 10, 15))


def test_lab_with_non_positive_score_is_rejected():
    with pytest.raises(ValidationError):
        Laboratory("lab_01", "T", "d", 0, date(2026, 10, 15))


def test_submission_rejects_too_large_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=101,
        )


def test_submission_rejects_negative_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=-1,
        )


def test_submission_rejects_zero_attempt():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=0,
            score=50,
        )


def test_submission_rejects_invalid_status():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=50,
            status="unknown",
        )