"""Offline tests for NotebookLM source synchronization and retries."""

from __future__ import annotations

import unittest

from nlm_llm_wiki.domain.models import ExpectedSource
from nlm_llm_wiki.notebooks.synchronizer import NotebookSynchronizer
from tests.fakes import DOC_MIME, FakeDrive, FakeNlm


class SynchronizerTests(unittest.TestCase):
    def _setup(self):
        drive = FakeDrive()
        drive.add_existing(
            title="memory-bank/a.md",
            mime_type=DOC_MIME,
            parent_id="project",
            file_id="drive-a",
        )
        nlm = FakeNlm(drive)
        nlm.add_notebook("nb-1", "[PROJECT]demo")
        expected = {
            "memory-bank/a.md": ExpectedSource(
                "memory-bank/a.md", "drive-a", "google_docs"
            )
        }
        return drive, nlm, expected

    def test_adds_missing_source_verifies_title_and_syncs(self):
        drive, nlm, expected = self._setup()
        nlm.untitled_titles.add("memory-bank/a.md")
        sleeps: list[float] = []
        synchronizer = NotebookSynchronizer(
            nlm,
            title_verify_attempts=5,
            title_verify_delay=2.0,
            sleep=sleeps.append,
        )
        result = synchronizer.synchronize(
            "nb-1", expected, role="project", title="[PROJECT]demo"
        )
        self.assertEqual(result.sources_added, 1)
        self.assertEqual(result.sources_synced, 1)
        self.assertEqual(result.errors, ())
        self.assertEqual(len(nlm.add_calls), 1)
        self.assertEqual(nlm.add_calls[0][2], "doc")
        self.assertEqual(sleeps, [2.0])
        self.assertEqual(
            nlm.sync_calls[0][1], [nlm.sources["nb-1"][0].source_id]
        )

    def test_reports_conflict_and_does_not_add_duplicate(self):
        drive, nlm, expected = self._setup()
        nlm.add_existing_source(
            "nb-1", "memory-bank/a.md", "pdf"
        )
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_added, 0)
        self.assertEqual(len(result.conflicts), 1)
        self.assertIn("source_title_conflict", [e["code"] for e in result.errors])
        self.assertEqual(nlm.add_calls, [])

    def test_reports_dangling_ignores_unrelated_and_missing_notebook(self):
        drive, nlm, expected = self._setup()
        nlm.add_existing_source(
            "nb-1", "artifacts/old.md", "google_docs"
        )
        nlm.add_existing_source("nb-1", "unrelated/page", "web")
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(
            [item.title for item in result.dangling_sources],
            ["artifacts/old.md"],
        )
        missing = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "missing-nb", expected, role="project"
        )
        self.assertEqual(missing.sources_added, 0)
        self.assertEqual(
            missing.errors[0]["code"], "notebook_not_found"
        )

    def test_sync_count_shortfall_is_error(self):
        drive, nlm, expected = self._setup()
        nlm.fail_sync_shortfall = True
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_synced, 0)
        self.assertIn(
            "source_sync_count_mismatch",
            [error["code"] for error in result.errors],
        )

    def test_ambiguous_add_retries_once_after_readback(self):
        drive, nlm, expected = self._setup()
        nlm.fail_add_once_for_titles.add("memory-bank/a.md")
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_added, 1)
        self.assertEqual(len(nlm.add_calls), 1)
        self.assertEqual(result.sources_synced, 1)


if __name__ == "__main__":
    unittest.main()
