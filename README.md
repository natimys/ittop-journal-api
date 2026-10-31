# ittop-journal-api

Async, typed Python client for the documented API surface behind `journal.top-academy.ru`.

## Status

The SDK targets `https://msapi.top-academy.ru/api/v2`, the backend origin identified during
frontend and public-client research. It deliberately does not invent endpoints for UI sections
whose exact network contract could not be captured safely.

## Install

```bash
uv add git+https://github.com/natimys/ittop-journal-api
```

For local development:

```bash
uv sync --extra dev
```

## Quick start

```python
from datetime import date
from ittop_journal import JournalClient

async with JournalClient(token="your-token") as journal:
    profile = await journal.user.get_info()
    lessons = await journal.schedule.get_by_date(date.today())
    visits = await journal.grades.student_visits()
```

The token is kept in memory only. The login flow is explicit:

```python
async with JournalClient() as journal:
    token = await journal.auth.login(
        username="...", password="...", application_key="..."
    )
```

Never commit credentials, tokens, cookies, or personal response fixtures.

## Resources and errors

Implemented resources are `auth`, `user`, `schedule`, `grades`/`progress`, `attendance`,
`feedback`, `ratings`, and `exercise`. HTTP failures map to typed exceptions such as `AuthenticationError`,
`AuthorizationError`, `NotFoundError`, `ValidationError`, and `RateLimitError`.

See [docs/api.md](docs/api.md) for the endpoint catalog and
[docs/reverse-engineering.md](docs/reverse-engineering.md) for evidence and limitations.

## Homework and practical work

```python
from ittop_journal import ExerciseStatus, ExerciseType

async with JournalClient(token="your-token") as journal:
    page = await journal.exercise.list(group_id=3, status=0, type=1, page=1)
    expired = await journal.exercise.PracticalWork.get_expired(group_id=3, page=1)
    async for exercise in journal.exercise.Homework.iter_all(
        group_id=3, status=ExerciseStatus.ACTIVE
    ):
        print(exercise.theme)
```

Both `Homework` and `PracticalWork` provide `get_expired`, `get_checked`,
`get_under_review`, `get_active`, and `get_deleted`. Each returns one page (up to six
records). `list` accepts `ExerciseStatus` and `ExerciseType` or their integer values.
`iter_all` also exists on `journal.exercise` and takes both status and type. It fetches pages
sequentially, stops at a page with fewer than six records, and waits one second between pages
by default. Configure `start_page`, `delay` (seconds), and `max_retries` (default 3). On HTTP
429 it retries with exponential backoff and respects `Retry-After` when provided; after the retry
limit, `RateLimitError` propagates. The server's rate limit is unknown, so this cannot guarantee
that a 429 will never occur. If the server repeats a page, iteration raises `APIError` rather
than continuing indefinitely. Cancel iteration normally to stop further requests.
