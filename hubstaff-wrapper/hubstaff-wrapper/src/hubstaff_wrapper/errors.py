from __future__ import annotations

from typing import Any


class HubstaffError(Exception):
    pass


class AuthError(HubstaffError):
    pass


class ValidationError(HubstaffError):
    pass


class ApiError(HubstaffError):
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
    pass


class AmbiguousNameError(HubstaffError):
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
    pass


class UnknownWriteOutcomeError(HubstaffError):
    pass
