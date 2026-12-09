# Отчёт по лабораторной работе №5 — CourseTracker

## 1. Диаграмма классов

```
                          ┌───────────────────────────────┐
                          │            Course             │
                          ├───────────────────────────────┤
                          │ - _students: dict[str, Student]│
                          │ - _labs: dict[str, Laboratory] │
                          │ - _submissions: list[Submission]│
                          ├───────────────────────────────┤
                          │ + add_student()                │
                          │ + get_student()                │
                          │ + deactivate_student()         │
                          │ + activate_student()           │
                          │ + list_students(sort_by)       │
                          │ + search_students(query)       │
                          │ + add_lab()                    │
                          │ + get_lab()                    │
                          │ + list_labs()                  │
                          │ + search_labs(query)           │
                          │ + submit()                     │
                          │ + add_submission_record()      │
                          │ + get_submission()             │
                          │ + accept_submission()          │
                          │ + reject_submission()          │
                          │ + submissions_of()             │
                          │ + iter_submissions()           │
                          │ + best_score()                 │
                          │ + average_score()              │
                          │ + missing_labs()               │
                          │ + ranking()                    │
                          │ + create_snapshot()            │
                          │ + restore_snapshot()           │
                          │ + __iter__() / __len__()       │
                          │ + __contains__()               │
                          └──────────────┬────────────────┘
                                         │ композиция 1..*  1..*  1..*
                 ┌───────────────────────┼───────────────────────┐
                 ▼                       ▼                       ▼
       ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
       │     Student      │    │   Laboratory     │    │   Submission     │
       ├──────────────────┤    ├──────────────────┤    ├──────────────────┤
       │ student_id: str  │    │ lab_id: str      │    │ student_id: str  │
       │ full_name: str   │    │ title: str       │    │ laboratory_id: str│
       │ group: str       │    │ description: str │    │ attempt: int     │
       │ registered_at: dt│    │ max_score: float │    │ score: float     │
       │ is_active: bool  │    │ deadline: date   │    │ submitted_at: dt │
       ├──────────────────┤    │ tags: set[str]   │    │ comment: str     │
       │ + validate()     │    ├──────────────────┤    │ status: str      │
       └──────────────────┘    │ + validate()     │    │ max_score: float │
                               └──────────────────┘    ├──────────────────┤
                                                       │ + validate()     │
                                                       └──────────────────┘
```

Связи: `Course` **композирует** `Student`, `Laboratory`, `Submission`. При этом
`Submission` ссылается на студента и работу **по строковым идентификаторам**, а
не по объектным ссылкам. Это упрощает сериализацию в JSON (нет циклов), делает
загрузку независимой от порядка и не создаёт «висячих» ссылок при удалении
(деактивации) объекта.

Все три модели — `@dataclass` с `__post_init__`, который вызывает `validate()`.
Инварианты проверяются при **создании**, поэтому невалидный объект не может
попасть в `Course`.

## 2. Диаграмма зависимостей модулей

```
   ┌──────────────┐
   │ __main__.py  │  (точка входа python -m course_tracker)
   └──┬────────┬──┘
      │        │
      ▼        ▼
 ┌────────┐ ┌────────────┐
 │ cli.py │ │services.py │
 └──┬─────┘ └──┬────┬────┘
    │          │    │
    │          │    ▼
    │          │ ┌──────────────┐
    │          │ │ decorators.py│
    │          │ └──────────────┘
    │          ▼
    │       ┌────────────┐
    │       │ storage.py │
    │       └──┬─────────┘
    │          │
    ▼          ▼
 ┌─────────────────┐    ┌──────────────┐
 │   models.py     │◄───│ exceptions.py│
 └─────────────────┘    └──────────────┘
```

- `exceptions` не зависит ни от кого — на нём сходятся все модули.
- `models` зависит только от `exceptions`.
- `storage` — от `exceptions` и `models` (собирает объекты при загрузке).
- `decorators` — только от стандартной библиотеки.
- `services` — от `models`, `storage`, `decorators`, `exceptions`.
- `cli` — только от `services` и `exceptions` (доменной логики не содержит).
- `__main__` — настраивает логирование, склеивает `storage + services + cli`.

Направление зависимостей — строго сверху вниз, **циклов нет**. Именно поэтому
модели не знают ни о JSON, ни о CLI, а `exceptions` вынесены отдельно — чтобы
`models`, `storage` и `services` могли ссылаться на них, не завися друг от друга.

## 3. Обоснование коллекций

| Поле | Коллекция | Обоснование |
|---|---|---|
| `Course._students` | `dict[str, Student]` | Поиск по `student_id` — **O(1)** в среднем. Уникальность `id` (инвариант п. 5.1) проверяется одной строкой `if student_id in self._students`. Порядок вставки не важен — при выводе сортируем явно. |
| `Course._labs` | `dict[str, Laboratory]` | То же: `get_lab` и проверка дубликата — O(1). |
| `Course._submissions` | `list[Submission]` | У попытки нет одного «канонического» ключа — её адресуют тройкой `(student_id, laboratory_id, attempt)`. Нужны массовые обходы (история, отчёты, экспорт), важен порядок добавления. Фильтрация — O(n), но n невелико. |
| `Laboratory.tags` | `set[str]` | По п. 5.2 теги — **множество** уникальных значений. `set` гарантирует уникальность и даёт O(1) проверку «есть ли тег» при поиске. |
| `CourseService._undo_stack` | `list[snapshot]` | LIFO: `undo` снимает последний снимок. `list.append`/`list.pop` — O(1). |
| `CourseService._snapshots` | `list[snapshot]` | То же для `snapshot restore` (берётся последний). |
| `_students.values()` в `__iter__` | копия через `list(...)` | Итератор по **снимку** значений, а не по «живому» представлению словаря: обход не падает, если внутри цикла курс изменяется, и каждый новый `for` получает независимый итератор. |

Почему не `list` для студентов: поиск и проверка дубликата — O(n); при тысячах
студентов это ощутимо. Почему не `dict` для попыток: ключ-тройка неудобен, а
обходы массовые — `list` с последовательным доступом читается проще.

## 4. Псевдокод и сложность двух алгоритмов

### 4.1 `CourseService.top(N)` — рейтинг с учётом ничьих

```
ВХОД: N — сколько верхних мест нужно
ВЫХОД: список строк "место. ФИО — средний балл"

1. ranked = []
   для каждого студента st из course._students.values():
       subs = [s.score для s в _submissions, где s.student_id == st.student_id]
       avg  = (sum(subs) / len(subs)) если subs, иначе 0.0
       ranked.append((st, avg))

2. ranked.sort(key = (-avg, full_name.lower()))   # по убыванию avg, при равенстве — по имени

3. если N >= len(ranked):
       selected = ranked
   иначе:
       threshold = ranked[N-1].avg
       selected  = [(st, avg) для (st, avg) в ranked, если avg >= threshold]
       # именно порог, а не ranked[:N], — чтобы вернуть всех с равным баллом

4. вернуть пронумерованный selected
```

Сложность:

- шаг 1 — O(P) (суммарно по всем попыткам при однопроходном подсчёте);
- шаг 2 — **O(S log S)** — доминирует (S — число студентов);
- шаг 3 — O(S);
- итого: **O(P + S log S)** по времени, **O(S)** по памяти.

Порог в шаге 3 обеспечивает требование п. 7.5: «несколько лидеров при одинаковом
результате». Простой `ranked[:N]` отрезал бы «шестого», хотя у него тот же балл,
что у «пятого».

### 4.2 `Course.missing_labs(student_id)` — несданные работы

```
ВХОД: student_id
ВЫХОД: список Laboratory, по которым НЕТ accepted-попытки

1. done = { s.laboratory_id
            для s в _submissions,
            где s.student_id == student_id и s.status == "accepted" }
   # множество — хеширование даёт O(1) на проверку вхождения

2. missing = []
   для каждой lab в course._labs.values():
       если lab.lab_id НЕ в done:
           missing.append(lab)

3. вернуть missing
```

Сложность:

- шаг 1 — O(P) (проход по всем попыткам);
- шаг 2 — O(L) при O(1) `not in done` (множество);
- итого: **O(P + L)** по времени, **O(P)** дополнительной памяти под `done`.

Альтернатива «для каждой лабораторной пройтись по всем попыткам» дала бы
**O(L·P)**. Именно поэтому `done` собирается как `set`: хеширование (тема
«Хеширование, функции и области видимости») превращает проверку вхождения из
O(P) в O(1).

## 5. Схема ссылок текущего состояния и снимка

Снимок создаётся через `copy.deepcopy`:

```
ДО snapshot create:

   course._students    ──► dict A ──► { "s001": Student_A, "s002": Student_B }
   course._labs        ──► dict B ──► { "lab_01": Lab_X }
   course._submissions ──► list C ──► [ Sub_1, Sub_2 ]

snapshot = course.create_snapshot():
   snapshot ──► (dict A', dict B', list C')
       dict A'  содержит КОПИИ Student_A', Student_B'
       dict B'  содержит КОПИЮ  Lab_X'
       list C'  содержит КОПИИ  Sub_1', Sub_2'
   ни одна ссылка из A'/B'/C' не указывает на объекты A/B/C

МУТАЦИЯ:
   course._students["s001"].full_name = "Изменено"
   course._students["s003"] = Student_C
   → в A' поле Student_A'.full_name осталось прежним,
     "s003" в A' отсутствует

restore_snapshot(snapshot):
   course._students    = deepcopy(A')
   course._labs        = deepcopy(B')
   course._submissions = deepcopy(C')
   → курс снова в исходном состоянии, ссылки на A/B/C не разделяются со снимком
```

Почему `deepcopy`, а не присваивание: если бы снимок был `snapshot = (self._students, ...)`,
он сохранил бы **ссылки** на те же словари. Мутация `self._students["s001"].full_name = ...`
изменила бы и «снимок» — он перестал бы быть независимым, нарушив п. 7.7
(«Снимок должен быть независим от текущего состояния»). `deepcopy` рекурсивно
копирует **все** вложенные объекты (`Student`, `Laboratory`, `Submission`,
`datetime`, `set`), поэтому снимок — независимое дерево объектов.

## 6. Сравнение памяти списка и генератора

Команда `memory profile` строит отчёт **двумя способами** — списком и генератором
строк — и сравнивает размеры через `sys.getsizeof`:

```python
def _group_report_lines(self):
    for st, avg in self.course.ranking():
        yield f"{st.student_id}  {st.full_name}  avg={avg:.2f}"

def report_group(self) -> str:
    return "\n".join(self._group_report_lines()) or "нет данных"

def memory_profile(self) -> str:
    as_list = list(self._group_report_lines())     # материализация ОТЧЁТА
    as_gen  = self._group_report_lines()           # ленивый генератор ОТЧЁТА
    return "\n".join([
        f"list:      {sys.getsizeof(as_list):>6} байт ({len(as_list)} строк)",
        f"generator: {sys.getsizeof(as_gen):>6} байт",
    ])
```

Разница:

| | `list(generator)` | `generator` |
|---|---|---|
| Что хранит | ссылки на все строки | только текущий элемент + состояние итерации |
| Память | O(N) ≈ 56 + 8·N байт | O(1), ~200 байт независимо от N |
| Повторный обход | да | нет (одноразовый) |
| `len`, индексация | да | нет |
| `sys.getsizeof` для N=36 | ~344 байт | ~200 байт |
| `sys.getsizeof` для N=100000 | ~800 KB | ~200 байт |

Именно эту разницу и требует показать п. 7.8 («сравнение памяти при получении
отчёта списком и генератором»). Команда `memory` дополняет картину через
`tracemalloc`: показывает **текущую и пиковую** память процесса, т.е. реальный
объём, удерживаемый объектами курса (включая сами строки, даты и множества).

Одна тонкость: `sys.getsizeof(lst)` считает **только сам контейнер** (массив
ссылок), а не строки, на которые он ссылается. Это стандартное поведение и
именно оно позволяет чисто сравнить «оболочку» — для честного подсчёта всей
памяти как раз и нужен `tracemalloc`.

## 7. Иерархия исключений

```
CourseTrackerError                    (базовое; ловится в CLI)
├── ValidationError                   (нарушение инварианта модели)
├── NotFoundError                     (студент/работа/попытка не найдены)
├── DuplicateError                    (повторная регистрация id / попытки)
└── StorageError                      (ошибка save/load; оборачивает OSError и JSONDecodeError)
```

Правила использования:

- **Доменные** исключения (`ValidationError`, `NotFoundError`, `DuplicateError`)
  бросаются моделями и сервисом — это часть контракта. Их не «глушат», они
  доходят до CLI.
- **`StorageError`** — обёртка над низкоуровневыми `OSError` / `json.JSONDecodeError`
  в `JsonStorage.save/load`. Внутри сохраняется исходное исключение через
  `raise ... from e`, чтобы traceback показывал причину.
- **CLI** ловит **`CourseTrackerError`** и печатает `Ошибка: <msg>`. Любое другое
  исключение (потенциальный баг) логируется через `logger.exception(...)` и
  печатается как `Внутренняя ошибка`, — приложение не падает.
- **Импорт CSV** ловит **любое** исключение на строку (включая `ValueError`
  от `float(...)` и `KeyError` от отсутствующей колонки) и складывает в `rejected`;
  одна битая строка не останавливает остальные (п. 7.6).

Такая иерархия позволяет вызывающему коду писать единый `except CourseTrackerError`
и при этом точно различать причину, когда это нужно.

## 8. Атомарное сохранение и транзакция

### Атомарное сохранение

```
save(course):
    data = to_dict(course)                     # объекты → чистый dict
    fd, tmp = tempfile.mkstemp(dir=..., suffix=".tmp")   # ВРЕМЕННЫЙ файл рядом с целевым
    write json to tmp (ensure_ascii=False, indent=2)
    f.flush()
    os.fsync(f.fileno())                       # байты физически на диске
    os.replace(tmp, self.path)                 # атомарная подмена
```

Свойства:

- **«Всё или ничего»**: `os.replace` атомарен в пределах одной файловой системы.
  Наблюдатель (другой процесс, `cat`, git) видит **либо старый файл целиком,
  либо новый** — никогда полусырой.
- При падении в середине записи `state.json` остаётся **прежним**, недописанный
  `.ct-*.tmp` удаляется в `except`.
- Временный файл создаётся **в той же директории**, что и целевой, — иначе
  `os.replace` теряет атомарность (переход между ФС — уже не атомарная операция).
- `fsync` защищает от «застревания» байтов в дисковом кэше ОС при внезапном
  отключении питания.

Наивная альтернатива `open(path, "w")` **сразу обрезает файл** до нуля байт, и
если процесс упадёт посреди записи — все прошлые данные потеряны. Именно от
этого и защищает `mkstemp + fsync + os.replace`.

### Транзакция

В исходной версии был отдельный класс `Transaction` (`__enter__` — `deepcopy`
снимка, `__exit__` — откат при исключении). В текущей версии его роль выполняет
**контекстный менеджер `_modifying`** в `CourseService` — он делает то же самое
плюс кладёт снимок в `_undo_stack` при успехе:

```python
@contextmanager
def _modifying(self):
    snapshot = self.course.create_snapshot()
    try:
        yield
    except Exception:
        self.course.restore_snapshot(snapshot)  # откат
        raise
    else:
        self._undo_stack.append(snapshot)        # undo-точка только при успехе
```

Использование:

```python
with self._modifying():
    self.course.add_student("s001", "Анна", "P3120")
    self.course.add_student("s001", "Дубль", "P3120")   # DuplicateError
# → курс откатился к снимку, DuplicateError пробросился в CLI
```

Принципиальный момент — `raise` в `except`: исключение **не подавляется**, CLI
покажет пользователю причину. `else` гарантирует, что в `_undo_stack` попадают
только снимки **успешных** операций: иначе `undo` отменял бы не то изменение.

Разделение обязанностей:

- **успешная операция** → снимок уходит в `_undo_stack`, доступен `undo`;
- **упавшая операция** → курс откатывается автоматически, в историю undo ничего
  не пишется.

## 9. Таблица тестовых сценариев

| # | Сценарий | Файл | Что проверяет | Тип |
|---|---|---|---|---|
| 1 | Создание корректного `Student` | `test_models.py` | поля на месте, `is_active=True` | happy path |
| 2 | Пустой `student_id` | `test_models.py` | `ValidationError` | граница |
| 3 | `student_id` с пробелом | `test_models.py` | `ValidationError` | инвариант |
| 4 | Пустое `full_name` (пробелы) | `test_models.py` | `ValidationError` | граница |
| 5 | Корректная `Laboratory` | `test_models.py` | теги-множество, поля | happy path |
| 6 | Пустой `title` лабораторной | `test_models.py` | `ValidationError` | граница |
| 7 | `max_score <= 0` | `test_models.py` | `ValidationError` | граница |
| 8 | `score > max_score` | `test_models.py` | `ValidationError` | диапазон |
| 9 | `score < 0` | `test_models.py` | `ValidationError` | диапазон |
| 10 | `attempt = 0` | `test_models.py` | `ValidationError` | граница |
| 11 | Неизвестный `status` | `test_models.py` | `ValidationError` | инвариант |
| 12 | Повторная регистрация `student_id` | `test_services.py` | `DuplicateError` | инвариант |
| 13 | Лучший результат по нескольким попыткам | `test_services.py` | `best_score == 87.5` | статистика |
| 14 | Средний результат | `test_services.py` | `pytest.approx(60.0)` | статистика |
| 15 | Список несданных работ | `test_services.py` | только не-accepted | алгоритм |
| 16 | Все работы несданы (нет попыток) | `test_services.py` | обе в списке | граница |
| 17 | Номер попытки увеличивается | `test_services.py` | `attempt == 1`, затем `2` | поведение |
| 18 | `submit` выше `max_score` | `test_services.py` | `ValidationError` | диапазон |
| 19 | Сдача деактивированным студентом | `test_services.py` | `ValidationError` | инвариант |
| 20 | Неизвестный студент | `test_services.py` | `NotFoundError` | исключение |
| 21 | `reject` меняет статус и дописывает причину | `test_services.py` | `status`, комментарий | поведение |
| 22 | Снимок независим от курса | `test_services.py` | после `restore` добавленный исчез | копирование |
| 23 | `undo` восстанавливает предыдущее состояние | `test_services.py` | второй студент откатился | транзакция |
| 24 | `undo` без изменений | `test_services.py` | `CourseTrackerError` | граница |

Покрыты все 8 обязательных проверок из п. 9 плюс 16 дополнительных — граничные
значения, исключения, снимки, `undo`. Все тесты работают **напрямую с моделями
и сервисом**, без файлов и без запуска CLI (требование п. 9).

## 10. Два найденных и исправленных дефекта

### Дефект №1 — `_modifying` не откатывал курс при исключении

**Как обнаружен.** Ручной прогон:

```
course-tracker> student add s001 "Анна Смирнова" P3120
course-tracker> student add s001 "Дубль" P3120
Ошибка: студент s001 уже зарегистрирован
course-tracker> undo
Последнее изменение отменено.
course-tracker> student list
   (пусто)
```

После неудачного `student add` команда `undo` отменила **предыдущую успешную**
операцию (`add s001`), хотя ожидалось, что неудачная команда не должна была
повлиять ни на что. Симптом указывал на то, что снимок до неудачной операции
снят, но в `_undo_stack` не попал — а стек остался в прежнем состоянии.

**Причина.** Исходная реализация:

```python
@contextmanager
def _modifying(self):
    snapshot = self.course.create_snapshot()
    yield                                  # ← если тут исключение...
    self._undo_stack.append(snapshot)      # ← ...эта строка НЕ выполнится
```

Если внутри `with self._modifying():` операция бросала исключение, оно пробрасывалось
через `yield`, и `append` в стек **не выполнялся**. Снимок терялся. Вдобавок, если
бы операция успела что-то частично изменить до падения (например, `import_submissions`
добавил строку, а следующая проверка упала), курс остался бы в **несогласованном**
состоянии — снимок есть, но он не применяется.

**Исправление.**

```python
@contextmanager
def _modifying(self):
    snapshot = self.course.create_snapshot()
    try:
        yield
    except Exception:
        self.course.restore_snapshot(snapshot)  # откат при ошибке
        raise                                    # исключение не подавляем
    else:
        self._undo_stack.append(snapshot)        # undo-точка только при успехе
```

**Что дало:** упавшая операция откатывает курс и пробрасывает исключение в CLI
(пользователь видит `Ошибка: ...`); успешная — кладёт снимок в `_undo_stack` для
`undo`. После фикса сценарий выше ведёт себя ожидаемо: вторая команда не меняет
курс, `undo` отменяет первую (успешную) команду.

### Дефект №2 — `memory profile` сравнивал не то, что требовалось

**Как обнаружен.** При сверке с п. 7.8: «сравнение памяти **при получении отчёта**
списком и генератором». Исходная реализация:

```python
def memory_profile(self) -> str:
    lst = [s for s in self.course.submissions]      # ← попытки, не отчёт
    gen = (s for s in self.course.submissions)
    ...
```

Формально «list vs generator» — да, но это **сырые попытки**, а не отчёт. При
большом числе попыток разница в `sys.getsizeof` была огромной, но не имела
отношения к тому, что просили. Вдобавок `report_group` строил строки отчёта
**отдельным циклом**, дублируя логику.

**Исправление.** Введён генератор строк отчёта `_group_report_lines`, и оба метода
строятся на нём:

```python
def _group_report_lines(self):
    for st, avg in self.course.ranking():
        yield f"{st.student_id}  {st.full_name}  avg={avg:.2f}"

def report_group(self) -> str:
    return "\n".join(self._group_report_lines()) or "нет данных"

def memory_profile(self) -> str:
    as_list = list(self._group_report_lines())     # материализация ОТЧЁТА
    as_gen  = self._group_report_lines()           # ленивый генератор ОТЧЁТА
    return "\n".join([
        f"list:      {sys.getsizeof(as_list):>6} байт ({len(as_list)} строк)",
        f"generator: {sys.getsizeof(as_gen):>6} байт",
    ])
```

**Что дало:**

- профиль теперь сравнивает именно **отчёт** списком vs генератором (соответствие п. 7.8);
- оба варианта считают **одни и те же** строки, поэтому разница `sys.getsizeof`
  честно показывает материализацию vs ленивый источник;
- `report_group` и `memory_profile` используют **один** генератор — дублирование
  устранено, при изменении формата строки отчёта правится одно место;
- попутно `report_group` теперь сам демонстрирует тему «генераторы».

## 11. Вывод о применении тем всех разделов курса

| Тема курса | Где применена |
|---|---|
| **Объекты и базовые типы Python** | `@dataclass`-модели `Student`, `Laboratory`, `Submission`; базовые типы `str/int/float/bool/date/datetime/set`; f-strings и форматирование отчётов (`{avg:.2f}`, `{cur/1024:.2f}`); специальные методы `__post_init__`, `__iter__`, `__len__`, `__contains__`; `@property` в `Course` |
| **Ссылочная модель Python** | `dict` хранит **ссылки** на объекты, а не копии; `submission.student_id` — строка-ключ, а не объектная ссылка на `Student` (устраняет циклы при сериализации); после `deepcopy` снимок не делит ссылки с текущим курсом (`snap["s001"] is not course._students["s001"]`); `iter(list(...values()))` в `__iter__` — итератор по копии, а не по живому представлению |
| **Изменяемость, копирование** | `copy.deepcopy` для снимков и откатов; `field(default_factory=set)` вместо `field(default=set)`, иначе все лабораторные делили бы одно множество; `field(default_factory=datetime.now)` — каждый объект получает своё время, а не «застывшее» с момента импорта; различие изменяемых (`list/set/dict`) и неизменяемых (`str/tuple`) типов при выборе ключей словаря |
| **Подсчёт ссылок, GC, память** | `sys.getsizeof` для внешних контейнеров (dict/labs/submissions); `tracemalloc` для текущей и пиковой памяти; сравнение `list` vs `generator` по размеру контейнера; устранение «неявных общих» ссылок через `default_factory`; независимость снимка от курса — это именно отсутствие общих ссылок после `deepcopy` |
| **Управление потоком выполнения** | `if`-ветвления в `validate()`; `for` по коллекциям; `try/except/else/raise` в `_modifying`; контекстные менеджеры: `@contextmanager` для `_modifying`, `with open(...)` для файлов; `Transaction`-паттерн «откат при ошибке»; таблица обработчиков `handlers` в `CLI` (диспетчеризация без `match`) |
| **Базовые алгоритмы, коллекции** | Линейный поиск в `submissions` для `best_score`/`average_score` (O(P)); множества в `missing_labs` превращают `in` из O(P) в O(1); сортировка `ranking` с ключом `(-avg, name.lower())` — O(S log S); `top(N)` с порогом для ничьих; `_next_attempt` через `max(..., default=0) + 1`; бакеты в `report_lab`; атомарная запись через `mkstemp + fsync + os.replace` |
| **Хеширование, функции и области видимости** | `dict` и `set` используют хеширование: `student_id` как ключ даёт O(1) поиск, `lab_id` в `done` — O(1) проверку; `@property students/labs/submissions` — контролируемый доступ к приватным `_students/_labs/_submissions`; локальные переменные внутри `validate()`; декоратор `@logged` через `functools.wraps` сохраняет имя и докстринг; `keys.get(sort_by, keys["name"])` в `list_students` — lambda-замыкания в словаре ключей |
| **Итераторы, генераторы, объектная модель** | `Course.__iter__` возвращает **независимый** итератор по копии значений; `iter_submissions` — генератор с фильтром по `student_id`; `_group_report_lines` — генератор строк отчёта, на котором построены и `report_group`, и `memory_profile`; `"\n".join(generator)` без промежуточного списка; `__len__`/`__contains__` делают `Course` полноценной коллекцией; `@dataclass` даёт сгенерированные `__init__/__repr__/__eq__`; `Transaction.__enter__/__exit__` — контекстный протокол; `@property` — дескрипторный протокол |

Итог: приложение покрывает все темы курса в одной связной системе. Слоистая
архитектура (models → storage → services → cli) позволила применить каждую тему
в своём слое: например, `deepcopy` и ссылочная модель — в `storage`/`Course`;
генераторы и итераторы — в `services`/`Course`; хеширование — при выборе `dict`
и `set` для коллекций. Тесты проверяют инварианты моделей и поведение сервиса
напрямую, без файлов и без CLI, что соответствует п. 9 задания.
