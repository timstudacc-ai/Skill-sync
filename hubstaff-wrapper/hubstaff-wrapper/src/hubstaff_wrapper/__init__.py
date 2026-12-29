"""Public package surface for the Hubstaff Tasks v1 wrapper.

The CLIs and scripts import ``Task``, ``TaskPatch``, and ``fetch_task_info``
from here; write services live in ``hubstaff_wrapper.service``.
"""

from .models import Task, TaskPatch
from .reader import fetch_task_info

__all__ = ["Task", "TaskPatch", "fetch_task_info"]
