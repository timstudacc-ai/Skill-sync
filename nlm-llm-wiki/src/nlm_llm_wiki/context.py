from __future__ import annotations

from dataclasses import dataclass

from gwscli_wrapper.drive_ops import DriveOperations

from .local.scanner import LocalMemoryScanner
from .notebooks.nlm_client import NlmClient
from .notebooks.synchronizer import NotebookSynchronizer
from .remote.replicator import DriveReplicator
from .remote.repository import LayerRepository
from .reporting import OperationReport
from .writing.document_writer import MarkdownDocumentWriter


@dataclass
class OperationContext:
    drive: DriveOperations
    nlm: NlmClient
    repository: LayerRepository
    replicator: DriveReplicator
    synchronizer: NotebookSynchronizer
    scanner: LocalMemoryScanner
    report: OperationReport


def create_context(
    report: OperationReport,
    *,
    drive: DriveOperations | None = None,
    nlm: NlmClient | None = None,
    repository: LayerRepository | None = None,
    replicator: DriveReplicator | None = None,
    synchronizer: NotebookSynchronizer | None = None,
    scanner: LocalMemoryScanner | None = None,
    doc_writer: MarkdownDocumentWriter | None = None,
) -> OperationContext:
    drive_ops = drive or DriveOperations()
    nlm_client = nlm or NlmClient()
    repository_layer = repository or LayerRepository(drive_ops)
    writer = doc_writer or MarkdownDocumentWriter()
    replicator_layer = replicator or DriveReplicator(
        drive_ops, repository_layer, writer
    )
    synchronizer_layer = synchronizer or NotebookSynchronizer(nlm_client)
    scanner_layer = scanner or LocalMemoryScanner()
    return OperationContext(
        drive=drive_ops,
        nlm=nlm_client,
        repository=repository_layer,
        replicator=replicator_layer,
        synchronizer=synchronizer_layer,
        scanner=scanner_layer,
        report=report,
    )
