"""Logical resource groups for the Journal API."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from enum import IntEnum
from typing import Any

from .exceptions import APIError, RateLimitError
from .models import (
    AuthToken,
    EvaluationLesson,
    Exercise,
    Feedback,
    MetricPoint,
    RatingEntry,
    ScheduleLesson,
    UserInfo,
    VisitRecord,
    parse_many,
    parse_one,
)
from .transport import JournalTransport


class Resource:
    def __init__(self, transport: JournalTransport) -> None:
        self._transport = transport


class ExerciseStatus(IntEnum):
    EXPIRED = 0
    CHECKED = 1
    UNDER_REVIEW = 2
    ACTIVE = 3
    DELETED = 5


class ExerciseType(IntEnum):
    HOMEWORK = 0
    PRACTICAL_WORK = 1


class _ExerciseTypeResource(Resource):
    def __init__(self, resource: ExerciseResource, exercise_type: ExerciseType) -> None:
        self._resource = resource
        self._type = exercise_type

    async def get_expired(self, group_id: int, page: int = 1) -> list[Exercise]:
        return await self._resource.list(group_id, ExerciseStatus.EXPIRED, self._type, page)

    async def get_checked(self, group_id: int, page: int = 1) -> list[Exercise]:
        return await self._resource.list(group_id, ExerciseStatus.CHECKED, self._type, page)

    async def get_under_review(self, group_id: int, page: int = 1) -> list[Exercise]:
        return await self._resource.list(group_id, ExerciseStatus.UNDER_REVIEW, self._type, page)

    async def get_active(self, group_id: int, page: int = 1) -> list[Exercise]:
        return await self._resource.list(group_id, ExerciseStatus.ACTIVE, self._type, page)

    async def get_deleted(self, group_id: int, page: int = 1) -> list[Exercise]:
        return await self._resource.list(group_id, ExerciseStatus.DELETED, self._type, page)

    def iter_all(
        self, group_id: int, status: ExerciseStatus | int, **kwargs: Any
    ) -> AsyncIterator[Exercise]:
        return self._resource.iter_all(group_id, status, self._type, **kwargs)


class ExerciseResource(Resource):
    """Fetch homework and practical work, one page or a paced stream at a time."""

    def __init__(self, transport: JournalTransport) -> None:
        super().__init__(transport)
        self.Homework = _ExerciseTypeResource(self, ExerciseType.HOMEWORK)
        self.PracticalWork = _ExerciseTypeResource(self, ExerciseType.PRACTICAL_WORK)

    async def list(
        self, group_id: int, status: ExerciseStatus | int, type: ExerciseType | int, page: int = 1
    ) -> list[Exercise]:
        if page < 1:
            raise ValueError("page must be at least 1")
        status, type = ExerciseStatus(status), ExerciseType(type)
        return parse_many(
            Exercise,
            await self._transport.request(
                "GET", "/homework/operations/list",
                params={
                    "group_id": group_id, "status": int(status), "type": int(type), "page": page
                },
            ),
        )  # type: ignore[return-value]

    async def iter_all(
        self, group_id: int, status: ExerciseStatus | int, type: ExerciseType | int, *,
        start_page: int = 1, delay: float = 1.0, max_retries: int = 3,
    ) -> AsyncIterator[Exercise]:
        """Yield records sequentially; retry 429 with Retry-After or exponential backoff."""
        if start_page < 1 or delay < 0 or max_retries < 0:
            raise ValueError(
                "start_page must be positive; delay and max_retries must be non-negative"
            )
        page = start_page
        seen_pages: set[tuple[int, ...]] = set()
        while True:
            for attempt in range(max_retries + 1):
                try:
                    items = await self.list(group_id, status, type, page)
                    break
                except RateLimitError as exc:
                    if attempt == max_retries:
                        raise
                    wait = max(delay, 1.0) * 2**attempt
                    if exc.retry_after:
                        try:
                            wait = max(wait, float(exc.retry_after))
                        except ValueError:
                            try:
                                retry_date = parsedate_to_datetime(exc.retry_after)
                                wait = max(wait, (retry_date - datetime.now(UTC)).total_seconds())
                            except (TypeError, ValueError, OverflowError):
                                pass
                    await asyncio.sleep(wait)
            page_ids = tuple(item.id for item in items)
            if items and page_ids in seen_pages:
                raise APIError(f"Exercise API repeated a page at page {page}")
            if items:
                seen_pages.add(page_ids)
            for item in items:
                yield item
            if len(items) < 6:
                return
            page += 1
            await asyncio.sleep(delay)


class AuthResource(Resource):
    async def login(self, username: str, password: str, application_key: str) -> AuthToken:
        """Exchange credentials and the frontend application key for a bearer token."""
        payload = await self._transport.request(
            "POST",
            "/auth/login",
            json={"username": username, "password": password, "application_key": application_key},
        )
        token = parse_one(AuthToken, payload)
        self._transport.token = token.access_token
        return token  # type: ignore[return-value]


class UserResource(Resource):
    async def get_info(self) -> UserInfo:
        """Return the authenticated student's profile/group information."""
        return parse_one(
            UserInfo,
            await self._transport.request("GET", "/settings/user-info"),
        )  # type: ignore[return-value]


class ScheduleResource(Resource):
    async def get_by_date(self, date_filter: date | str) -> list[ScheduleLesson]:
        """Return lessons for one calendar date."""
        value = date_filter.isoformat() if isinstance(date_filter, date) else date_filter
        return parse_many(
            ScheduleLesson,
            await self._transport.request(
                "GET", "/schedule/operations/get-by-date", params={"date_filter": value}
            ),
        )  # type: ignore[return-value]

    async def get_by_date_range(
        self, date_start: date | str, date_end: date | str
    ) -> list[ScheduleLesson]:
        """Return lessons between two calendar dates, inclusive."""
        start = date_start.isoformat() if isinstance(date_start, date) else date_start
        end = date_end.isoformat() if isinstance(date_end, date) else date_end
        return parse_many(
            ScheduleLesson,
            await self._transport.request(
                "GET",
                "/schedule/operations/get-by-date-range",
                params={"date_start": start, "date_end": end},
            ),
        )  # type: ignore[return-value]


class GradesResource(Resource):
    async def student_visits(self) -> list[VisitRecord]:
        """Return the attendance/grade ledger shown by the grades page."""
        return parse_many(
            VisitRecord,
            await self._transport.request("GET", "/progress/operations/student-visits"),
        )  # type: ignore[return-value]

    async def average_progress(self) -> list[MetricPoint]:
        """Return monthly average-grade chart data."""
        return parse_many(
            MetricPoint,
            await self._transport.request("GET", "/dashboard/chart/average-progress"),
        )  # type: ignore[return-value]


class AttendanceResource(Resource):
    async def chart(self) -> list[MetricPoint]:
        """Return attendance chart data."""
        return parse_many(
            MetricPoint,
            await self._transport.request("GET", "/dashboard/chart/attendance"),
        )  # type: ignore[return-value]


class FeedbackResource(Resource):
    async def list(self) -> list[Feedback]:
        """Return teacher feedback/reviews shown on the feedback page."""
        return parse_many(
            Feedback,
            await self._transport.request("GET", "/reviews/index/list"),
        )  # type: ignore[return-value]

    async def evaluation_lessons(self) -> list[EvaluationLesson]:
        """Return lessons that can be evaluated by the student."""
        return parse_many(
            EvaluationLesson,
            await self._transport.request("GET", "/feedback/students/evaluate-lesson-list"),
        )  # type: ignore[return-value]

    async def evaluate_lesson(self, payload: dict[str, Any]) -> Any:
        """Submit a lesson evaluation; this mutates server state."""
        return await self._transport.request(
            "POST", "/feedback/students/evaluate-lesson", json=payload
        )


class RatingsResource(Resource):
    async def group(self) -> list[RatingEntry]:
        """Return the group leaderboard."""
        return parse_many(
            RatingEntry,
            await self._transport.request("GET", "/dashboard/progress/leader-group"),
        )  # type: ignore[return-value]

    async def stream(self) -> list[RatingEntry]:
        """Return the stream leaderboard."""
        return parse_many(
            RatingEntry,
            await self._transport.request("GET", "/dashboard/progress/leader-stream"),
        )  # type: ignore[return-value]


class RawResource(Resource):
    async def get(self, path: str, **kwargs: Any) -> Any:
        """Call a manually verified path while its schema is still documented."""
        return await self._transport.request("GET", path, **kwargs)
