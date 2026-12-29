from __future__ import annotations

import shutil

from gwscli_wrapper.drive_ops import DriveOperations
from gwscli_wrapper.reading_docs import GwscliError

from .domain.errors import ExternalToolError
from .notebooks.nlm_client import NlmClient
from .remote.errors import translate_drive_error


class PreflightChecker:
    def __init__(self, drive: DriveOperations, nlm: NlmClient) -> None:
        self._drive = drive
        self._nlm = nlm

    def check(self) -> None:
        self._check_executable("gwscli")
        self._check_executable("nlm")
        try:
            self._drive.check_auth()
        except GwscliError as error:
            raise translate_drive_error(error, "authentication check") from error
        self._nlm.check_auth()

    @staticmethod
    def _check_executable(name: str) -> None:
        if shutil.which(name) is None:
            raise ExternalToolError(
                f"{name} was not found on PATH; install it before running this "
                "command.",
                code=f"{name}_not_found",
                details={"tool": name},
            )
