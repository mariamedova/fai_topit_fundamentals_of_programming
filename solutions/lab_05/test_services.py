from datetime import date

import pytest

from course_tracker.exceptions import (
    CourseTrackerError,
    DuplicateError,
    NotFoundError,
    ValidationError,
)
from course_tracker.models import Course


def make_course() -> Course:
    course = Course()
    course.add_lab("lab_01", "T1", "D1", 100, date(2026, 10, 15), {"python"})
    course.add_lab("lab_02", "T2", "D2", 50, date(2026, 12, 1), {"types"})
    return course


def test_course_rejects_duplicate_student():
    course = Course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(DuplicateError):
        course.add_student("s001", "Другое Имя", "P3120")


def test_best_score_picks_maximum_across_attempts():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    course.submit("s001", "lab_01", 50)
    course.submit("s001", "lab_01", 87.5)
    course.submit("s001", "lab_01", 75)

    assert course.best_score("s001", "lab_01") == 87.5


def test_average_score_is_correct():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    course.submit("s001", "lab_01", 80)
    course.submit("s001", "lab_02", 40)

    assert course.average_score("s001") == pytest.approx(60.0)


def test_missing_labs_lists_only_unaccepted():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    submission = course.submit("s001", "lab_01", 90)
    course.accept_submission("s001", "lab_01", submission.attempt)

    missing = [lab.lab_id for lab in course.missing_labs("s001")]
    assert missing == ["lab_02"]


def test_missing_labs_returns_all_when_nothing_accepted():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    missing = sorted(lab.lab_id for lab in course.missing_labs("s001"))
    assert missing == ["lab_01", "lab_02"]


def test_attempt_number_increments():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    first = course.submit("s001", "lab_01", 30)
    second = course.submit("s001", "lab_01", 60)

    assert first.attempt == 1
    assert second.attempt == 2


def test_submit_rejects_score_above_lab_max():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(ValidationError):
        course.submit("s001", "lab_02", 51)


def test_submit_rejects_inactive_student():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")
    course.deactivate_student("s001")

    with pytest.raises(ValidationError):
        course.submit("s001", "lab_01", 50)


def test_unknown_student_raises_not_found():
    course = make_course()
    with pytest.raises(NotFoundError):
        course.get_student("missing")


def test_rejected_submission_changes_status_and_appends_reason():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")

    submission = course.submit("s001", "lab_01", 40, "первая попытка")
    course.reject_submission("s001", "lab_01", submission.attempt, "не пройдены проверки")

    assert submission.status == "rejected"
    assert "не пройдены проверки" in submission.comment


def test_snapshot_is_independent_of_course():
    course = make_course()
    course.add_student("s001", "Анна Смирнова", "P3120")
    snap = course.create_snapshot()

    course.add_student("s002", "Пётр Иванов", "P3121")
    course.restore_snapshot(snap)

    assert "s001" in course.students
    assert "s002" not in course.students


def test_service_undo_restores_previous_state():
    from course_tracker.services import CourseService

    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_student("s002", "Пётр Иванов", "P3121")

    service.undo()

    assert "s001" in service.course.students
    assert "s002" not in service.course.students


def test_undo_without_changes_raises():
    from course_tracker.services import CourseService

    service = CourseService()
    with pytest.raises(CourseTrackerError):
        service.undo()