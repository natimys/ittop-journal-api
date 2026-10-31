# Модели ответов

Модели наследуют `JournalModel` из `ittop_journal.models` и являются моделями Pydantic 2. Неизвестные поля сохраняются (`extra="allow"`) и доступны через `model_extra`; сериализация доступна через `model_dump()`. Модели и перечисления из таблиц, кроме `JournalModel`, доступны также непосредственно из `ittop_journal`. `?` ниже означает, что значением может быть `None`, но само поле без указанного значения по умолчанию обязательно в ответе.

## Авторизация и пользователь

| Модель | Поля |
|---|---|
| `AuthToken` | `access_token: str` обязательно; `token_type: str = "bearer"`; `expires_in: int? = None` |
| `UserInfo` | `id: int \| str?`, `first_name`, `last_name`, `middle_name`, `group`, `email: str?`; все по умолчанию `None` |

## Расписание и посещения

`ScheduleLesson`: обязательны `date: date`, `lesson: int`, `started_at: time`, `finished_at: time`, `teacher_name: str`, `subject_name: str`, `room_name: str`. Поля подтверждены имеющимися примерами ответов.

`VisitRecord`: обязательны `date_visit: date`, `lesson_number`, `status_was`, `spec_id`, `subject_source`, `subject_id: int`, `teacher_name`, `spec_name`, `lesson_theme: str`; также обязательны поля `control_work_mark`, `home_work_mark`, `lab_work_mark`, `class_work_mark`, `practical_work_mark`, `final_work_mark`, `final_work_mark_type` типа `Any`. В имеющемся примере все поля оценок равны `null`; их типы при ненулевых значениях не подтверждены.

## Задания

Все перечисленные поля `Exercise` обязательны в ответе, в том числе допускающие `None`:

| Тип | Поля |
|---|---|
| `int` | `id`, `id_spec`, `subject_source`, `subject_id`, `id_teach`, `id_group`, `status` |
| `str` | `fio_teach`, `theme`, `name_spec` |
| `date?` | `completion_time`, `creation_time`, `overdue_time` |
| `str?` | `filename`, `file_path`, `comment`, `cover_image` |
| `Any` | `common_status`, `homework_comment` |
| `HomeworkStudent?` | `homework_stud` |

У вложенной `HomeworkStudent` также все поля обязательны: `id: int`, `filename: str?`, `file_path: str?`, `tmp_file: Any`, `mark: int | float | None`, `creation_time: date?`, `stud_answer: Any`, `auto_mark: bool?`. Значение `None` допустимо только для типов с `?` и `Any`.

## Прочие модели

Эти поля предварительные, все имеют значение по умолчанию `None` и могут быть дополнены сервером:

| Модель | Поля |
|---|---|
| `MetricPoint` | `date: date \| datetime?`, `value: float \| int?`, `label: str?` |
| `RatingEntry` | `position: int?`, `student_id: int \| str?`, `name: str?`, `score: int \| float?` |
| `Feedback` | `id: int \| str?`, `date: date \| datetime?`, `teacher`, `subject`, `text: str?` |
| `EvaluationLesson` | `id: int \| str?`, `date: date \| datetime?`, `subject`, `teacher: str?`, `evaluated: bool?` |

## Разбор ответов

`parse_one` и `parse_many` из `ittop_journal.models` сначала раскрывают первый подходящий ключ `data`, `items` или `results`, если его значение — список или словарь. `parse_one` берёт первый элемент списка, либо пустой словарь для пустого списка. `parse_many` преобразует словарь с непустым набором числовых строковых ключей и словарями-значениями в список значений; другой словарь превращается в список из одного элемента, а значение, не являющееся списком или словарём, — в пустой список. Отдельные несловарные значения передаются модели как `{"value": значение}`. Дальнейшую проверку выполняет Pydantic; неподходящие данные могут вызвать `pydantic.ValidationError`.
