"""Authentication validation for gwscli Drive operations."""

from __future__ import annotations

from ...cli_runner import auth_guidance
from ...reading_docs import GwscliError
from ..common import DRIVE_ACTOR, DRIVE_SCOPE, GwscliRunner


class DriveClient:
    """Validates that the current user is authenticated with gwscli."""

    def __init__(
        self,
        runner: GwscliRunner | None = None,
        *,
        timeout: float = 60,
        executable: str | None = None,
    ) -> None:
        self._runner = runner or GwscliRunner(
            timeout=timeout, executable=executable
        )

    def check_auth(self) -> None:
        """Verify that gwscli reports an authenticated user."""
        result = self._runner.run_process(
            [self._runner.cli(), "auth", "status"],
            operation="auth status",
        )
        output = f"{result.stdout}\n{result.stderr}"
        if result.returncode:
            detail = result.stderr.strip() or result.stdout.strip()
            message = (
                f"gwscli auth status failed with exit code {result.returncode}"
            )
            if detail:
                message += f": {detail}"
            message += ". " + auth_guidance(
                "auth status", scope=DRIVE_SCOPE, actor=DRIVE_ACTOR
            )
            raise GwscliError(message)
        lowered = output.lower()
        if (
            "logged in as the following user" not in lowered
            and "emailaddress" not in lowered
        ):
            raise GwscliError(
                "gwscli auth status did not report a logged-in user. "
                + auth_guidance(
                    "auth status", scope=DRIVE_SCOPE, actor=DRIVE_ACTOR
                )
            )


__all__ = ["DriveClient"]
