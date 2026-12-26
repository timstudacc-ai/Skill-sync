"""Offline tests for generic Google Drive operations."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gwscli_wrapper.drive_ops import (
    DriveBinaryIO,
    DriveClient,
    DriveFile,
    DriveOperations,
    DriveSearch,
    DriveTextIO,
)
from gwscli_wrapper.drive_ops.common import parse_drive_file
from gwscli_wrapper.reading_docs import GwscliError

RUN = "gwscli_wrapper.drive_ops.common.subprocess.run"
WHICH = "gwscli_wrapper.drive_ops.common.shutil.which"


def _completed(
    payload=None,
    *,
    code=0,
    stdout=None,
    stderr="",
):
    if stdout is None:
        stdout = json.dumps(payload)
    return subprocess.CompletedProcess(
        args=[], returncode=code, stdout=stdout, stderr=stderr
    )


class DriveFileParsingTests(unittest.TestCase):
    def test_parses_complete_file(self):
        payload = {
            "id": "file-1",
            "title": "Example",
            "mimeType": "application/json",
            "parentId": "folder-1",
            "modifiedTime": "2026-12-26T10:00:00Z",
            "fileSize": "1234",
            "viewUrl": "https://drive.google.com/file/d/file-1",
        }
        parsed = parse_drive_file(payload)
        self.assertEqual(
            parsed,
            DriveFile(
                file_id="file-1",
                title="Example",
                mime_type="application/json",
                parent_id="folder-1",
                modified_time="2026-12-26T10:00:00Z",
                size_bytes=1234,
                view_url="https://drive.google.com/file/d/file-1",
            ),
        )

    def test_parses_minimal_file(self):
        parsed = parse_drive_file({"id": "file-1"})
        self.assertEqual(
            parsed,
            DriveFile(
                file_id="file-1",
                title="",
                mime_type="",
                parent_id=None,
                modified_time=None,
                size_bytes=None,
                view_url="",
            ),
        )

    def test_non_numeric_file_size_is_none(self):
        parsed = parse_drive_file({"id": "file-1", "fileSize": "unknown"})
        self.assertIsNone(parsed.size_bytes)

    def test_missing_id_raises(self):
        with self.assertRaisesRegex(GwscliError, "missing non-empty 'id'"):
            parse_drive_file({"title": "Example"})

    def test_non_object_raises(self):
        with self.assertRaisesRegex(GwscliError, "JSON object"):
            parse_drive_file(["file-1"])


class DriveClientAuthTests(unittest.TestCase):
    def test_check_auth_accepts_refreshed_token_output(self):
        output = (
            "Refreshing expired OAuth token...\n"
            "Granted scopes: drive\n"
            "Logged in as the following user:\n"
            '{"name": "Example User", "emailAddress": "user@example.test"}'
        )
        with patch(WHICH, return_value="gwscli"), patch(
            RUN, return_value=_completed(stdout=output)
        ) as run:
            DriveClient(timeout=7).check_auth()
        arguments = run.call_args.args[0]
        self.assertEqual(arguments, ["gwscli", "auth", "status"])
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["timeout"], 7)
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")

    def test_check_auth_nonzero_exit_includes_manual_guidance(self):
        with patch(WHICH, return_value="gwscli"), patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="invalid_grant"
            ),
        ):
            with self.assertRaisesRegex(
                GwscliError, "invalid_grant.*manually"
            ):
                DriveClient().check_auth()

    def test_check_auth_missing_login_includes_manual_guidance(self):
        with patch(WHICH, return_value="gwscli"), patch(
            RUN,
            return_value=_completed(stdout="No stored credentials"),
        ):
            with self.assertRaisesRegex(
                GwscliError, "logged-in user.*manually"
            ):
                DriveClient().check_auth()

    def test_drive_client_is_authentication_only(self):
        client = DriveClient(executable="gwscli")
        self.assertFalse(hasattr(client, "create_text_file"))
        self.assertFalse(hasattr(client, "search_files"))

    def test_missing_cli_is_reported(self):
        with patch(WHICH, return_value=None):
            with self.assertRaisesRegex(GwscliError, "not found on PATH"):
                DriveClient().check_auth()

    def test_invalid_timeout_is_rejected(self):
        with self.assertRaisesRegex(GwscliError, "timeout"):
            DriveClient(timeout=0)


class DriveSearchTests(unittest.TestCase):
    def test_search_paginates_and_deduplicates(self):
        first = {
            "files": [
                {"id": "one", "title": "One"},
                {"id": "two", "title": "Two"},
            ],
            "nextPageToken": "page-2",
        }
        second = {
            "files": [
                {"id": "two", "title": "Two"},
                {"id": "three", "title": "Three"},
            ]
        }
        with patch(
            RUN, side_effect=[_completed(first), _completed(second)]
        ) as run:
            results = DriveSearch(executable="gwscli").search_files(
                "parentId = 'folder-1' and trashed = false",
                page_size=25,
            )
        self.assertEqual([item.file_id for item in results], ["one", "two", "three"])
        self.assertEqual(run.call_count, 2)
        self.assertEqual(
            run.call_args_list[0].args[0],
            [
                "gwscli",
                "drive",
                "search_files",
                "--query",
                "parentId = 'folder-1' and trashed = false",
                "--excludeContentSnippets",
                "--pageSize",
                "25",
            ],
        )
        self.assertEqual(
            run.call_args_list[1].args[0],
            [
                "gwscli",
                "drive",
                "search_files",
                "--query",
                "parentId = 'folder-1' and trashed = false",
                "--excludeContentSnippets",
                "--pageSize",
                "25",
                "--pageToken",
                "page-2",
            ],
        )
        for call in run.call_args_list:
            self.assertFalse(call.kwargs["shell"])
            self.assertEqual(call.kwargs["env"]["NO_COLOR"], "1")
            self.assertEqual(call.kwargs["timeout"], 60)

    def test_search_rejects_invalid_page_size(self):
        searcher = DriveSearch(executable="gwscli")
        for size in (0, 1001, -1, True, "10"):
            with self.assertRaisesRegex(GwscliError, "page_size"):
                searcher.search_files("trashed = false", page_size=size)

    def test_search_rejects_empty_query(self):
        with self.assertRaisesRegex(GwscliError, "query"):
            DriveSearch(executable="gwscli").search_files(" ")

    def test_find_child_returns_exact_match(self):
        payload = {
            "files": [
                {"id": "partial", "title": "Notes extra"},
                {"id": "wrong-case", "title": "notes"},
                {"id": "match", "title": "Notes"},
            ]
        }
        with patch(RUN, return_value=_completed(payload)) as run:
            found = DriveSearch(executable="gwscli").find_child(
                "folder-1", "Notes"
            )
        self.assertEqual(found.file_id, "match")
        query = run.call_args.args[0][run.call_args.args[0].index("--query") + 1]
        self.assertEqual(
            query, "parentId = 'folder-1' and trashed = false"
        )

    def test_find_child_mime_filter_and_no_match(self):
        payload = {
            "files": [
                {
                    "id": "json-id",
                    "title": "Config",
                    "mimeType": "application/json",
                }
            ]
        }
        with patch(RUN, return_value=_completed(payload)):
            searcher = DriveSearch(executable="gwscli")
            self.assertIsNone(
                searcher.find_child(
                    "folder-1", "Config", mime_type="application/pdf"
                )
            )
            found = searcher.find_child(
                "folder-1", "Config", mime_type="application/json"
            )
        self.assertEqual(found.file_id, "json-id")

    def test_find_child_zero_matches_returns_none(self):
        with patch(RUN, return_value=_completed({"files": []})):
            found = DriveSearch(executable="gwscli").find_child(
                "folder-1", "Missing"
            )
        self.assertIsNone(found)

    def test_find_child_ambiguous_raises(self):
        payload = {
            "files": [
                {"id": "one", "title": "Duplicate"},
                {"id": "two", "title": "Duplicate"},
            ]
        }
        with patch(RUN, return_value=_completed(payload)):
            with self.assertRaisesRegex(
                GwscliError, "Duplicate.*folder-1"
            ):
                DriveSearch(executable="gwscli").find_child(
                    "folder-1", "Duplicate"
                )

    def test_find_child_escapes_quotes_and_backslashes(self):
        with patch(RUN, return_value=_completed({"files": []})) as run:
            DriveSearch(executable="gwscli").find_child(
                "folder'\\one", "Missing"
            )
        arguments = run.call_args.args[0]
        query = arguments[arguments.index("--query") + 1]
        self.assertEqual(
            query, "parentId = 'folder\\'\\\\one' and trashed = false"
        )

    def test_list_children_uses_parent_query(self):
        payload = {
            "files": [
                {
                    "id": "child-1",
                    "title": "Child",
                    "parentId": "folder-1",
                }
            ]
        }
        with patch(RUN, return_value=_completed(payload)) as run:
            children = DriveSearch(executable="gwscli").list_children(
                "folder-1"
            )
        self.assertEqual([item.file_id for item in children], ["child-1"])
        arguments = run.call_args.args[0]
        query = arguments[arguments.index("--query") + 1]
        self.assertEqual(
            query, "parentId = 'folder-1' and trashed = false"
        )

    def test_get_file_metadata_builds_command(self):
        payload = {
            "id": "file-1",
            "title": "Metadata",
            "mimeType": "application/pdf",
            "parentId": "folder-1",
            "fileSize": "99",
        }
        with patch(RUN, return_value=_completed(payload)) as run:
            metadata = DriveSearch(executable="gwscli").get_file_metadata(
                "file-1"
            )
        self.assertEqual(metadata.size_bytes, 99)
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "get_file_metadata",
                "--fileId",
                "file-1",
                "--excludeContentSnippets",
            ],
        )

    def test_auth_failure_includes_guidance(self):
        with patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="permission denied"
            ),
        ):
            with self.assertRaisesRegex(GwscliError, "manually"):
                DriveSearch(executable="gwscli").get_file_metadata("file-1")


class DriveTextIOTests(unittest.TestCase):
    def _create_payload(self):
        return {
            "id": "new-id",
            "title": "New",
            "mimeType": "application/vnd.google-apps.document",
            "parentId": "folder-1",
            "viewUrl": "https://docs.google.com/document/d/new-id",
        }

    def test_create_text_file_converts_when_requested(self):
        with patch(RUN, return_value=_completed(self._create_payload())) as run:
            created = DriveTextIO(executable="gwscli").create_text_file(
                "New",
                parent_id="folder-1",
                text="# Heading",
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
        self.assertEqual(created.file_id, "new-id")
        arguments = run.call_args.args[0]
        self.assertEqual(
            arguments,
            [
                "gwscli",
                "drive",
                "create_file",
                "--title",
                "New",
                "--parentId",
                "folder-1",
                "--textContent",
                "# Heading",
                "--contentMimeType",
                "text/markdown",
            ],
        )
        self.assertNotIn("--disableConversionToGoogleType", arguments)
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")

    def test_create_text_file_disables_conversion_for_blob(self):
        payload = {
            "id": "new-id",
            "title": "config.json",
            "mimeType": "application/json",
            "parentId": "folder-1",
        }
        with patch(RUN, return_value=_completed(payload)) as run:
            DriveTextIO(executable="gwscli").create_text_file(
                "config.json",
                parent_id="folder-1",
                text="{}",
                content_mime_type="application/json",
                convert_to_google_type=False,
            )
        arguments = run.call_args.args[0]
        self.assertIn("--disableConversionToGoogleType", arguments)
        self.assertEqual(arguments[-1], "--disableConversionToGoogleType")

    def test_create_text_file_allows_empty_text(self):
        with patch(RUN, return_value=_completed(self._create_payload())) as run:
            DriveTextIO(executable="gwscli").create_text_file(
                "New",
                parent_id="folder-1",
                text="",
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
        arguments = run.call_args.args[0]
        self.assertEqual(
            arguments[arguments.index("--textContent") + 1], ""
        )

    def test_create_text_file_validates_inputs(self):
        io = DriveTextIO(executable="gwscli")
        with self.assertRaisesRegex(GwscliError, "title"):
            io.create_text_file(
                "",
                parent_id="folder-1",
                text="x",
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
        with self.assertRaisesRegex(GwscliError, "parent_id"):
            io.create_text_file(
                "Title",
                parent_id="",
                text="x",
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
        with self.assertRaisesRegex(GwscliError, "content_mime_type"):
            io.create_text_file(
                "Title",
                parent_id="folder-1",
                text="x",
                content_mime_type="",
                convert_to_google_type=True,
            )
        with self.assertRaisesRegex(GwscliError, "text must be a string"):
            io.create_text_file(
                "Title",
                parent_id="folder-1",
                text=None,
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )

    def test_replace_text_file_builds_revision_command(self):
        with patch(
            RUN, return_value=_completed({"revisionId": "rev-1"})
        ) as run:
            result = DriveTextIO(executable="gwscli").replace_text_file(
                "file-1",
                text='{"a": 1}',
                content_mime_type="application/json",
            )
        self.assertIsNone(result)
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "upload_file_revision",
                "--fileId",
                "file-1",
                "--textContent",
                '{"a": 1}',
                "--contentMimeType",
                "application/json",
            ],
        )

    def test_replace_text_file_validates_inputs(self):
        io = DriveTextIO(executable="gwscli")
        with self.assertRaisesRegex(GwscliError, "file_id"):
            io.replace_text_file(
                "", text="x", content_mime_type="application/json"
            )
        with self.assertRaisesRegex(GwscliError, "content_mime_type"):
            io.replace_text_file(
                "file-1", text="x", content_mime_type=""
            )

    def test_download_text_reads_temporary_file_and_cleans_up(self):
        captured = {}

        def fake_run(arguments, **kwargs):
            destination = Path(
                arguments[arguments.index("--destinationPath") + 1]
            )
            captured["path"] = destination
            destination.write_text("updated content", encoding="utf-8")
            return _completed(stdout="")

        with patch(RUN, side_effect=fake_run) as run:
            text = DriveTextIO(timeout=9, executable="gwscli").download_text(
                "file-1"
            )
        self.assertEqual(text, "updated content")
        self.assertFalse(captured["path"].exists())
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "download_file_content",
                "--fileId",
                "file-1",
                "--destinationPath",
                str(captured["path"]),
            ],
        )
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["timeout"], 9)
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")

    def test_download_text_cleans_up_on_command_failure(self):
        captured = {}

        def fake_run(arguments, **kwargs):
            destination = Path(
                arguments[arguments.index("--destinationPath") + 1]
            )
            captured["path"] = destination
            destination.write_bytes(b"partial")
            return _completed(code=1, stdout="", stderr="permission denied")

        with patch(RUN, side_effect=fake_run):
            with self.assertRaisesRegex(GwscliError, "permission denied.*manually"):
                DriveTextIO(executable="gwscli").download_text("file-1")
        self.assertFalse(captured["path"].exists())

    def test_download_text_rejects_invalid_utf8_and_cleans_up(self):
        captured = {}

        def fake_run(arguments, **kwargs):
            destination = Path(
                arguments[arguments.index("--destinationPath") + 1]
            )
            captured["path"] = destination
            destination.write_bytes(b"\xff\xfe")
            return _completed(stdout="")

        with patch(RUN, side_effect=fake_run):
            with self.assertRaisesRegex(GwscliError, "UTF-8"):
                DriveTextIO(executable="gwscli").download_text("file-1")
        self.assertFalse(captured["path"].exists())

    def test_download_text_validates_file_id(self):
        with self.assertRaisesRegex(GwscliError, "file_id"):
            DriveTextIO(executable="gwscli").download_text("")


class DriveBinaryIOTests(unittest.TestCase):
    def test_create_binary_file_always_disables_conversion(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as source:
            source.write(b"%PDF-1.4")
            source.flush()
            payload = {
                "id": "pdf-id",
                "title": "example.pdf",
                "mimeType": "application/pdf",
                "parentId": "folder-1",
                "fileSize": "8",
            }
            with patch(RUN, return_value=_completed(payload)) as run:
                created = DriveBinaryIO(
                    timeout=11, executable="gwscli"
                ).create_binary_file(
                    "example.pdf",
                    parent_id="folder-1",
                    source_path=Path(source.name),
                    content_mime_type="application/pdf",
                )
        self.assertEqual(created.file_id, "pdf-id")
        arguments = run.call_args.args[0]
        self.assertEqual(
            arguments,
            [
                "gwscli",
                "drive",
                "create_file",
                "--title",
                "example.pdf",
                "--parentId",
                "folder-1",
                "--filePath",
                source.name,
                "--contentMimeType",
                "application/pdf",
                "--disableConversionToGoogleType",
            ],
        )
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["timeout"], 11)
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")

    def test_create_binary_file_requires_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(GwscliError, "does not exist"):
                DriveBinaryIO(executable="gwscli").create_binary_file(
                    "example.pdf",
                    parent_id="folder-1",
                    source_path=Path(directory) / "missing.pdf",
                    content_mime_type="application/pdf",
                )
            with self.assertRaisesRegex(GwscliError, "not a file"):
                DriveBinaryIO(executable="gwscli").create_binary_file(
                    "example.pdf",
                    parent_id="folder-1",
                    source_path=Path(directory),
                    content_mime_type="application/pdf",
                )

    def test_create_binary_file_validates_title_and_mime(self):
        with tempfile.NamedTemporaryFile() as source:
            with self.assertRaisesRegex(GwscliError, "title"):
                DriveBinaryIO(executable="gwscli").create_binary_file(
                    "",
                    parent_id="folder-1",
                    source_path=Path(source.name),
                    content_mime_type="application/pdf",
                )
            with self.assertRaisesRegex(GwscliError, "content_mime_type"):
                DriveBinaryIO(executable="gwscli").create_binary_file(
                    "Title",
                    parent_id="folder-1",
                    source_path=Path(source.name),
                    content_mime_type=" ",
                )

    def test_replace_binary_file_builds_revision_command(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as source:
            source.write(b"%PDF-1.4")
            source.flush()
            with patch(
                RUN, return_value=_completed({"revisionId": "rev-1"})
            ) as run:
                result = DriveBinaryIO(
                    executable="gwscli"
                ).replace_binary_file(
                    "pdf-id",
                    source_path=Path(source.name),
                    content_mime_type="application/pdf",
                )
        self.assertIsNone(result)
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "upload_file_revision",
                "--fileId",
                "pdf-id",
                "--filePath",
                source.name,
                "--contentMimeType",
                "application/pdf",
            ],
        )


class DriveOperationsTests(unittest.TestCase):
    def test_composes_component_services(self):
        operations = DriveOperations(executable="gwscli")
        self.assertIsInstance(operations.auth, DriveClient)
        self.assertIsInstance(operations.search, DriveSearch)
        self.assertIsInstance(operations.text_io, DriveTextIO)
        self.assertIsInstance(operations.binary_io, DriveBinaryIO)

    def test_create_folder_builds_command(self):
        payload = {
            "id": "folder-new",
            "title": "Child",
            "mimeType": "application/vnd.google-apps.folder",
            "parentId": "folder-parent",
        }
        with patch(RUN, return_value=_completed(payload)) as run:
            created = DriveOperations(executable="gwscli").create_folder(
                "Child", parent_id="folder-parent"
            )
        self.assertEqual(created.file_id, "folder-new")
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "create_file",
                "--title",
                "Child",
                "--parentId",
                "folder-parent",
                "--contentMimeType",
                "application/vnd.google-apps.folder",
            ],
        )

    def test_delegates_to_components(self):
        operations = DriveOperations(executable="gwscli")
        file_payload = _completed({"id": "file-1", "title": "One"})
        with patch(RUN, return_value=file_payload) as run:
            self.assertEqual(
                operations.get_file_metadata("file-1").file_id, "file-1"
            )
            operations.create_text_file(
                "One",
                parent_id="folder-1",
                text="body",
                content_mime_type="text/markdown",
                convert_to_google_type=True,
            )
            self.assertEqual(run.call_count, 2)
        with tempfile.NamedTemporaryFile() as source:
            with patch(RUN, return_value=file_payload):
                operations.create_binary_file(
                    "One",
                    parent_id="folder-1",
                    source_path=Path(source.name),
                    content_mime_type="application/pdf",
                )
            with patch(RUN, return_value=_completed({"revisionId": "r"})):
                operations.replace_binary_file(
                    "file-1",
                    source_path=Path(source.name),
                    content_mime_type="application/pdf",
                )
            with patch(RUN, return_value=_completed({"files": []})) as run:
                self.assertIsNone(
                    operations.find_child("folder-1", "Missing")
                )
                self.assertEqual(
                    operations.list_children("folder-1"), []
                )
                self.assertEqual(run.call_count, 2)
        with patch(RUN, return_value=_completed({"files": []})) as run:
            self.assertEqual(
                operations.search_files("trashed = false"), []
            )
        with patch(RUN, return_value=_completed({"revisionId": "r"})):
            operations.replace_text_file(
                "file-1", text="x", content_mime_type="application/json"
            )

    def test_trash_requires_confirmation_without_subprocess(self):
        with patch(RUN) as run:
            with self.assertRaisesRegex(GwscliError, "confirm=True"):
                DriveOperations(executable="gwscli").trash_file("file-1")
        run.assert_not_called()

    def test_trash_with_confirmation_sends_stdin(self):
        with patch(RUN, return_value=_completed({})) as run:
            result = DriveOperations(executable="gwscli").trash_file(
                "file-1", confirm=True
            )
        self.assertIsNone(result)
        self.assertEqual(
            run.call_args.args[0],
            [
                "gwscli",
                "drive",
                "trash_file",
                "--fileId",
                "file-1",
            ],
        )
        self.assertEqual(run.call_args.kwargs["input"], "ALLOW_ONCE\n")
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")

    def test_trash_rejects_unexpected_payload(self):
        with patch(RUN, return_value=_completed({"id": "not-empty"})):
            with self.assertRaisesRegex(GwscliError, "empty JSON object"):
                DriveOperations(executable="gwscli").trash_file(
                    "file-1", confirm=True
                )

    def test_trash_auth_failure_includes_guidance(self):
        with patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="authentication required"
            ),
        ):
            with self.assertRaisesRegex(GwscliError, "manually"):
                DriveOperations(executable="gwscli").trash_file(
                    "file-1", confirm=True
                )

    def test_timeout_is_reported(self):
        with patch(
            RUN,
            side_effect=subprocess.TimeoutExpired(cmd="gwscli", timeout=2),
        ):
            with self.assertRaisesRegex(GwscliError, "timed out after 2"):
                DriveOperations(timeout=2, executable="gwscli").get_file_metadata(
                    "file-1"
                )

    def test_nonzero_exit_surfaces_detail(self):
        with patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="file not found"
            ),
        ):
            with self.assertRaisesRegex(GwscliError, "file not found"):
                DriveOperations(executable="gwscli").get_file_metadata(
                    "file-1"
                )

    def test_invalid_json_is_rejected(self):
        with patch(RUN, return_value=_completed(stdout="not json")):
            with self.assertRaisesRegex(GwscliError, "invalid JSON"):
                DriveOperations(executable="gwscli").get_file_metadata(
                    "file-1"
                )

    def test_missing_cli_is_reported_for_operations(self):
        with patch(WHICH, return_value=None):
            with self.assertRaisesRegex(GwscliError, "not found on PATH"):
                DriveOperations().get_file_metadata("file-1")


if __name__ == "__main__":
    unittest.main()
