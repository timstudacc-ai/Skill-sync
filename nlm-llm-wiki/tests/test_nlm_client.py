"""Offline tests for the nlm CLI adapter and its error mapping."""

from __future__ import annotations

import json
import subprocess
import unittest
from unittest.mock import patch

from nlm_llm_wiki.domain.errors import (
    AuthenticationError,
    ExternalToolError,
    NotebookNotFoundError,
)
from nlm_llm_wiki.notebooks.nlm_client import NlmClient

RUN = "nlm_llm_wiki.notebooks.nlm_client.subprocess.run"


def _completed(payload=None, *, code=0, stdout=None, stderr=""):
    if stdout is None:
        stdout = json.dumps(payload)
    return subprocess.CompletedProcess(
        args=[], returncode=code, stdout=stdout, stderr=stderr
    )


class NlmClientTests(unittest.TestCase):
    def test_check_auth_success_and_failure(self):
        client = NlmClient(executable="nlm", timeout=7)
        with patch(
            RUN,
            return_value=_completed(
                stdout="Authentication valid for default profile"
            ),
        ) as run:
            client.check_auth()
        arguments = run.call_args.args[0]
        self.assertEqual(arguments, ["nlm", "login", "--check"])
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["timeout"], 7)
        self.assertEqual(run.call_args.kwargs["env"]["NO_COLOR"], "1")
        with patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="Authentication failed"
            ),
        ):
            with self.assertRaises(AuthenticationError) as context:
                client.check_auth()
        self.assertIn("nlm login", context.exception.message)

    def test_notebook_commands_and_parsing(self):
        client = NlmClient(executable="nlm")
        with patch(
            RUN,
            return_value=_completed(
                [
                    {
                        "id": "nb-1",
                        "title": "[PROJECT]demo",
                        "source_count": 2,
                        "updated_at": "2026-12-26T00:00:00Z",
                    }
                ]
            ),
        ) as run:
            notebooks = client.list_notebooks()
        self.assertEqual(notebooks[0].notebook_id, "nb-1")
        self.assertEqual(notebooks[0].source_count, 2)
        self.assertEqual(
            run.call_args.args[0], ["nlm", "notebook", "list", "--json"]
        )
        with patch(
            RUN,
            return_value=_completed(
                {
                    "notebook_id": "nb-1",
                    "title": "[PROJECT]demo",
                    "source_count": 2,
                    "url": "https://example.test/nb-1",
                }
            ),
        ) as run:
            notebook = client.get_notebook("nb-1")
        self.assertEqual(notebook.url, "https://example.test/nb-1")
        self.assertEqual(
            run.call_args.args[0],
            ["nlm", "notebook", "get", "nb-1", "--json"],
        )
        with patch(
            RUN,
            return_value=_completed(
                code=1, stdout="", stderr="NOT_FOUND"
            ),
        ):
            with self.assertRaises(NotebookNotFoundError):
                client.get_notebook("missing")
        with patch(
            RUN,
            return_value=_completed(
                {
                    "notebook_id": "nb-2",
                    "title": "[PROJECT]new",
                    "url": "https://example.test/nb-2",
                }
            ),
        ) as run:
            created = client.create_notebook("[PROJECT]new")
        self.assertEqual(created.notebook_id, "nb-2")
        self.assertEqual(
            run.call_args.args[0],
            ["nlm", "notebook", "create", "[PROJECT]new", "--json"],
        )

    def test_list_drive_sources_parses_fields_without_drive_id(self):
        client = NlmClient(executable="nlm")
        payload = [
            {
                "id": "source-1",
                "title": "memory-bank/a.md",
                "type": "google_docs",
                "url": "https://drive.example/1",
                "status": "ready",
                "is_stale": False,
            }
        ]
        with patch(RUN, return_value=_completed(payload)) as run:
            sources = client.list_drive_sources("nb-1")
        self.assertEqual(sources[0].source_id, "source-1")
        self.assertEqual(sources[0].source_type, "google_docs")
        self.assertEqual(
            run.call_args.args[0],
            [
                "nlm",
                "source",
                "list",
                "nb-1",
                "--drive",
                "--skip-freshness",
                "--json",
            ],
        )

    def test_add_drive_source_builds_command_and_paces_calls(self):
        state = {"now": 0.0}
        sleeps: list[float] = []

        def fake_sleep(seconds: float) -> None:
            sleeps.append(seconds)
            state["now"] += seconds

        client = NlmClient(
            executable="nlm",
            add_timeout=600,
            pacing_seconds=2.0,
            clock=lambda: state["now"],
            sleep=fake_sleep,
        )
        payload = {
            "source_id": "source-1",
            "title": "memory-bank/a.md",
            "source_type": "doc",
        }
        with patch(
            RUN, return_value=_completed(payload)
        ) as run:
            first = client.add_drive_source(
                "nb-1", "drive-1", "doc", wait=True
            )
            second = client.add_drive_source(
                "nb-1", "drive-2", "pdf", wait=True
            )
        self.assertEqual(first.source_id, "source-1")
        self.assertEqual(second.source_id, "source-1")
        self.assertEqual(sleeps, [2.0])
        arguments = run.call_args_list[0].args[0]
        self.assertEqual(
            arguments,
            [
                "nlm",
                "source",
                "add",
                "nb-1",
                "--drive",
                "drive-1",
                "--type",
                "doc",
                "--json",
                "--wait",
                "--wait-timeout",
                "600",
            ],
        )
        self.assertEqual(run.call_args.kwargs["timeout"], 600)

    def test_sync_chunks_sources_and_parses_counts(self):
        state = {"now": 0.0}
        sleeps: list[float] = []

        def fake_sleep(seconds: float) -> None:
            sleeps.append(seconds)
            state["now"] += seconds

        client = NlmClient(
            executable="nlm",
            timeout=30,
            pacing_seconds=2.0,
            sync_chunk_size=20,
            clock=lambda: state["now"],
            sleep=fake_sleep,
        )
        identifiers = [f"source-{index}" for index in range(25)]
        results = [
            _completed(stdout="Synced 20 source(s)"),
            _completed(stdout="Synced 5 source(s)"),
        ]
        with patch(RUN, side_effect=results) as run:
            report = client.sync_drive_sources("nb-1", identifiers)
        self.assertEqual(report.requested_count, 25)
        self.assertEqual(report.reported_synced_count, 25)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(sleeps, [2.0])
        first_args = run.call_args_list[0].args[0]
        self.assertEqual(first_args[:5], [
            "nlm",
            "source",
            "sync",
            "nb-1",
            "--source-ids",
        ])
        self.assertEqual(
            first_args[5], ",".join(identifiers[:20])
        )
        self.assertEqual(first_args[-1], "--confirm")
        second_args = run.call_args_list[1].args[0]
        self.assertEqual(second_args[5], ",".join(identifiers[20:]))
        self.assertEqual(
            run.call_args.kwargs["timeout"], 30
        )

    def test_sync_parses_zero_and_rejects_unparsed(self):
        client = NlmClient(executable="nlm", pacing_seconds=0)
        with patch(
            RUN, return_value=_completed(stdout="Synced 0 source(s)")
        ):
            report = client.sync_drive_sources("nb-1", ["unknown"])
        self.assertEqual(report.requested_count, 1)
        self.assertEqual(report.reported_synced_count, 0)
        with patch(
            RUN, return_value=_completed(stdout="nothing useful")
        ):
            with self.assertRaises(ExternalToolError) as context:
                client.sync_drive_sources("nb-1", ["source-1"])
        self.assertEqual(
            context.exception.code, "nlm_sync_output_unparsed"
        )

    def test_sync_empty_ids_skips_subprocess(self):
        client = NlmClient(executable="nlm")
        with patch(RUN) as run:
            report = client.sync_drive_sources("nb-1", [])
        self.assertEqual(report.requested_count, 0)
        self.assertEqual(report.reported_synced_count, 0)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
