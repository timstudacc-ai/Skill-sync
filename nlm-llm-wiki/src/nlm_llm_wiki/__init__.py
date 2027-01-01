"""Project memory replication into Google Drive and NotebookLM.

The three console-script functions re-exported here are the wrapper's only
public surface; every other module is internal to the replication layer.
"""

from .cli import main_init, main_insert, main_update

__all__ = ["main_init", "main_insert", "main_update"]
