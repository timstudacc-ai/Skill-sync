"""Offline tests for Drive layer resolution and mapping file access."""

from __future__ import annotations

import json
import unittest

from nlm_llm_wiki.domain.errors import RemoteStateError
from nlm_llm_wiki.domain.mapping import MappingDocument
from nlm_llm_wiki.remote.repository import LayerRepository
from tests.fakes import (
    DOC_MIME,
    FOLDER_MIME,
    JSON_MIME,
    FakeDrive,
)


class RepositoryTests(unittest.TestCase):
    def test_locate_and_scan_complete_layer(self):
        drive = FakeDrive()
        root = drive.add_existing(
            title="nlm-llm-wiki", mime_type=FOLDER_MIME, parent_id="root"
        )
        project = drive.add_existing(
            title="demo", mime_type=FOLDER_MIME, parent_id=root.file_id
        )
        mapping = drive.add_existing(
            title="[PROJECT]demo_mapping.json",
            mime_type=JSON_MIME,
            parent_id=project.file_id,
            text='{"schema_version": 1, "project_name": "demo", '
            '"project_notebook_id": "nb", '
            '"documentation_notebook_ids": []}',
        )
        memory = drive.add_existing(
            title="memory-bank",
            mime_type=FOLDER_MIME,
            parent_id=project.file_id,
        )
        artifacts = drive.add_existing(
            title="artifacts",
            mime_type=FOLDER_MIME,
            parent_id=project.file_id,
        )
        plans = drive.add_existing(
            title="plans",
            mime_type=FOLDER_MIME,
            parent_id=artifacts.file_id,
        )
        doc = drive.add_existing(
            title="memory-bank/brief.md",
            mime_type=DOC_MIME,
            parent_id=memory.file_id,
        )
        repo = LayerRepository(drive)
        state = repo.locate("demo")
        self.assertEqual(state.root_folder.file_id, root.file_id)
        self.assertEqual(state.project_folder.file_id, project.file_id)
        self.assertEqual(state.mapping_file.file_id, mapping.file_id)
        cache: dict[str, str] = {}
        folders, files = repo.scan_tree(project.file_id, cache)
        self.assertEqual(folders["memory-bank"], memory.file_id)
        self.assertEqual(folders["artifacts"], artifacts.file_id)
        self.assertEqual(folders["artifacts/plans"], plans.file_id)
        self.assertEqual(list(files), ["memory-bank/brief.md"])
        self.assertEqual(files["memory-bank/brief.md"].file_id, doc.file_id)
        self.assertEqual(cache["memory-bank"], memory.file_id)

    def test_locate_creates_missing_root_and_project(self):
        drive = FakeDrive()
        repo = LayerRepository(drive)
        state = repo.locate(
            "demo", create_root=True, create_project=True
        )
        self.assertEqual(state.root_folder.title, "nlm-llm-wiki")
        self.assertEqual(state.project_folder.parent_id, state.root_folder.file_id)
        self.assertIsNone(state.mapping_file)

    def test_ensure_folder_path_reuses_cache_and_creates_nested(self):
        drive = FakeDrive()
        project = drive.add_existing(
            title="demo", mime_type=FOLDER_MIME, parent_id="root"
        )
        repo = LayerRepository(drive)
        cache: dict[str, str] = {}
        first = repo.ensure_folder_path(
            project.file_id, "artifacts/plans/deep", cache
        )
        self.assertEqual(
            drive.files[first].title, "deep"
        )
        self.assertEqual(
            set(cache), {"artifacts", "artifacts/plans", "artifacts/plans/deep"}
        )
        count = len(drive.files)
        second = repo.ensure_folder_path(
            project.file_id, "artifacts/plans", cache
        )
        self.assertEqual(drive.files[second].title, "plans")
        self.assertEqual(len(drive.files), count)

    def test_load_mapping_errors_and_creation(self):
        drive = FakeDrive()
        project = drive.add_existing(
            title="demo", mime_type=FOLDER_MIME, parent_id="root"
        )
        repo = LayerRepository(drive)
        self.assertIsNone(
            repo.load_mapping(project.file_id, "demo", required=False)
        )
        with self.assertRaises(RemoteStateError) as context:
            repo.load_mapping(project.file_id, "demo", required=True)
        self.assertEqual(context.exception.code, "mapping_missing")
        created = repo.create_mapping(
            project.file_id,
            MappingDocument(
                schema_version=1,
                project_name="demo",
                project_notebook_id="nb",
                documentation_notebook_ids=("doc-1",),
            ),
        )
        self.assertEqual(created.mime_type, JSON_MIME)
        payload = json.loads(drive.contents[created.file_id])
        self.assertEqual(payload["project_notebook_id"], "nb")
        self.assertEqual(payload["documentation_notebook_ids"], ["doc-1"])
        self.assertIn("updated_at", payload)
        loaded = repo.load_mapping(project.file_id, "demo", required=True)
        self.assertEqual(loaded.project_notebook_id, "nb")
        before = drive.contents[created.file_id]
        repo.replace_mapping(
            created.file_id,
            MappingDocument(
                schema_version=1,
                project_name="demo",
                project_notebook_id="nb",
                documentation_notebook_ids=("doc-2",),
            ),
        )
        self.assertNotEqual(drive.contents[created.file_id], before)
        self.assertEqual(
            list(drive.files).count(created.file_id), 1
        )

    def test_duplicate_child_lookup_maps_to_remote_state_error(self):
        drive = FakeDrive()
        project = drive.add_existing(
            title="demo", mime_type=FOLDER_MIME, parent_id="root"
        )
        drive.add_existing(
            title="[PROJECT]demo_mapping.json",
            mime_type=JSON_MIME,
            parent_id=project.file_id,
            text="{}",
        )
        drive.add_existing(
            title="[PROJECT]demo_mapping.json",
            mime_type=JSON_MIME,
            parent_id=project.file_id,
            text="{}",
        )
        repo = LayerRepository(drive)
        with self.assertRaises(RemoteStateError) as context:
            repo.load_mapping(project.file_id, "demo", required=True)
        self.assertEqual(context.exception.code, "duplicate_remote_entry")


if __name__ == "__main__":
    unittest.main()
