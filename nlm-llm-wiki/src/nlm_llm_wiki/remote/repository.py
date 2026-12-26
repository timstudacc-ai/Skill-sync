from __future__ import annotations

from typing import Any

from gwscli_wrapper.drive_ops import DriveOperations
from gwscli_wrapper.reading_docs import GwscliError

from ..domain.errors import RemoteStateError
from ..domain.mapping import MappingDocument, parse_mapping, serialize_mapping
from ..domain.models import DriveFile, RemoteLayerState
from ..domain.naming import (
    ARTIFACTS_DIR,
    LAYER_ROOT_TITLE,
    MEMORY_BANK_DIR,
    mapping_file_title,
)
from .errors import translate_drive_error

FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"
JSON_MIME_TYPE = "application/json"
ROOT_PARENT_ID = "root"


class LayerRepository:
    def __init__(self, drive: DriveOperations) -> None:
        self._drive = drive

    def _call(self, operation: str, function: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except GwscliError as error:
            raise translate_drive_error(error, operation) from error

    def locate(
        self,
        project_name: str,
        *,
        create_root: bool = False,
        create_project: bool = False,
    ) -> RemoteLayerState:
        root_folder = self._call(
            "child lookup",
            self._drive.find_child,
            ROOT_PARENT_ID,
            LAYER_ROOT_TITLE,
            mime_type=FOLDER_MIME_TYPE,
        )
        if root_folder is None and create_root:
            root_folder = self._call(
                "folder creation",
                self._drive.create_folder,
                LAYER_ROOT_TITLE,
                parent_id=ROOT_PARENT_ID,
            )
        project_folder: DriveFile | None = None
        mapping_file: DriveFile | None = None
        if root_folder is not None:
            project_folder = self._call(
                "child lookup",
                self._drive.find_child,
                root_folder.file_id,
                project_name,
                mime_type=FOLDER_MIME_TYPE,
            )
            if project_folder is None and create_project:
                project_folder = self._call(
                    "folder creation",
                    self._drive.create_folder,
                    project_name,
                    parent_id=root_folder.file_id,
                )
            if project_folder is not None:
                mapping_file = self._call(
                    "child lookup",
                    self._drive.find_child,
                    project_folder.file_id,
                    mapping_file_title(project_name),
                    mime_type=JSON_MIME_TYPE,
                )
        return RemoteLayerState(
            root_folder=root_folder,
            project_folder=project_folder,
            mapping_file=mapping_file,
            folders={},
            files={},
        )

    def ensure_folder_path(
        self,
        project_folder_id: str,
        relative_dir: str,
        folder_cache: dict[str, str],
    ) -> str:
        current_id = project_folder_id
        current_path = ""
        for part in [part for part in relative_dir.split("/") if part]:
            current_path = f"{current_path}/{part}".lstrip("/")
            if current_path in folder_cache:
                current_id = folder_cache[current_path]
                continue
            existing = self._call(
                "child lookup",
                self._drive.find_child,
                current_id,
                part,
                mime_type=FOLDER_MIME_TYPE,
            )
            if existing is None:
                existing = self._call(
                    "folder creation",
                    self._drive.create_folder,
                    part,
                    parent_id=current_id,
                )
            folder_cache[current_path] = existing.file_id
            current_id = existing.file_id
        return current_id

    def load_mapping(
        self,
        project_folder_id: str,
        project_name: str,
        *,
        required: bool,
    ) -> MappingDocument | None:
        mapping_file = self._call(
            "child lookup",
            self._drive.find_child,
            project_folder_id,
            mapping_file_title(project_name),
            mime_type=JSON_MIME_TYPE,
        )
        if mapping_file is None:
            if required:
                raise RemoteStateError(
                    f"Mapping file {mapping_file_title(project_name)!r} is missing.",
                    code="mapping_missing",
                )
            return None
        text = self._call(
            "text download", self._drive.download_text, mapping_file.file_id
        )
        return parse_mapping(text, expected_project_name=project_name)

    def create_mapping(
        self,
        project_folder_id: str,
        document: MappingDocument,
    ) -> DriveFile:
        return self._call(
            "file creation",
            self._drive.create_text_file,
            mapping_file_title(document.project_name),
            parent_id=project_folder_id,
            text=serialize_mapping(document),
            content_mime_type=JSON_MIME_TYPE,
            convert_to_google_type=False,
        )

    def replace_mapping(
        self,
        mapping_file_id: str,
        document: MappingDocument,
    ) -> None:
        self._call(
            "text revision upload",
            self._drive.replace_text_file,
            mapping_file_id,
            text=serialize_mapping(document),
            content_mime_type=JSON_MIME_TYPE,
        )

    def scan_tree(
        self,
        project_folder_id: str,
        folder_cache: dict[str, str],
    ) -> tuple[dict[str, str], dict[str, DriveFile]]:
        folders: dict[str, str] = {}
        files: dict[str, DriveFile] = {}

        def walk(folder_id: str, folder_path: str) -> None:
            children = self._call(
                "child listing", self._drive.list_children, folder_id
            )
            for child in sorted(
                children, key=lambda item: (item.title, item.file_id)
            ):
                if child.mime_type == FOLDER_MIME_TYPE:
                    child_path = f"{folder_path}/{child.title}".lstrip("/")
                    if child_path in folders:
                        raise RemoteStateError(
                            f"Duplicate remote folder path: {child_path}.",
                            code="duplicate_remote_entry",
                        )
                    folders[child_path] = child.file_id
                    folder_cache[child_path] = child.file_id
                    walk(child.file_id, child_path)
                    continue
                if child.title in files:
                    raise RemoteStateError(
                        f"Duplicate remote file title: {child.title}.",
                        code="duplicate_remote_title",
                    )
                files[child.title] = child

        for topic_dir in (MEMORY_BANK_DIR, ARTIFACTS_DIR):
            if topic_dir in folder_cache:
                topic_id = folder_cache[topic_dir]
            else:
                topic = self._call(
                    "child lookup",
                    self._drive.find_child,
                    project_folder_id,
                    topic_dir,
                    mime_type=FOLDER_MIME_TYPE,
                )
                if topic is None:
                    continue
                topic_id = topic.file_id
                folder_cache[topic_dir] = topic_id
            folders[topic_dir] = topic_id
            walk(topic_id, topic_dir)
        return folders, files
