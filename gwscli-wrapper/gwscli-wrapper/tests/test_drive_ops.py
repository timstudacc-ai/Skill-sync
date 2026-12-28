"""Offline tests for the generic Drive document copier."""

import json
import subprocess
import unittest
from unittest.mock import patch

from gwscli_wrapper.cli_runner import run_json_command
from gwscli_wrapper.drive_ops import CopiedDocument, DocumentCopier
from gwscli_wrapper.reading_docs import GwscliError


def _completed(payload=None, *, code=0, stdout=None, stderr=""):
    if stdout is None:
        stdout = json.dumps(payload)
    return subprocess.CompletedProcess(
        args=[], returncode=code, stdout=stdout, stderr=stderr
    )


class DocumentCopierTests(unittest.TestCase):
    def test_copies_file_with_optional_parent(self):
        payload = {
            "id": "new-id",
            "title": "New title",
            "viewUrl": "https://docs.google.com/document/d/new-id",
            "parentId": "folder-1",
        }
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(payload),
        ) as run:
            copied = DocumentCopier(timeout=12, executable="gwscli").copy_file(
                "source-id",
                "New title",
                parent_id="folder-1",
            )
        self.assertEqual(
            copied,
            CopiedDocument(
                document_id="new-id",
                title="New title",
                view_url="https://docs.google.com/document/d/new-id",
                parent_id="folder-1",
            ),
        )
        arguments = run.call_args.args[0]
        self.assertEqual(
            arguments,
            [
                "gwscli",
                "drive",
                "copy_file",
                "--fileId",
                "source-id",
                "--title",
                "New title",
                "--parentId",
                "folder-1",
            ],
        )
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertTrue(run.call_args.kwargs["capture_output"])
        self.assertTrue(run.call_args.kwargs["text"])
        self.assertEqual(run.call_args.kwargs["timeout"], 12)
        self.assertEqual(run.call_args.kwargs["input"], "ALLOW_ONCE\n")

    def test_run_json_command_omits_input_unless_confirmed(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed({"ok": True}),
        ) as run:
            run_json_command(
                ["gwscli", "docs", "read_doc", "--documentId", "doc-1"],
                operation="Docs read",
                timeout=5,
            )
        self.assertNotIn("input", run.call_args.kwargs)

    def test_omits_parent_flag_when_not_provided(self):
        payload = {
            "id": "new-id",
            "title": "New title",
            "viewUrl": "https://docs.google.com/document/d/new-id",
        }
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(payload),
        ) as run:
            copied = DocumentCopier(executable="gwscli").copy_file(
                "source-id", "New title"
            )
        self.assertIsNone(copied.parent_id)
        self.assertNotIn("--parentId", run.call_args.args[0])

    def test_non_zero_exit_surfaces_detail(self):
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(code=1, stdout="", stderr="copy failed"),
        ):
            with self.assertRaisesRegex(GwscliError, "copy failed"):
                DocumentCopier(executable="gwscli").copy_file("id", "Title")

    def test_timeout_is_reported(self):
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="gwscli", timeout=1),
        ):
            with self.assertRaisesRegex(GwscliError, "timed out"):
                DocumentCopier(timeout=1, executable="gwscli").copy_file(
                    "id", "Title"
                )

    def test_invalid_json_is_rejected(self):
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(stdout="not json"),
        ):
            with self.assertRaisesRegex(GwscliError, "invalid JSON"):
                DocumentCopier(executable="gwscli").copy_file("id", "Title")

    def test_missing_id_is_rejected(self):
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed({"title": "Title"}),
        ):
            with self.assertRaisesRegex(GwscliError, "missing non-empty 'id'"):
                DocumentCopier(executable="gwscli").copy_file("id", "Title")

    def test_auth_error_includes_manual_guidance(self):
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value="gwscli",
        ), patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(
                code=1,
                stdout="",
                stderr="permission denied",
            ),
        ):
            with self.assertRaisesRegex(GwscliError, "manually.*copier"):
                DocumentCopier(executable="gwscli").copy_file("id", "Title")

    def test_input_validation_and_missing_cli(self):
        copier = DocumentCopier(executable="gwscli")
        with self.assertRaisesRegex(GwscliError, "file_id"):
            copier.copy_file("", "Title")
        with self.assertRaisesRegex(GwscliError, "title"):
            copier.copy_file("id", " ")
        with self.assertRaisesRegex(GwscliError, "parent_id"):
            copier.copy_file("id", "Title", parent_id="")
        with patch(
            "gwscli_wrapper.drive_ops.document_copier.shutil.which",
            return_value=None,
        ):
            with self.assertRaisesRegex(GwscliError, "not found on PATH"):
                DocumentCopier().copy_file("id", "Title")


if __name__ == "__main__":
    unittest.main()
