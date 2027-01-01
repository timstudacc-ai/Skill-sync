"""Offline tests for NotebookLM source synchronization and retries."""

from __future__ import annotations

import unittest

from nlm_llm_wiki.domain.models import ExpectedSource
from nlm_llm_wiki.notebooks.new_sources_adder import NewSourcesResult
from nlm_llm_wiki.notebooks.stale_sources_updater import StaleSourcesResult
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

    def test_no_sync_when_nothing_is_stale_or_added(self):
        drive, nlm, expected = self._setup()
        nlm.add_existing_source("nb-1", "memory-bank/a.md", "google_docs")
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_added, 0)
        self.assertEqual(result.sources_synced, 0)
        self.assertEqual(nlm.sync_calls, [])
        self.assertEqual(result.errors, ())

    def test_stale_sources_sync_only_their_own_ids(self):
        drive, nlm, expected = self._setup()
        drive.add_existing(
            title="memory-bank/b.md",
            mime_type=DOC_MIME,
            parent_id="project",
            file_id="drive-b",
        )
        a_source = nlm.add_existing_source(
            "nb-1", "memory-bank/a.md", "google_docs"
        )
        nlm.add_existing_source("nb-1", "memory-bank/b.md", "google_docs")
        expected["memory-bank/a.md"] = ExpectedSource(
            "memory-bank/a.md", "drive-a", "google_docs", True
        )
        expected["memory-bank/b.md"] = ExpectedSource(
            "memory-bank/b.md", "drive-b", "google_docs", False
        )
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_synced, 1)
        self.assertEqual(nlm.sync_calls, [("nb-1", [a_source.source_id])])

    def test_wrong_type_conflict_id_is_not_synced(self):
        drive, nlm, expected = self._setup()
        nlm.add_existing_source("nb-1", "memory-bank/a.md", "pdf")
        expected["memory-bank/a.md"] = ExpectedSource(
            "memory-bank/a.md", "drive-a", "google_docs", True
        )
        result = NotebookSynchronizer(nlm, sleep=lambda _: None).synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(result.sources_synced, 0)
        self.assertEqual(nlm.sync_calls, [])
        codes = [error["code"] for error in result.errors]
        self.assertIn("source_title_conflict", codes)
        self.assertNotIn("source_sync_count_mismatch", codes)

    def test_stale_sync_chunks_ids_and_reports_count_mismatch(self):
        drive = FakeDrive()
        nlm = FakeNlm(drive)
        nlm.add_notebook("nb-1", "[PROJECT]demo")
        expected = {}
        for index in range(3):
            title = f"memory-bank/{index}.md"
            drive.add_existing(
                title=title,
                mime_type=DOC_MIME,
                parent_id="project",
                file_id=f"drive-{index}",
            )
            nlm.add_existing_source("nb-1", title, "google_docs")
            expected[title] = ExpectedSource(
                title, f"drive-{index}", "google_docs", True
            )
        synchronizer = NotebookSynchronizer(
            nlm, sync_chunk_size=2, sleep=lambda _: None
        )
        result = synchronizer.synchronize("nb-1", expected, role="project")
        self.assertEqual(result.errors, ())
        self.assertEqual(result.sources_synced, 3)
        self.assertEqual([len(call[1]) for call in nlm.sync_calls], [2, 1])
        synced_ids = [
            identifier
            for _notebook_id, identifiers in nlm.sync_calls
            for identifier in identifiers
        ]
        self.assertEqual(
            synced_ids,
            sorted(source.source_id for source in nlm.sources["nb-1"]),
        )
        nlm.sync_calls.clear()
        nlm.fail_sync_shortfall = True
        shortfall = synchronizer.synchronize(
            "nb-1", expected, role="project"
        )
        self.assertEqual(shortfall.sources_synced, 0)
        self.assertIn(
            "source_sync_count_mismatch",
            [error["code"] for error in shortfall.errors],
        )

    def test_injected_collaborators_compose(self):
        drive, nlm, expected = self._setup()

        class StubAdder:
            def add_missing(self, notebook_id, expected, existing):
                return NewSourcesResult(
                    sources_added=1,
                    added_source_ids=("s-added",),
                    live_sources=tuple(existing),
                    errors=(),
                )

        class StubUpdater:
            def __init__(self):
                self.seen = None

            def update_sources(
                self,
                notebook_id,
                stale_sources,
                existing,
                added_source_ids,
            ):
                self.seen = (
                    notebook_id,
                    [source.title for source in stale_sources],
                    list(added_source_ids),
                )
                return StaleSourcesResult(sources_synced=2, errors=())

        updater = StubUpdater()
        synchronizer = NotebookSynchronizer(
            nlm,
            sleep=lambda _: None,
            new_sources_adder=StubAdder(),
            stale_sources_updater=updater,
        )
        result = synchronizer.synchronize("nb-1", expected, role="project")
        self.assertEqual(result.sources_added, 1)
        self.assertEqual(result.sources_synced, 2)
        self.assertEqual(updater.seen, ("nb-1", [], ["s-added"]))


if __name__ == "__main__":
    unittest.main()
