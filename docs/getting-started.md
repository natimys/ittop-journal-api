# Установка и работа с клиентом

## Требования и установка

Требуется Python 3.11 или новее. Зависимости: `httpx>=0.27,<1` и `pydantic>=2,<3`.

```bash
uv add git+https://github.com/natimys/ittop-journal-api
```

Для локальной разработки из корня репозитория: `uv sync --extra dev`.

## Первые запросы

Методы клиента асинхронные. Контекстный менеджер закрывает HTTP-клиент, созданный библиотекой.

```python
import asyncio
from datetime import date
from ittop_journal import JournalClient

async def main():
    async with JournalClient(token="YOUR_TOKEN") as journal:
        profile = await journal.user.get_info()
        lessons = await journal.schedule.get_by_date(date.today())
        print(profile, lessons)

asyncio.run(main())
```

Также можно получить токен с помощью `await journal.auth.login(username, password, application_key)`. Метод возвращает `AuthToken` и сохраняет `access_token` в памяти клиента; он будет отправляться как `Authorization: Bearer ...`. Ключ приложения библиотека не предоставляет. Текущий токен доступен через `journal.token`. Автоматическое обновление, выход и сохранение токена не реализованы. Не помещайте учётные данные, токены, cookies и персональные ответы в репозиторий.

## Настройка JournalClient

Все аргументы конструктора именованные:

| Аргумент | Назначение |
|---|---|
| `token=None` | Начальный bearer-токен. |
| `cookies=None` | Словарь cookies или `httpx.Cookies`. |
| `base_url=JournalClient.BASE_URL` | Базовый URL; по умолчанию `https://msapi.top-academy.ru/api/v2`. |
| `timeout=20.0` | Таймаут в секундах или `httpx.Timeout`. |
| `headers=None` | Дополнительные или заменяющие заголовки HTTP-клиента. |
| `http_client=None` | Собственный `httpx.AsyncClient`. |

При создании собственного HTTP-клиента библиотека задаёт заголовки `Accept`, `User-Agent`, `Origin`, `Referer` и `follow_redirects=True`; переданные `headers` обновляют эти значения. Если передан `http_client`, его конфигурация, включая base URL, cookies, timeout, заголовки и redirects, остаётся ответственностью вызывающего кода: перечисленные аргументы конструктора к нему не применяются. Bearer-токен добавляется отдельно к каждому запросу. Внешний клиент библиотека не закрывает; его нужно закрыть самостоятельно. Без `async with` вызовите `await journal.aclose()`.

## Ошибки

`JournalError` — базовый класс ошибок SDK; `APIError` наследуется от него. HTTP-ответы 401, 403, 404, 422 и 429 преобразуются соответственно в `AuthenticationError`, `AuthorizationError`, `NotFoundError`, `ValidationError` и `RateLimitError`; остальные статусы от 400 — в `APIError`. Сетевые ошибки HTTPX оборачиваются в `APIError` с исходной ошибкой в `__cause__`.

У `APIError` доступны `status_code`, `method`, `url`, `response` и `retry_after`: для сетевых ошибок и ошибок пагинации некоторые значения отсутствуют. `response` содержит JSON ответа либо до 1000 символов текста. Сообщение может содержать данные сервера, поэтому не выводите ошибки и ответы в общедоступные журналы без проверки.

Ошибки проверки моделей Pydantic распространяются как `pydantic.ValidationError`, а не как одноимённая ошибка SDK. Некорректные параметры пагинации и значения перечислений вызывают `ValueError`. Повторные запросы при 429 выполняет только итератор заданий; остальные методы автоматически не повторяются.
