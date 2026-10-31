# Ресурсы и методы

Все перечисленные методы, кроме `iter_all`, вызываются с `await`. Подробности HTTP-маршрутов приведены в [каталоге](api.md); типы результатов — в [справочнике моделей](models.md). `journal.progress` и `journal.grades` ссылаются на один объект.

| Ресурс и метод | Аргументы | Результат |
|---|---|---|
| `auth.login` | `username: str`, `password: str`, `application_key: str` | `AuthToken`; также устанавливает токен клиента |
| `user.get_info` | — | `UserInfo` |
| `schedule.get_by_date` | `date_filter: date \| str` | `list[ScheduleLesson]` |
| `schedule.get_by_date_range` | `date_start: date \| str`, `date_end: date \| str` | `list[ScheduleLesson]`, границы включительно |
| `grades.student_visits` | — | `list[VisitRecord]` |
| `grades.average_progress` | — | `list[MetricPoint]` |
| `attendance.chart` | — | `list[MetricPoint]` |
| `feedback.list` | — | `list[Feedback]` |
| `feedback.evaluation_lessons` | — | `list[EvaluationLesson]` |
| `feedback.evaluate_lesson` | `payload: dict[str, Any]` | Декодированный ответ сервера; POST изменяет данные на сервере |
| `ratings.group`, `ratings.stream` | — | `list[RatingEntry]` |
| `raw.get` | `path: str`, `**kwargs` | Декодированный ответ GET без преобразования в модель |

Даты типа `date` преобразуются в ISO `YYYY-MM-DD`; строки передаются как есть. Схема `payload` для оценки занятия не подтверждена, поэтому библиотека её не формирует и не проверяет. `raw.get` передаёт дополнительные аргументы в `httpx.AsyncClient.request`, например `params={"key": "value"}`. Транспорт возвращает JSON, текст для не-JSON ответа или `None` для пустого тела.

## Задания

`journal.exercise.list(group_id, status, type, page=1)` возвращает одну страницу `list[Exercise]`. Страницы начинаются с 1, сервер возвращает до шести записей. Принимаются значения перечислений или соответствующие целые числа:

| `ExerciseStatus` | Значение | Смысл |
|---|---:|---|
| `EXPIRED` | 0 | Просрочено |
| `CHECKED` | 1 | Проверено |
| `UNDER_REVIEW` | 2 | На проверке |
| `ACTIVE` | 3 | Активно |
| `DELETED` | 5 | Удалено преподавателем |

`ExerciseType.HOMEWORK = 0`, `ExerciseType.PRACTICAL_WORK = 1`. Неподдерживаемые значения и `page < 1` вызывают `ValueError`.

Для каждого типа доступны `journal.exercise.Homework` и `journal.exercise.PracticalWork`. Их методы `get_expired(group_id, page=1)`, `get_checked`, `get_under_review`, `get_active` и `get_deleted` принимают одинаковые аргументы и возвращают страницу соответствующего статуса.

```python
from ittop_journal import ExerciseStatus, ExerciseType

page = await journal.exercise.list(3, ExerciseStatus.ACTIVE, ExerciseType.HOMEWORK)
checked = await journal.exercise.PracticalWork.get_checked(3, page=2)
async for item in journal.exercise.Homework.iter_all(3, ExerciseStatus.ACTIVE):
    print(item.id, item.theme)
```

`exercise.iter_all(group_id, status, type, *, start_page=1, delay=1.0, max_retries=3)` возвращает асинхронный итератор. Для `Homework.iter_all` и `PracticalWork.iter_all` тип передавать не нужно; остальные параметры те же. Страницы загружаются последовательно, после полной страницы ожидание составляет `delay` секунд. Итерация заканчивается на странице короче шести записей. При повторе непустой страницы с той же последовательностью ID возникает `APIError`.

При 429 итератор повторяет запрос не более `max_retries` раз: задержка начинается с `max(delay, 1)` секунд и удваивается после каждой неудачи; корректный `Retry-After` в секундах или в формате HTTP-даты может увеличить ожидание. После исчерпания попыток распространяется `RateLimitError`. `start_page` должен быть положительным, `delay` и `max_retries` — неотрицательными. Ограничения сервера неизвестны, поэтому задержка не гарантирует отсутствие 429.
