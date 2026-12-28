"""Offline tests for the Drive file renamer."""

import json
import subprocess
import unittest
from unittest.mock import patch

from gwscli_wrapper.drive_ops import RenamedFile, rename_file
from gwscli_wrapper.reading_docs import GwscliError


def _completed(payload=None, *, code=0, stdout=None, stderr=""):
    if stdout is None:
        stdout = json.dumps(payload)
    return subprocess.CompletedProcess(
        args=[], returncode=code, stdout=stdout, stderr=stderr
    )


class RenameFileTests(unittest.TestCase):
    def test_renames_file_with_expected_cli_arguments(self):
        payload = {
            "id": "file-1",
            "title": "New title",
            "viewUrl": "https://docs.google.com/document/d/file-1",
            "parentId": "folder-1",
        }
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(payload),
        ) as run:
            renamed = rename_file(
                "file-1",
                "New title",
                timeout=12,
                executable="gwscli",
            )
        self.assertEqual(
            renamed,
            RenamedFile(
                file_id="file-1",
                title="New title",
                view_url="https://docs.google.com/document/d/file-1",
                parent_id="folder-1",
            ),
        )
        arguments = run.call_args.args[0]
        self.assertEqual(
            arguments,
            [
                "gwscli",
                "drive",
                "update_file",
                "--fileId",
                "file-1",
                "--title",
                "New title",
            ],
        )
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertTrue(run.call_args.kwargs["capture_output"])
        self.assertTrue(run.call_args.kwargs["text"])
        self.assertEqual(run.call_args.kwargs["timeout"], 12)
        self.assertEqual(run.call_args.kwargs["input"], "ALLOW_ONCE\n")

    def test_response_falls_back_to_inputs_and_empty_metadata(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed({"id": "", "title": "  ", "viewUrl": 5}),
        ):
            renamed = rename_file(
                "file-1", "New title", executable="gwscli"
            )
        self.assertEqual(
            renamed,
            RenamedFile(
                file_id="file-1",
                title="New title",
                view_url="",
                parent_id=None,
            ),
        )

    def test_malformed_non_object_payload_is_rejected(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed([1, 2]),
        ):
            with self.assertRaisesRegex(GwscliError, "expected a JSON object"):
                rename_file("file-1", "New title", executable="gwscli")

    def test_non_zero_exit_surfaces_detail(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(code=1, stdout="", stderr="rename failed"),
        ):
            with self.assertRaisesRegex(GwscliError, "rename failed"):
                rename_file("file-1", "New title", executable="gwscli")

    def test_timeout_is_reported(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="gwscli", timeout=1),
        ):
            with self.assertRaisesRegex(GwscliError, "timed out"):
                rename_file(
                    "file-1", "New title", timeout=1, executable="gwscli"
                )

    def test_non_positive_timeout_is_rejected(self):
        with self.assertRaisesRegex(GwscliError, "timeout"):
            rename_file(
                "file-1", "New title", timeout=0, executable="gwscli"
            )

    def test_invalid_json_is_rejected(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(stdout="not json"),
        ):
            with self.assertRaisesRegex(GwscliError, "invalid JSON"):
                rename_file("file-1", "New title", executable="gwscli")

    def test_auth_error_includes_manual_guidance(self):
        with patch(
            "gwscli_wrapper.cli_runner.subprocess.run",
            return_value=_completed(
                code=1,
                stdout="",
                stderr="permission denied",
            ),
        ):
            with self.assertRaisesRegex(GwscliError, "manually.*renamer"):
                rename_file("file-1", "New title", executable="gwscli")

    def test_input_validation_and_missing_cli(self):
        with self.assertRaisesRegex(GwscliError, "file_id"):
            rename_file("", "New title", executable="gwscli")
        with self.assertRaisesRegex(GwscliError, "title"):
            rename_file("file-1", " ", executable="gwscli")
        with patch(
            "gwscli_wrapper.drive_ops.document_renamer.shutil.which",
            return_value=None,
        ):
            with self.assertRaisesRegex(GwscliError, "not found on PATH"):
                rename_file("file-1", "New title")


if __name__ == "__main__":
    unittest.main()
