"""Exception hierarchy for the Hubstaff Tasks wrapper.

Every failure a CLI or script is expected to handle derives from
``HubstaffError``, so the CLIs can map all expected failures to exit code 1
without catching broad built-in exceptions.
"""

from __future__ import annotations

from typing import Any


class HubstaffError(Exception):
    """Base class for expected wrapper failures."""


class AuthError(HubstaffError):
    """Missing, expired, rejected, or unrefreshable Hubstaff credentials."""


class ValidationError(HubstaffError):
    """Invalid user input (JSON fields, names, or rendered values)."""


class ApiError(HubstaffError):
    """Non-success HTTP response from the Hubstaff Tasks API.

    ``status`` is 0 when the request failed before an HTTP response arrived.
    ``code`` and ``payload`` preserve any API error envelope for inspection.
    """

    def __init__(
        self,
        status: int,
        method: str,
        path: str,
        message: str = "",
        code: str = "",
        payload: Any = None,
    ) -> None:
        self.status = status
        self.method = method
        self.path = path
        self.message = message
        self.code = code
        self.payload = payload
        detail = f"{method} {path} failed with HTTP {status}"
        if code:
            detail += f" ({code})"
        if message:
            detail += f": {message}"
        super().__init__(detail)


class NotFoundError(HubstaffError):
    """A requested task, project, list, member, or label does not exist."""


class AmbiguousNameError(HubstaffError):
    """More than one resource matches a name; ``candidates`` lists each match.

    Ambiguous names are never cached, so the caller can disambiguate and rerun.
    """

    def __init__(self, kind: str, name: str, candidates: list[dict[str, Any]]) -> None:
        self.kind = kind
        self.name = name
        self.candidates = candidates
        summary = ", ".join(
            f"{item.get('id')}:{item.get('name') or item.get('subject')}"
            for item in candidates
        )
        super().__init__(f"Ambiguous {kind} name {name!r}: {summary}")


class PaginationError(HubstaffError):
    """A collection response could not be paginated safely."""


class UnknownWriteOutcomeError(HubstaffError):
    """A write failed after sending, so the server may or may not have applied it.

    Callers must verify remote state before retrying to avoid duplicates.
    """
