"""Offline tests for expected sources, staleness, and local hash state."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nlm_llm_wiki.domain.models import (
    DriveFile,
    ExpectedSource,
    FileKind,
    LocalFile,
    LocalMemorySnapshot,
    NotebookSource,
)
from nlm_llm_wiki.domain.naming import hash_map_path
from nlm_llm_wiki.local.hash_map import HashStore, sha256_file
from nlm_llm_wiki.notebooks.source_registry import SourceRegistry
from tests.fakes import DOC_MIME, PDF_MIME


def _write_project(root: Path, contents: dict[str, bytes]) -> LocalMemorySnapshot:
    (root / "memory-bank").mkdir(parents=True, exist_ok=True)
    (root / "artifacts").mkdir(parents=True, exist_ok=True)
    files: list[LocalFile] = []
    for relative, data in sorted(contents.items()):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        kind = (
            FileKind.MARKDOWN
            if relative.lower().endswith(".md")
            else FileKind.PDF
        )
        files.append(
            LocalFile(
                relative_path=relative,
                absolute_path=path,
                kind=kind,
                size_bytes=len(data),
            )
        )
    return LocalMemorySnapshot(
        root=root,
        files=tuple(files),
        directories=("memory-bank", "artifacts"),
        all_local_paths=frozenset(contents),
        skipped=(),
    )


class SourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = LocalMemorySnapshot(
            root=Path("/tmp/root"),
            files=(
                LocalFile(
                    relative_path="memory-bank/a.md",
                    absolute_path=Path("/tmp/root/memory-bank/a.md"),
                    kind=FileKind.MARKDOWN,
                    size_bytes=1,
                ),
                LocalFile(
                    relative_path="artifacts/b.pdf",
                    absolute_path=Path("/tmp/root/artifacts/b.pdf"),
                    kind=FileKind.PDF,
                    size_bytes=1,
                ),
            ),
            directories=("memory-bank", "artifacts"),
            all_local_paths=frozenset(
                {"memory-bank/a.md", "artifacts/b.pdf"}
            ),
            skipped=(),
        )
        self.remote_files = {
            "memory-bank/a.md": DriveFile("d1", "memory-bank/a.md", DOC_MIME),
            "artifacts/b.pdf": DriveFile("d2", "artifacts/b.pdf", PDF_MIME),
            "artifacts/wrong.md": DriveFile(
                "d3", "artifacts/wrong.md", PDF_MIME
            ),
        }

    def test_expected_sources_requires_expected_mime(self):
        expected = SourceRegistry.expected_sources(
            self.snapshot, self.remote_files
        )
        self.assertEqual(
            expected,
            {
                "memory-bank/a.md": ExpectedSource(
                    "memory-bank/a.md", "d1", "google_docs"
                ),
                "artifacts/b.pdf": ExpectedSource(
                    "artifacts/b.pdf", "d2", "pdf"
                ),
            },
        )

    def test_find_missing_conflicts_ids_and_dangling(self):
        expected = SourceRegistry.expected_sources(
            self.snapshot, self.remote_files
        )
        existing = [
            NotebookSource("s1", "memory-bank/a.md", "pdf"),
            NotebookSource("s2", "memory-bank/a.md", "google_docs"),
            NotebookSource("s3", "artifacts/old.md", "google_docs"),
            NotebookSource("s4", "unrelated/page", "web"),
        ]
        missing = SourceRegistry.find_missing(expected, existing)
        self.assertEqual([item.title for item in missing], ["artifacts/b.pdf"])
        conflicts = SourceRegistry.title_conflicts(expected, existing)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0][0].title, "memory-bank/a.md")
        self.assertEqual(conflicts[0][1].source_id, "s1")
        ids = SourceRegistry.project_source_ids(
            existing, set(expected)
        )
        self.assertEqual(ids, ["s1", "s2"])
        dangling = SourceRegistry.dangling_sources(
            existing, set(expected)
        )
        self.assertEqual(
            [(item.source_id, item.title) for item in dangling],
            [("s3", "artifacts/old.md")],
        )


class HashStateTests(unittest.TestCase):
    def test_hash_map_path_is_canonical(self):
        root = Path("/tmp/example-root")
        self.assertEqual(
            hash_map_path(root),
            root / ".nlm-llm-wiki" / "hashes.json",
        )

    def test_sha256_file_matches_hashlib_in_chunks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "file.bin"
            data = b"chunked hash input" * 100
            path.write_bytes(data)
            expected = hashlib.sha256(data).hexdigest()
            self.assertEqual(sha256_file(path), expected)
            self.assertEqual(sha256_file(path, chunk_size=7), expected)

    def test_hash_store_round_trip_drops_unknown_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = hash_map_path(Path(directory))
            store = HashStore(path, "demo")
            files = {
                "memory-bank/a.md": "a" * 64,
                "artifacts/plans/b.pdf": "b" * 64,
            }
            moment = datetime(2027, 1, 1, 13, 0, 0, tzinfo=timezone.utc)
            store.save(files, now=moment)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], 1)
            self.assertEqual(payload["project_name"], "demo")
            self.assertEqual(payload["updated_at"], "2027-01-01T13:00:00Z")
            self.assertEqual(payload["files"], files)
            payload["extra"] = "drop-me"
            path.write_text(json.dumps(payload), encoding="utf-8")
            loaded, warning = store.load()
            self.assertIsNone(warning)
            self.assertEqual(loaded, files)
            store.save(loaded, now=moment)
            rewritten = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("extra", rewritten)
            self.assertEqual(
                sorted(item.name for item in path.parent.iterdir()),
                ["hashes.json"],
            )

    def test_missing_and_malformed_hash_map_fall_back_to_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = hash_map_path(root)
            store = HashStore(path, "demo")
            missing_files, missing_warning = store.load()
            self.assertEqual(missing_files, {})
            self.assertIsInstance(missing_warning, str)
            path.parent.mkdir(parents=True, exist_ok=True)
            malformed_payloads = [
                "not json",
                "[]",
                '{"schema_version": 2, "project_name": "demo", "files": {}}',
                '{"schema_version": 1, "project_name": "other", "files": {}}',
                '{"schema_version": 1, "project_name": "demo", "files": []}',
                '{"schema_version": 1, "project_name": "demo", "files": {"a": 1}}',
            ]
            for text in malformed_payloads:
                with self.subTest(text=text):
                    path.write_text(text, encoding="utf-8")
                    loaded, warning = store.load()
                    self.assertEqual(loaded, {})
                    self.assertIsInstance(warning, str)

    def test_missing_map_registry_warns_and_marks_all_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            snapshot = _write_project(root, {"memory-bank/a.md": b"# A\n"})
            registry = SourceRegistry(hash_map_path(root), "demo")
            remote_files = {
                "memory-bank/a.md": DriveFile(
                    "d-a", "memory-bank/a.md", DOC_MIME
                )
            }
            self.assertEqual(
                registry.paths_needing_upload(snapshot, remote_files),
                {"memory-bank/a.md"},
            )
            self.assertTrue(registry.warnings)
            expected = SourceRegistry.expected_sources(snapshot, remote_files)
            stale = registry.compute_stale_sources(expected, snapshot)
            self.assertTrue(stale["memory-bank/a.md"].is_stale)

    def test_paths_needing_upload_covers_new_same_changed_missing_and_type(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            contents = {
                "memory-bank/a.md": b"# A new\n",
                "memory-bank/b.md": b"# B same\n",
                "memory-bank/c.md": b"# C changed\n",
                "memory-bank/d.md": b"# D missing remote\n",
                "memory-bank/e.md": b"# E wrong type\n",
                "artifacts/f.pdf": b"%PDF-1.4 same",
            }
            snapshot = _write_project(root, contents)
            path = hash_map_path(root)
            store = HashStore(path, "demo")
            files_by_path = {
                item.relative_path: item for item in snapshot.files
            }
            store.save(
                {
                    "memory-bank/b.md": sha256_file(
                        files_by_path["memory-bank/b.md"].absolute_path
                    ),
                    "memory-bank/c.md": hashlib.sha256(b"# C old\n").hexdigest(),
                    "memory-bank/d.md": sha256_file(
                        files_by_path["memory-bank/d.md"].absolute_path
                    ),
                    "memory-bank/e.md": sha256_file(
                        files_by_path["memory-bank/e.md"].absolute_path
                    ),
                    "artifacts/f.pdf": sha256_file(
                        files_by_path["artifacts/f.pdf"].absolute_path
                    ),
                }
            )
            remote_files = {
                "memory-bank/a.md": DriveFile(
                    "d-a", "memory-bank/a.md", DOC_MIME
                ),
                "memory-bank/b.md": DriveFile(
                    "d-b", "memory-bank/b.md", DOC_MIME
                ),
                "memory-bank/c.md": DriveFile(
                    "d-c", "memory-bank/c.md", DOC_MIME
                ),
                "memory-bank/e.md": DriveFile(
                    "d-e", "memory-bank/e.md", PDF_MIME
                ),
                "artifacts/f.pdf": DriveFile(
                    "d-f", "artifacts/f.pdf", PDF_MIME
                ),
            }
            registry = SourceRegistry(path, "demo")
            needing = registry.paths_needing_upload(snapshot, remote_files)
            self.assertEqual(
                needing,
                {
                    "memory-bank/a.md",
                    "memory-bank/c.md",
                    "memory-bank/d.md",
                    "memory-bank/e.md",
                },
            )
            forced = registry.paths_needing_upload(
                snapshot, remote_files, force=True
            )
            self.assertEqual(forced, set(contents))
            self.assertEqual(registry.warnings, ())

    def test_compute_stale_sources_uses_hashes_force_and_only_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            snapshot = _write_project(
                root,
                {
                    "memory-bank/a.md": b"# A\n",
                    "memory-bank/b.md": b"# B\n",
                },
            )
            path = hash_map_path(root)
            store = HashStore(path, "demo")
            files_by_path = {
                item.relative_path: item for item in snapshot.files
            }
            store.save(
                {
                    "memory-bank/a.md": hashlib.sha256(b"# A old\n").hexdigest(),
                    "memory-bank/b.md": sha256_file(
                        files_by_path["memory-bank/b.md"].absolute_path
                    ),
                }
            )
            expected = {
                "memory-bank/a.md": ExpectedSource(
                    "memory-bank/a.md", "d-a", "google_docs"
                ),
                "memory-bank/b.md": ExpectedSource(
                    "memory-bank/b.md", "d-b", "google_docs"
                ),
            }
            registry = SourceRegistry(path, "demo")
            stale = registry.compute_stale_sources(expected, snapshot)
            self.assertTrue(stale["memory-bank/a.md"].is_stale)
            self.assertFalse(stale["memory-bank/b.md"].is_stale)
            self.assertFalse(expected["memory-bank/a.md"].is_stale)
            forced = registry.compute_stale_sources(
                expected, snapshot, force=True
            )
            self.assertTrue(forced["memory-bank/a.md"].is_stale)
            self.assertTrue(forced["memory-bank/b.md"].is_stale)
            only_b = registry.compute_stale_sources(
                expected,
                snapshot,
                only_paths={"memory-bank/b.md"},
            )
            self.assertFalse(only_b["memory-bank/a.md"].is_stale)
            self.assertFalse(only_b["memory-bank/b.md"].is_stale)
            only_a = registry.compute_stale_sources(
                expected,
                snapshot,
                only_paths={"memory-bank/a.md"},
            )
            self.assertTrue(only_a["memory-bank/a.md"].is_stale)
            self.assertFalse(only_a["memory-bank/b.md"].is_stale)

    def test_pending_and_commit_hashes_merge_and_skip_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            snapshot = _write_project(
                root,
                {
                    "memory-bank/a.md": b"# A\n",
                    "memory-bank/b.md": b"# B\n",
                },
            )
            path = hash_map_path(root)
            store = HashStore(path, "demo")
            store.save(
                {
                    "memory-bank/b.md": "b" * 64,
                    "old/gone.md": "c" * 64,
                }
            )
            registry = SourceRegistry(path, "demo")
            pending = registry.pending_hashes(
                snapshot, {"memory-bank/a.md"}
            )
            a_hash = hashlib.sha256(b"# A\n").hexdigest()
            self.assertEqual(pending, {"memory-bank/a.md": a_hash})
            registry.commit_hashes(pending)
            loaded, warning = store.load()
            self.assertIsNone(warning)
            self.assertEqual(
                loaded,
                {
                    "memory-bank/a.md": a_hash,
                    "memory-bank/b.md": "b" * 64,
                    "old/gone.md": "c" * 64,
                },
            )
            before = path.read_bytes()
            registry.commit_hashes({})
            self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
