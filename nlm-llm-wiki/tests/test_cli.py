"""Offline tests for CLI argument parsing, reports, and exit codes."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from nlm_llm_wiki import cli
from nlm_llm_wiki.domain.errors import AuthenticationError
from tests.fakes import FakeDrive, FakeNlm


def _make_root(directory: Path) -> Path:
    root = directory / "memory"
    (root / "memory-bank").mkdir(parents=True)
    (root / "artifacts").mkdir(parents=True)
    return root


class CliTests(unittest.TestCase):
    def test_init_success_writes_json_report(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "a.md").write_text(
                "# A\n", encoding="utf-8"
            )
            output = io.StringIO()
            with patch(
                "nlm_llm_wiki.cli.DriveOperations", return_value=drive
            ), patch(
                "nlm_llm_wiki.cli.NlmClient", return_value=nlm
            ), patch(
                "nlm_llm_wiki.cli.PreflightChecker.check", return_value=None
            ), redirect_stdout(output), redirect_stderr(io.StringIO()):
                exit_code = cli.main_init(
                    [
                        "--local_path",
                        str(root),
                        "--project_name",
                        "demo",
                    ]
                )
        self.assertEqual(exit_code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["operation"], "init")
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["project_name"], "demo")
        self.assertTrue(report["changed"])
        self.assertEqual(
            set(report["counts"]),
            {
                "local_files_scanned",
                "markdown_files",
                "pdf_files",
                "skipped_files",
                "drive_files_created",
                "drive_files_updated",
                "sources_added",
                "sources_synced",
                "orphans_reported",
                "orphans_trashed",
                "dangling_sources",
            },
        )
        for key in (
            "remote",
            "notebooks",
            "skipped",
            "orphans",
            "dangling_sources",
            "warnings",
            "errors",
        ):
            self.assertIn(key, report)

    def test_invalid_project_name_returns_exit_one_with_json(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            with redirect_stdout(output), redirect_stderr(io.StringIO()):
                exit_code = cli.main_init(
                    [
                        "--local_path",
                        str(root),
                        "--project_name",
                        " bad",
                    ]
                )
        self.assertEqual(exit_code, 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "error")
        self.assertEqual(
            report["errors"][0]["code"], "project_name_invalid"
        )

    def test_argparse_errors_exit_one_without_json(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            with redirect_stdout(output), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    cli.main_init(["--local_path", str(root)])
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(output.getvalue(), "")

    def test_update_missing_layer_returns_exit_two(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            output = io.StringIO()
            with patch(
                "nlm_llm_wiki.cli.DriveOperations", return_value=drive
            ), patch(
                "nlm_llm_wiki.cli.NlmClient", return_value=nlm
            ), patch(
                "nlm_llm_wiki.cli.PreflightChecker.check", return_value=None
            ), redirect_stdout(output), redirect_stderr(io.StringIO()):
                exit_code = cli.main_update(
                    [
                        "--local_path",
                        str(root),
                        "--project_name",
                        "demo",
                    ]
                )
        self.assertEqual(exit_code, 2)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "error")
        self.assertEqual(report["errors"][0]["code"], "layer_missing")

    def test_auth_failure_returns_exit_three(self):
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            output = io.StringIO()
            with patch(
                "nlm_llm_wiki.cli.DriveOperations", return_value=FakeDrive()
            ), patch(
                "nlm_llm_wiki.cli.NlmClient", return_value=FakeNlm()
            ), patch(
                "nlm_llm_wiki.cli.PreflightChecker.check",
                side_effect=AuthenticationError(
                    "Run nlm login manually.",
                    code="auth_expired",
                    details={"tool": "nlm"},
                ),
            ), redirect_stdout(output), redirect_stderr(io.StringIO()):
                exit_code = cli.main_update(
                    [
                        "--local_path",
                        str(root),
                        "--project_name",
                        "demo",
                    ]
                )
        self.assertEqual(exit_code, 3)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "error")
        self.assertEqual(report["errors"][0]["code"], "auth_expired")
        self.assertIsNone(report["remote"]["root_folder_id"])

    def test_partial_init_returns_exit_four(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        with tempfile.TemporaryDirectory() as directory:
            root = _make_root(Path(directory))
            (root / "memory-bank" / "bad.md").write_bytes(b"\xff\xfe")
            output = io.StringIO()
            with patch(
                "nlm_llm_wiki.cli.DriveOperations", return_value=drive
            ), patch(
                "nlm_llm_wiki.cli.NlmClient", return_value=nlm
            ), patch(
                "nlm_llm_wiki.cli.PreflightChecker.check", return_value=None
            ), redirect_stdout(output), redirect_stderr(io.StringIO()):
                exit_code = cli.main_init(
                    [
                        "--local_path",
                        str(root),
                        "--project_name",
                        "demo",
                    ]
                )
        self.assertEqual(exit_code, 4)
        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "partial")
        self.assertEqual(
            report["errors"][0]["code"], "local_read_failed"
        )


if __name__ == "__main__":
    unittest.main()
