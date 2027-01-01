"""Typed error hierarchy carrying the machine-readable report codes.

The CLI maps these classes to exit codes and the report writer copies `code`
and `message` into error entries, so the class and code values are part of the
external contract.
"""


class NlmWikiError(Exception):
    """Base error with a stable report code and optional structured details.

    Args:
        message: Human-readable description copied into the report.
        code: Overrides the class default machine-readable code.
        details: Extra context for logging or exit-code-independent handling;
            copied so callers cannot mutate the stored error.

    Note:
        `details` is never serialized into the report; only `code`, `message`,
        and the path/notebook extracted in the CLI reach the caller.
    """

    code: str = "nlm_wiki_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.details = dict(details) if details is not None else {}

    def __str__(self) -> str:
        return self.message


class UsageError(NlmWikiError):
    code = "usage_error"


class LocalInputError(NlmWikiError):
    code = "local_input_error"


class RemoteStateError(NlmWikiError):
    code = "remote_state_error"


class AuthenticationError(NlmWikiError):
    code = "auth_failed"


class ExternalToolError(NlmWikiError):
    code = "external_tool_error"


class NotebookNotFoundError(RemoteStateError):
    code = "notebook_not_found"


class DocumentRenderError(ExternalToolError):
    code = "document_render_failed"


class ItemError(NlmWikiError):
    code = "item_error"
