# hubstaff-wrapper

Python wrapper and skill for the Hubstaff Tasks API v1 (`https://tasks.hubstaff.com/api/v1`).

## Installation

```bash
cd hubstaff-wrapper/hubstaff-wrapper
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m pip install pytest
```

Python 3.10 or newer is required. Runtime dependency: `requests`.

## Credentials

The wrapper does not perform interactive login. It reads an existing access token from `HUBSTAFF_ACCESS_TOKEN`, or from the authenticated Hubstaff CLI config at `~/.config/hubstaff/config.toml` (`[auth].access_token` and `[auth].expires_at`). Before each request it checks the expiry: if the stored token has expired, it automatically runs `hubstaff check` with a bounded timeout, reloads the token, and continues; if it is not expired, no refresh is attempted. If refreshing fails or the API rejects the token, run `hubstaff check` to refresh credentials or set `HUBSTAFF_ACCESS_TOKEN`. Tokens and authorization headers are never printed or logged.

## CLI

Read a task into JSON:

```bash
hubstaff-wrapper "Task display name" --output task.json [--project "Project name"]
```

Write commands print the resolved target and rendered payload by default. Add `--apply` only after checking the dry run.

```bash
hubstaff-wrapper-writer create --subject "Subject" --project "Project" --list "Todo"
hubstaff-wrapper-writer create --subject "Subject" --project "Project" --list "Todo" --apply
hubstaff-wrapper-writer update "Task display name" --description "New body" --project "Project"
hubstaff-wrapper-writer update "Task display name" --description "New body" --project "Project" --apply
hubstaff-wrapper-writer comment "Task display name" "Comment text" --project "Project" --apply
```

## Python API

```python
from hubstaff_wrapper import Task, TaskPatch, fetch_task_info
from hubstaff_wrapper.client import HubstaffClient
from hubstaff_wrapper.service import HubstaffService

info = fetch_task_info("Task display name", output_path="task.json")
service = HubstaffService(HubstaffClient())
service.create_task(Task(subject="Subject", project_name="Project", list_name="Todo"), dry_run=True)
service.update_task("Task display name", TaskPatch(description="New body"), dry_run=True)
service.add_comment("Task display name", "Comment text", dry_run=True)
```

## Cache

Resolved IDs are stored in `task_to_id_map.json` and `project_to_id_map.json` under `~/.cache/hubstaff-wrapper`, or under `--map-path`. Cached task IDs are validated by a fresh GET; 404/403 or renamed tasks invalidate the entry. Name matching is exact after trimming and Unicode NFC normalization. Ambiguous names raise `AmbiguousNameError` and are not cached.

## v1 limitations

- Fields come only from the Tasks API v1 schema; no v2 fields or IDs.
- Attachments are read-only metadata; upload is unsupported.
- `PATCH /v1/tasks/{task_id}` does not accept `follower_ids`; follower changes are rejected.
- Comments are append-only.
- Hyperlinks and mentions are passed through as ordinary text.
- Updates fetch the current task before computing a delta because v1 has no lock version.
- A network failure during create raises `UnknownWriteOutcomeError` rather than retrying.
