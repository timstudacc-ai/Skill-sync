from __future__ import annotations

import pytest
import requests

from hubstaff_wrapper.client import HubstaffClient
from hubstaff_wrapper.errors import ApiError, AuthError, PaginationError
from tests.conftest import FakeResponse, FakeSession


def test_client_uses_bearer_and_nested_json():
    session = FakeSession([FakeResponse(201, {"task": {"id": 1}})])
    client = HubstaffClient("secret", session=session)
    result = client.create_task(7, {"task": {"subject": "Hello"}})
    assert result["task"]["id"] == 1
    call = session.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://tasks.hubstaff.com/api/v1/lists/7/tasks"
    assert call["headers"]["Authorization"] == "Bearer secret"
    assert call["json"] == {"task": {"subject": "Hello"}}


def test_collect_paginates_until_empty(monkeypatch):
    session = FakeSession(
        [
            FakeResponse(200, {"projects": [{"id": 1}, {"id": 2}]}),
            FakeResponse(200, {"projects": [{"id": 3}]}),
            FakeResponse(200, {"projects": []}),
        ]
    )
    client = HubstaffClient("t", session=session)
    projects = client.list_projects()
    assert [item["id"] for item in projects] == [1, 2, 3]
    starts = [call["params"]["page_start_id"] for call in session.calls]
    assert starts == [0, 3, 4]
    assert all(call["params"]["page_limit"] == 100 for call in session.calls)


def test_pagination_rejects_stuck_cursor():
    session = FakeSession(
        [
            FakeResponse(200, {"projects": [{"id": 1}]}),
            FakeResponse(200, {"projects": []}),
        ]
    )
    client = HubstaffClient("t", session=session)
    assert [item["id"] for item in client.list_projects()] == [1]
    assert session.calls[1]["params"]["page_start_id"] == 2
    bad_session = FakeSession([FakeResponse(200, {"projects": [{"id": "x"}]})])
    with pytest.raises(PaginationError):
        HubstaffClient("t", session=bad_session).list_projects()


def test_429_retries_then_succeeds(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr("hubstaff_wrapper.client.time.sleep", sleeps.append)
    session = FakeSession(
        [
            FakeResponse(429, {"error": "rate_limit"}, headers={"Retry-After": "2"}),
            FakeResponse(200, {"projects": []}),
        ]
    )
    client = HubstaffClient("t", session=session)
    assert client.list_projects() == []
    assert sleeps == [2.0]
    assert len(session.calls) == 2


def test_non_transient_errors_are_not_retried():
    session = FakeSession([FakeResponse(400, {"error": "bad", "code": "invalid"})])
    client = HubstaffClient("t", session=session)
    try:
        client.get_task(5)
        raise AssertionError("expected ApiError")
    except ApiError as exc:
        assert exc.status == 400
        assert exc.code == "invalid"
    assert len(session.calls) == 1


def test_401_raises_auth_error():
    session = FakeSession([FakeResponse(401, {"error": "invalid_token"})])
    client = HubstaffClient("SECRET_TOKEN_VALUE", session=session)
    with pytest.raises(AuthError) as excinfo:
        client.get_task(5)
    assert "invalid_token" in str(excinfo.value)
    assert "SECRET_TOKEN_VALUE" not in str(excinfo.value)


def test_network_error_raises_api_error_status_zero():
    session = FakeSession([requests.ConnectionError("boom")])
    client = HubstaffClient("t", session=session)
    try:
        client.get_task(5)
        raise AssertionError("expected ApiError")
    except ApiError as exc:
        assert exc.status == 0


def test_client_gets_fresh_token_for_each_request(monkeypatch):
    tokens = iter(["first", "second"])
    monkeypatch.setattr(
        "hubstaff_wrapper.client.load_access_token",
        lambda **kwargs: next(tokens),
    )
    session = FakeSession(
        [
            FakeResponse(200, {"task": {"id": 1}}),
            FakeResponse(200, {"task": {"id": 2}}),
        ]
    )
    client = HubstaffClient(session=session)
    client.get_task(1)
    client.get_task(2)
    auth_headers = [call["headers"]["Authorization"] for call in session.calls]
    assert auth_headers == ["Bearer first", "Bearer second"]
