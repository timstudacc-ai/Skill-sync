"""Offline tests for executable and authentication preflight checks."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from gwscli_wrapper.reading_docs import GwscliError

from nlm_llm_wiki.domain.errors import AuthenticationError, ExternalToolError
from nlm_llm_wiki.preflight import PreflightChecker
from tests.fakes import FakeDrive, FakeNlm


class PreflightTests(unittest.TestCase):
    def test_success_checks_executables_and_both_auths(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        with patch(
            "nlm_llm_wiki.preflight.shutil.which", return_value="/bin/tool"
        ) as which:
            PreflightChecker(drive, nlm).check()
        self.assertEqual(which.call_count, 2)
        which.assert_any_call("gwscli")
        which.assert_any_call("nlm")

    def test_missing_executable_raises_external_tool_error(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        with patch(
            "nlm_llm_wiki.preflight.shutil.which", return_value=None
        ):
            with self.assertRaises(ExternalToolError) as context:
                PreflightChecker(drive, nlm).check()
        self.assertEqual(context.exception.code, "gwscli_not_found")

    def test_drive_auth_failure_includes_manual_login_guidance(self):
        drive = FakeDrive()
        drive.auth_error = GwscliError("invalid_grant")
        nlm = FakeNlm(drive)
        with patch(
            "nlm_llm_wiki.preflight.shutil.which", return_value="/bin/tool"
        ):
            with self.assertRaises(AuthenticationError) as context:
                PreflightChecker(drive, nlm).check()
        self.assertIn("gwscli auth login", context.exception.message)

    def test_nlm_auth_failure_propagates(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        nlm.auth_error = AuthenticationError(
            "Run nlm login manually.", code="auth_expired"
        )
        with patch(
            "nlm_llm_wiki.preflight.shutil.which", return_value="/bin/tool"
        ):
            with self.assertRaises(AuthenticationError):
                PreflightChecker(drive, nlm).check()


if __name__ == "__main__":
    unittest.main()
