"""In-memory Drive and NotebookLM doubles for offline wrapper tests.

The switches on each fake reproduce the observed CLI quirks the wrapper
compensates for, such as slash-titled Docs briefly reporting `Untitled` and
ambiguous source adds that may or may not have created a source.
"""

from __future__ import annotations

from pathlib import Path

from gwscli_wrapper.drive_ops import DriveFile
from gwscli_wrapper.reading_docs import GwscliError

from nlm_llm_wiki.domain.errors import NotebookNotFoundError
from nlm_llm_wiki.domain.models import (
    NotebookRef,
    NotebookSource,
    SourceAddOutcome,
    SyncReport,
)

FOLDER_MIME = "application/vnd.google-apps.folder"
DOC_MIME = "application/vnd.google-apps.document"
PDF_MIME = "application/pdf"
JSON_MIME = "application/json"


class FakeDrive:
    """In-memory Drive tree with the DriveOperations surface used by the wrapper.

    `fail_create_titles` injects a creation failure, and trashing requires
    explicit `confirm=True` so tests catch any unconfirmed delete path.
    """

    def __init__(self) -> None:
        self.children: dict[str, list[str]] = {}
        self.files: dict[str, DriveFile] = {}
        self.contents: dict[str, str] = {}
        self.binary_uploads: list[tuple[str, Path]] = []
        self.text_replace_calls: list[tuple[str, str]] = []
        self.binary_replace_calls: list[str] = []
        self.trashed: set[str] = set()
        self.auth_error: Exception | None = None
        self.fail_create_titles: set[str] = set()
        self.title_resolver_map: dict[str, str] = {}
        self._counter = 0

    def _new_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter}"

    def add_existing(
        self,
        *,
        title: str,
        mime_type: str,
        parent_id: str,
        file_id: str | None = None,
        text: str | None = None,
        trashed: bool = False,
    ) -> DriveFile:
        identifier = file_id or self._new_id("file")
        item = DriveFile(
            file_id=identifier,
            title=title,
            mime_type=mime_type,
            parent_id=parent_id,
        )
        self.files[identifier] = item
        self.children.setdefault(parent_id, []).append(identifier)
        if text is not None:
            self.contents[identifier] = text
        if trashed:
            self.trashed.add(identifier)
        return item

    def check_auth(self) -> None:
        if self.auth_error is not None:
            raise self.auth_error

    def _active_children(self, parent_id: str) -> list[DriveFile]:
        return [
            self.files[file_id]
            for file_id in self.children.get(parent_id, [])
            if file_id not in self.trashed
        ]

    def find_child(
        self,
        parent_id: str,
        title: str,
        *,
        mime_type: str | None = None,
    ) -> DriveFile | None:
        matches = [
            item
            for item in self._active_children(parent_id)
            if item.title == title
            and (mime_type is None or item.mime_type == mime_type)
        ]
        if not matches:
            return None
        if len(matches) > 1:
            raise GwscliError(
                f"Multiple Drive files match title {title!r} under parent "
                f"{parent_id!r}."
            )
        return matches[0]

    def list_children(self, parent_id: str) -> list[DriveFile]:
        return list(self._active_children(parent_id))

    def get_file_metadata(self, file_id: str) -> DriveFile:
        return self.files[file_id]

    def create_folder(self, title: str, *, parent_id: str) -> DriveFile:
        return self.add_existing(
            title=title, mime_type=FOLDER_MIME, parent_id=parent_id
        )

    def create_text_file(
        self,
        title: str,
        *,
        parent_id: str,
        text: str,
        content_mime_type: str,
        convert_to_google_type: bool,
    ) -> DriveFile:
        if title in self.fail_create_titles:
            raise GwscliError("simulated Drive create failure")
        mime = (
            DOC_MIME
            if convert_to_google_type and content_mime_type == "text/markdown"
            else content_mime_type
        )
        created = self.add_existing(
            title=title,
            mime_type=mime,
            parent_id=parent_id,
            text=text,
        )
        self.title_resolver_map[created.file_id] = title
        return created

    def create_binary_file(
        self,
        title: str,
        *,
        parent_id: str,
        source_path: Path,
        content_mime_type: str,
    ) -> DriveFile:
        if title in self.fail_create_titles:
            raise GwscliError("simulated Drive create failure")
        created = self.add_existing(
            title=title,
            mime_type=content_mime_type,
            parent_id=parent_id,
        )
        self.binary_uploads.append((created.file_id, Path(source_path)))
        self.title_resolver_map[created.file_id] = title
        return created

    def replace_text_file(
        self,
        file_id: str,
        *,
        text: str,
        content_mime_type: str,
    ) -> None:
        self.text_replace_calls.append((file_id, text))
        self.contents[file_id] = text

    def replace_binary_file(
        self,
        file_id: str,
        *,
        source_path: Path,
        content_mime_type: str,
    ) -> None:
        self.binary_replace_calls.append(file_id)
        self.binary_uploads.append((file_id, Path(source_path)))

    def download_text(self, file_id: str) -> str:
        return self.contents[file_id]

    def trash_file(self, file_id: str, *, confirm: bool = False) -> None:
        if confirm is not True:
            raise GwscliError(
                "Trashing a Drive file requires explicit confirmation; "
                "pass confirm=True."
            )
        self.trashed.add(file_id)


class FakeNlm:
    """In-memory NotebookLM client with switches for observed CLI quirks.

    `untitled_titles` makes a source list once as `Untitled` before settling,
    `fail_add_once_for_titles` simulates an ambiguous add failure, and
    `fail_sync_shortfall` reports zero synced sources for a requested sync.
    """

    def __init__(self, drive: FakeDrive | None = None) -> None:
        self.notebooks: dict[str, NotebookRef] = {}
        self.sources: dict[str, list[NotebookSource]] = {}
        self.sync_calls: list[tuple[str, list[str]]] = []
        self.add_calls: list[tuple[str, str, str]] = []
        self.deleted_source_delete_calls = 0
        self._counter = 0
        self.drive = drive or FakeDrive()
        self.fail_sync_shortfall = False
        self.auth_error: Exception | None = None
        self.settle_untitled_once: set[str] = set()
        self.fail_add_once_for_titles: set[str] = set()
        self.untitled_titles: set[str] = set()
        self._failed_once: set[str] = set()
        self._untitled_once_done: set[str] = set()

    def _new_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter}"

    def add_notebook(self, notebook_id: str, title: str) -> NotebookRef:
        ref = NotebookRef(
            notebook_id=notebook_id,
            title=title,
            source_count=0,
            url=f"https://notebook.example/{notebook_id}",
        )
        self.notebooks[notebook_id] = ref
        self.sources[notebook_id] = []
        return ref

    def check_auth(self) -> None:
        if self.auth_error is not None:
            raise self.auth_error

    def list_notebooks(self) -> list[NotebookRef]:
        return list(self.notebooks.values())

    def get_notebook(self, notebook_id: str) -> NotebookRef:
        if notebook_id not in self.notebooks:
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} was not found.",
                code="notebook_not_found",
                details={"notebook_id": notebook_id},
            )
        return self.notebooks[notebook_id]

    def create_notebook(self, title: str) -> NotebookRef:
        identifier = self._new_id("notebook")
        return self.add_notebook(identifier, title)

    def list_drive_sources(self, notebook_id: str) -> list[NotebookSource]:
        if notebook_id not in self.notebooks:
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} was not found.",
                code="notebook_not_found",
                details={"notebook_id": notebook_id},
            )
        result = []
        for source in self.sources.get(notebook_id, []):
            if source.source_id in self.settle_untitled_once and source.source_id not in self._untitled_once_done:
                self._untitled_once_done.add(source.source_id)
                result.append(
                    NotebookSource(
                        source_id=source.source_id,
                        title="Untitled",
                        source_type=source.source_type,
                    )
                )
            else:
                result.append(source)
        return result

    def add_drive_source(
        self,
        notebook_id: str,
        drive_file_id: str,
        source_type: str,
        *,
        wait: bool = True,
    ) -> SourceAddOutcome:
        if notebook_id not in self.notebooks:
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} was not found.",
                code="notebook_not_found",
                details={"notebook_id": notebook_id},
            )
        title = self.drive.files[drive_file_id].title
        if (
            title in self.fail_add_once_for_titles
            and title not in self._failed_once
        ):
            self._failed_once.add(title)
            from nlm_llm_wiki.domain.errors import ExternalToolError

            raise ExternalToolError(
                "simulated ambiguous source add failure",
                code="nlm_timeout",
            )
        self.add_calls.append((notebook_id, drive_file_id, source_type))
        source_id = self._new_id("source")
        list_type = "google_docs" if source_type == "doc" else "pdf"
        source = NotebookSource(
            source_id=source_id,
            title=title,
            source_type=list_type,
        )
        self.sources.setdefault(notebook_id, []).append(source)
        if title in self.untitled_titles:
            self.settle_untitled_once.add(source_id)
        return SourceAddOutcome(
            source_id=source_id,
            title=title,
            source_type=source_type,
        )

    def sync_drive_sources(
        self,
        notebook_id: str,
        source_ids: list[str],
    ) -> SyncReport:
        if notebook_id not in self.notebooks:
            raise NotebookNotFoundError(
                f"Notebook {notebook_id!r} was not found.",
                code="notebook_not_found",
                details={"notebook_id": notebook_id},
            )
        identifiers = list(source_ids)
        self.sync_calls.append((notebook_id, identifiers))
        existing_ids = {
            source.source_id for source in self.sources.get(notebook_id, [])
        }
        reported = (
            0
            if self.fail_sync_shortfall
            else sum(1 for identifier in identifiers if identifier in existing_ids)
        )
        return SyncReport(
            requested_count=len(identifiers),
            reported_synced_count=reported,
            message=f"Synced {reported} source(s)",
        )

    def add_existing_source(self, notebook_id: str, title: str, source_type: str) -> NotebookSource:
        source = NotebookSource(
            source_id=self._new_id("source"),
            title=title,
            source_type=source_type,
        )
        self.sources.setdefault(notebook_id, []).append(source)
        return source
