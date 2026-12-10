from __future__ import annotations

import logging
import shlex
from datetime import date
from typing import Callable

from .exceptions import CourseTrackerError
from .services import CourseService

logger = logging.getLogger("course_tracker.cli")


HELP_TEXT = """
CourseTracker 1.0 — команды:

  help                                             — эта справка
  exit                                             — сохранить и выйти

Студенты:
  student add <id> "<ФИО>" <группа>
  student list [name|group|id]
  student show <id>
  student deactivate <id>
  student activate <id>
  student search <query>

Лабораторные:
  lab add <id> "<название>" <макс.балл> <YYYY-MM-DD> [tag1,tag2]
  lab list
  lab show <id>
  lab search <query>

Попытки:
  submit <student> <lab> <score> ["комментарий"]
  submission accept <student> <lab> <attempt>
  submission reject <student> <lab> <attempt> ["причина"]
  history <student>

Отчёты:
  report student <id>
  report group
  report lab <id>
  report missing
  top <N>

Данные:
  import students <file.csv>
  import submissions <file.csv>
  export json <file.json>
  export csv <file.csv>
  save

История/память:
  snapshot create
  snapshot restore
  undo
  memory
  memory profile
""".strip()


class CLI:
    def __init__(self, service: CourseService) -> None:
        self.service = service
        self._exit_requested = False
        self.handlers: dict[str, Callable[[list[str]], None]] = {
            "help": self._help,
            "exit": self._exit,
            "student": self._student,
            "lab": self._lab,
            "submit": self._submit,
            "submission": self._submission,
            "history": self._history,
            "report": self._report,
            "top": self._top,
            "import": self._import,
            "export": self._export,
            "save": self._save,
            "snapshot": self._snapshot,
            "undo": self._undo,
            "memory": self._memory,
        }

    # ---------- цикл ----------
    def run(self) -> None:
        print("CourseTracker 1.0")
        print("Введите help для просмотра команд.\n")
        while not self._exit_requested:
            try:
                line = input("course-tracker> ")
            except EOFError:
                break
            line = line.strip()
            if not line:
                continue
            try:
                tokens = shlex.split(line)
            except ValueError as e:
                print(f"Ошибка разбора команды: {e}")
                continue
            if not tokens:
                continue
            cmd = tokens[0].lower()
            handler = self.handlers.get(cmd)
            if handler is None:
                print(f"Неизвестная команда: {cmd}. Введите help.")
                continue
            try:
                handler(tokens[1:])
            except CourseTrackerError as e:
                print(f"Ошибка: {e}")
            except Exception as e:  # noqa: BLE001
                logger.exception("unexpected error in command %r", cmd)
                print(f"Внутренняя ошибка: {e}")

    # ---------- обработчики ----------
    def _help(self, args: list[str]) -> None:
        print(HELP_TEXT)

    def _exit(self, args: list[str]) -> None:
        try:
            self.service.save()
        except CourseTrackerError as e:
            print(f"Не удалось сохранить: {e}")
        print("Работа завершена.")
        self._exit_requested = True

    def _student(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("student: укажите подкоманду")
        sub, rest = args[0].lower(), args[1:]
        if sub == "add":
            if len(rest) < 3:
                raise CourseTrackerError('usage: student add <id> "<name>" <group>')
            self.service.add_student(rest[0], rest[1], rest[2])
            print(f"Студент {rest[0]} добавлен.")
        elif sub == "list":
            sort_by = rest[0] if rest else "name"
            for s in self.service.list_students(sort_by=sort_by):
                mark = "+" if s.is_active else "-"
                print(f"{mark} {s.student_id}  {s.full_name}  {s.group}")
        elif sub == "show":
            s = self.service.get_student(rest[0])
            print(f"ID: {s.student_id}")
            print(f"Имя: {s.full_name}")
            print(f"Группа: {s.group}")
            print(f"Активен: {'да' if s.is_active else 'нет'}")
        elif sub == "deactivate":
            self.service.deactivate_student(rest[0])
            print(f"Студент {rest[0]} деактивирован.")
        elif sub == "activate":
            self.service.activate_student(rest[0])
            print(f"Студент {rest[0]} активирован.")
        elif sub == "search":
            if not rest:
                raise CourseTrackerError("usage: student search <query>")
            for s in self.service.search_students(rest[0]):
                print(f"{s.student_id}  {s.full_name}  {s.group}")
        else:
            raise CourseTrackerError(f"неизвестная подкоманда: student {sub}")

    def _lab(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("lab: укажите подкоманду")
        sub, rest = args[0].lower(), args[1:]
        if sub == "add":
            if len(rest) < 4:
                raise CourseTrackerError(
                    'usage: lab add <id> "<title>" <max> <YYYY-MM-DD> [tags]'
                )
            tags = set()
            if len(rest) > 4:
                tags = {t.strip() for t in rest[4].split(",") if t.strip()}
            self.service.add_lab(
                rest[0], rest[1], "", float(rest[2]), date.fromisoformat(rest[3]), tags
            )
            print(f"Лабораторная работа {rest[0]} добавлена.")
        elif sub == "list":
            for lab in self.service.list_labs():
                print(f"{lab.lab_id}  {lab.title}  max={lab.max_score}")
        elif sub == "show":
            lab = self.service.get_lab(rest[0])
            print(f"ID: {lab.lab_id}")
            print(f"Название: {lab.title}")
            print(f"Максимум: {lab.max_score}")
            print(f"Дедлайн: {lab.deadline.isoformat()}")
            print(f"Теги: {', '.join(sorted(lab.tags)) or '—'}")
        elif sub == "search":
            if not rest:
                raise CourseTrackerError("usage: lab search <query>")
            for lab in self.service.search_labs(rest[0]):
                print(f"{lab.lab_id}  {lab.title}")
        else:
            raise CourseTrackerError(f"неизвестная подкоманда: lab {sub}")

    def _submit(self, args: list[str]) -> None:
        if len(args) < 3:
            raise CourseTrackerError('usage: submit <student> <lab> <score> ["comment"]')
        comment = args[3] if len(args) > 3 else ""
        s = self.service.submit(args[0], args[1], float(args[2]), comment)
        print(f"Сохранена попытка № {s.attempt}.")

    def _submission(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("submission: укажите подкоманду")
        sub, rest = args[0].lower(), args[1:]
        if sub == "accept":
            if len(rest) < 3:
                raise CourseTrackerError("usage: submission accept <s> <lab> <n>")
            self.service.accept_submission(rest[0], rest[1], int(rest[2]))
            print("Попытка принята.")
        elif sub == "reject":
            if len(rest) < 3:
                raise CourseTrackerError("usage: submission reject <s> <lab> <n> [reason]")
            reason = rest[3] if len(rest) > 3 else ""
            self.service.reject_submission(rest[0], rest[1], int(rest[2]), reason)
            print("Попытка отклонена.")
        else:
            raise CourseTrackerError(f"неизвестная подкоманда: submission {sub}")

    def _history(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("usage: history <student>")
        for s in self.service.history(args[0]):
            print(f"#{s.attempt}  {s.laboratory_id}  {s.score}  {s.status}")

    def _report(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("report: укажите тип")
        kind, rest = args[0].lower(), args[1:]
        if kind == "student" and rest:
            print(self.service.report_student(rest[0]))
        elif kind == "group":
            print(self.service.report_group())
        elif kind == "lab" and rest:
            print(self.service.report_lab(rest[0]))
        elif kind == "missing":
            print(self.service.report_missing())
        else:
            raise CourseTrackerError(f"неизвестный отчёт: report {kind}")

    def _top(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("usage: top <N>")
        for line in self.service.top(int(args[0])):
            print(line)

    def _import(self, args: list[str]) -> None:
        if len(args) < 2:
            raise CourseTrackerError("usage: import students|submissions <path>")
        if args[0] == "students":
            accepted, rejected = self.service.import_students_csv(args[1])
        elif args[0] == "submissions":
            accepted, rejected = self.service.import_submissions_csv(args[1])
        else:
            raise CourseTrackerError(f"неизвестный импорт: {args[0]}")
        print(f"Принято: {accepted}, отклонено: {len(rejected)}")
        for line_no, reason in rejected:
            print(f"  строка {line_no}: {reason}")

    def _export(self, args: list[str]) -> None:
        if len(args) < 2:
            raise CourseTrackerError("usage: export json|csv <path>")
        fmt, path = args[0].lower(), args[1]
        if fmt == "json":
            self.service.export_json(path)
        elif fmt == "csv":
            self.service.export_csv(path)
        else:
            raise CourseTrackerError(f"неизвестный формат экспорта: {fmt}")
        print(f"Экспортировано в {path}.")

    def _save(self, args: list[str]) -> None:
        self.service.save()
        print("Данные сохранены.")

    def _snapshot(self, args: list[str]) -> None:
        if not args:
            raise CourseTrackerError("snapshot: укажите create|restore")
        if args[0] == "create":
            idx = self.service.snapshot_create()
            print(f"Снимок создан (всего: {idx}).")
        elif args[0] == "restore":
            self.service.snapshot_restore()
            print("Снимок восстановлен.")
        else:
            raise CourseTrackerError(f"неизвестная подкоманда: snapshot {args[0]}")

    def _undo(self, args: list[str]) -> None:
        self.service.undo()
        print("Последнее изменение отменено.")

    def _memory(self, args: list[str]) -> None:
        if args and args[0] == "profile":
            print(self.service.memory_profile())
        else:
            print(self.service.memory_report())