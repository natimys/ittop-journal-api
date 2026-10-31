from unittest.mock import patch

import httpx
import pytest
import respx

from ittop_journal import APIError, ExerciseStatus, ExerciseType, JournalClient, RateLimitError

URL = "https://msapi.top-academy.ru/api/v2/homework/operations/list"
ITEM = {
    "id": 897, "id_spec": 45, "subject_source": 1, "subject_id": 45,
    "id_teach": 56, "id_group": 3, "fio_teach": "Teacher", "theme": "Theme",
    "completion_time": "2026-10-30", "creation_time": "2026-10-20",
    "overdue_time": "2026-10-31", "filename": None, "file_path": "https://example.com/file",
    "comment": "", "name_spec": "Subject", "status": 0, "common_status": None,
    "homework_stud": {"id": 1, "filename": "", "file_path": None, "tmp_file": None,
                      "mark": 1, "creation_time": "2026-10-29", "stud_answer": None,
                      "auto_mark": True},
    "homework_comment": None, "cover_image": None,
}


@pytest.mark.asyncio
@pytest.mark.parametrize("kind,type_id", [("Homework", 0), ("PracticalWork", 1)])
@pytest.mark.parametrize("method,status", [("get_expired", 0), ("get_checked", 1),
    ("get_under_review", 2), ("get_active", 3), ("get_deleted", 5)])
@respx.mock
async def test_convenience_methods(kind, type_id, method, status):
    route = respx.get(URL, params={"group_id": 3, "status": status, "type": type_id, "page": 2})
    route.mock(return_value=httpx.Response(200, json=[ITEM]))
    async with JournalClient() as client:
        result = await getattr(getattr(client.exercise, kind), method)(3, page=2)
    assert route.called
    assert result[0].homework_stud.auto_mark is True
    assert result[0].completion_time.isoformat() == "2026-10-30"


@pytest.mark.asyncio
@respx.mock
async def test_pagination_retries_429_and_stops_on_short_page():
    route = respx.get(URL).mock(side_effect=[
        httpx.Response(200, json=[ITEM] * 6),
        httpx.Response(429, headers={"Retry-After": "4"}),
        httpx.Response(200, json=[ITEM]),
    ])
    with patch("ittop_journal.resources.asyncio.sleep", autospec=True) as sleep:
        async with JournalClient() as client:
            items = [item async for item in client.exercise.iter_all(
                3, ExerciseStatus.EXPIRED, ExerciseType.HOMEWORK, delay=0.5)]
    assert len(items) == 7
    assert [call.request.url.params["page"] for call in route.calls] == ["1", "2", "2"]
    assert [call.args[0] for call in sleep.await_args_list] == [0.5, 4.0]


@pytest.mark.asyncio
@respx.mock
async def test_pagination_exhausts_retries():
    respx.get(URL).mock(return_value=httpx.Response(429))
    with patch("ittop_journal.resources.asyncio.sleep", autospec=True):
        async with JournalClient() as client:
            with pytest.raises(RateLimitError):
                _ = [item async for item in client.exercise.Homework.iter_all(3, 0, max_retries=1)]


@pytest.mark.asyncio
@respx.mock
async def test_pagination_stops_if_server_repeats_page():
    respx.get(URL).mock(return_value=httpx.Response(200, json=[ITEM] * 6))
    with patch("ittop_journal.resources.asyncio.sleep", autospec=True):
        async with JournalClient() as client:
            with pytest.raises(APIError, match="repeated a page"):
                _ = [item async for item in client.exercise.Homework.iter_all(3, 0)]
