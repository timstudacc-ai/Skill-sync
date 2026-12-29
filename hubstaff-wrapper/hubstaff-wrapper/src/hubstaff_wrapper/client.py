"""Thin HTTP client for the Hubstaff Tasks API v1.

Owns request retry, error translation, and cursor pagination. Authentication
is delegated to :mod:`hubstaff_wrapper.auth`; every 401/403 is surfaced as
``AuthError`` with manual refresh guidance.
"""

from __future__ import annotations

import time
from typing import Any, Iterator

import requests

from .auth import load_access_token
from .errors import ApiError, AuthError, PaginationError

DEFAULT_BASE_URL = "https://tasks.hubstaff.com/api/v1"


class HubstaffClient:
    """Sends authenticated v1 requests and paginates collection endpoints.

    Passing ``access_token`` skips token loading for the lifetime of the
    client; otherwise the token is loaded lazily on the first request so
    constructing the client has no credential side effects.
    """

    def __init__(
        self,
        access_token: str | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 30,
        session: requests.Session | None = None,
        max_retries: int = 3,
    ) -> None:
        self._token = access_token.strip() if access_token else None
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = session or requests.Session()

    def _get_token(self) -> str:
        if self._token is not None:
            return self._token
        return load_access_token(timeout=self.timeout)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._get_token()}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _sleep_for_retry(self, response: requests.Response, attempt: int) -> None:
        """Wait before retrying a 429, preferring the server's Retry-After."""
        retry_after = response.headers.get("Retry-After")
        delay: float | None = None
        if retry_after:
            try:
                delay = max(0.0, float(retry_after))
            except ValueError:
                delay = None
        if delay is None:
            # Exponentially back off when the server sends no usable hint.
            delay = float(min(30, 1 << (attempt - 1)))
        time.sleep(delay)

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        expected: tuple[int, ...] = (200, 201, 204),
    ) -> Any:
        """Send one request and return decoded JSON (``{}`` for empty bodies).

        Only HTTP 429 is retried. Network failures raise ``ApiError`` with
        status 0; 401/403 raise ``AuthError`` so callers stop instead of
        retrying with the same rejected token.
        """
        url = f"{self.base_url}/{path.lstrip('/')}"
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.request(
                    method,
                    url,
                    headers=self._headers(),
                    params=params,
                    json=json_body,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                raise ApiError(0, method, path, f"network error: {exc}") from exc

            if response.status_code in expected:
                if response.status_code == 204 or not response.content:
                    return {}
                try:
                    return response.json()
                except ValueError as exc:
                    raise ApiError(
                        response.status_code,
                        method,
                        path,
                        "response was not valid JSON",
                    ) from exc

            if response.status_code == 429 and attempt < self.max_retries:
                self._sleep_for_retry(response, attempt)
                continue

            payload: Any = None
            message = response.text[:500]
            code = ""
            try:
                payload = response.json()
                if isinstance(payload, dict):
                    code = str(payload.get("code") or payload.get("error") or "")
                    message = str(
                        payload.get("error_description")
                        or payload.get("message")
                        or payload.get("error")
                        or message
                    )
            except ValueError:
                pass

            if response.status_code in (401, 403):
                raise AuthError(
                    f"Hubstaff Tasks API rejected credentials on {method} {path} "
                    f"(HTTP {response.status_code}): {message}. Run `hubstaff check` "
                    "to refresh the access token or set HUBSTAFF_ACCESS_TOKEN."
                )
            raise ApiError(response.status_code, method, path, message, code, payload)
        raise ApiError(429, method, path, "rate limit retries exhausted")

    def iter_collection(
        self,
        path: str,
        key: str,
        *,
        params: dict[str, Any] | None = None,
        page_limit: int = 100,
    ) -> Iterator[list[dict[str, Any]]]:
        """Yield pages from a v1 collection until an empty page is returned.

        v1 pagination has no next-token; the next cursor is the last row's id
        plus one. Non-advancing cursors raise ``PaginationError`` instead of
        spinning forever on malformed server data.
        """
        cursor = 0
        seen_cursors = {cursor}
        while True:
            query = dict(params or {})
            query["page_start_id"] = cursor
            query["page_limit"] = page_limit
            payload = self.request("GET", path, params=query)
            rows = payload.get(key) if isinstance(payload, dict) else None
            if not rows:
                return
            if not isinstance(rows, list):
                raise PaginationError(
                    f"Expected list at {key!r} from GET {path}, got {type(rows).__name__}"
                )
            yield rows
            last = rows[-1]
            last_id = last.get("id")
            if isinstance(last_id, bool) or not isinstance(last_id, int):
                raise PaginationError(
                    f"Cannot paginate GET {path}: last item has no integer id"
                )
            next_cursor = last_id + 1
            if next_cursor in seen_cursors:
                raise PaginationError(
                    f"Pagination cursor did not advance for GET {path}: {next_cursor}"
                )
            seen_cursors.add(next_cursor)
            cursor = next_cursor

    def collect_collection(
        self,
        path: str,
        key: str,
        *,
        params: dict[str, Any] | None = None,
        page_limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Return every row from a paginated v1 collection endpoint."""
        items: list[dict[str, Any]] = []
        for page in self.iter_collection(path, key, params=params, page_limit=page_limit):
            items.extend(page)
        return items

    def list_projects(self, status: str = "active") -> list[dict[str, Any]]:
        """List projects in one lifecycle status (``active`` or ``archived``)."""
        return self.collect_collection("/projects", "projects", params={"status": status})

    def get_project(self, project_id: int) -> dict[str, Any]:
        return self.request("GET", f"/projects/{project_id}")

    def list_project_lists(
        self, project_id: int, *, include_removed: bool = False
    ) -> list[dict[str, Any]]:
        """List task lists in a project; ``include_removed`` also returns deleted ones."""
        params = {"removed": "true"} if include_removed else None
        return self.collect_collection(
            f"/projects/{project_id}/lists", "lists", params=params
        )

    def list_project_tasks(self, project_id: int) -> list[dict[str, Any]]:
        """Return every task in a project."""
        return self.collect_collection(f"/projects/{project_id}/tasks", "tasks")

    def list_project_members(self, project_id: int) -> list[dict[str, Any]]:
        """Return every member of a project."""
        return self.collect_collection(f"/projects/{project_id}/members", "members")

    def list_project_labels(self, project_id: int) -> list[dict[str, Any]]:
        """Return every label defined in a project."""
        return self.collect_collection(f"/projects/{project_id}/labels", "labels")

    def get_task(self, task_id: int) -> dict[str, Any]:
        return self.request("GET", f"/tasks/{task_id}")

    def update_task(self, task_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        """PATCH a task; v1 has no lock version, so callers diff before sending."""
        return self.request("PATCH", f"/tasks/{task_id}", json_body=payload)

    def create_task(self, list_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/lists/{list_id}/tasks", json_body=payload)

    def list_task_attachments(self, task_id: int) -> list[dict[str, Any]]:
        """Return attachment metadata; v1 does not support uploading attachments."""
        return self.collect_collection(f"/tasks/{task_id}/attachments", "attachments")

    def list_task_comments(self, task_id: int) -> list[dict[str, Any]]:
        return self.collect_collection(f"/tasks/{task_id}/comments", "comments")

    def create_comment(self, task_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        """Append one comment; the v1 API rejects attachments and has no edit/delete."""
        return self.request("POST", f"/tasks/{task_id}/comments", json_body=payload)
