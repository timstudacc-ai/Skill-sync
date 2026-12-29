class NlmWikiError(Exception):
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
