---
name: hubstaff-wrapper
description: Read, create, update, and comment on Hubstaff Tasks through the local `hubstaff-wrapper` and `hubstaff-wrapper-writer` CLIs (Tasks API v1). Use this skill whenever the user mentions a Hubstaff task, project task list, task description, deadline, estimate hours, assignee, follower, label, task attachment, or task comment, or asks to fetch a task to JSON, check a task's details, create a task in a project list, rename a task, change its description or due date, change its estimate or labels, or add a comment to a Hubstaff task. Even if the user only names a task title or project, use this skill instead of calling the Hubstaff API, the `hubstaff` CLI, or hand-building v1 payloads.
---

# Hubstaff Tasks wrapper skill

`hubstaff-wrapper` talks to the Hubstaff Tasks API v1 at `https://tasks.hubstaff.com/api/v1`. It resolves human-readable names (task, project, list, member, label) to numeric v1 IDs, renders v1 payloads, caches resolved IDs, and guards writes with dry runs. Consumers drive the wrapper through its CLI or Python API; they must not hand-build raw Hubstaff payloads.

## Prerequisites

The wrapper assumes the machine is already authenticated. It does not log in and never starts an interactive OAuth flow. It reads the access token from `HUBSTAFF_ACCESS_TOKEN` if set, otherwise from the Hubstaff CLI config at `~/.config/hubstaff/config.toml` (`[auth].access_token` and `[auth].expires_at`). Before each request it checks the stored expiry. If the token has expired, it automatically runs `hubstaff check` with a bounded timeout, reloads the refreshed token from the config, and continues. An unexpired token is used as-is without refreshing it again. If the refresh fails or the API returns 401/403, tell the user to run `hubstaff check` to refresh credentials or set `HUBSTAFF_ACCESS_TOKEN`, then retry. Never print tokens or authorization headers.

Use the project virtual environment. When calling from another directory, use the absolute paths to the venv entry points or set the project root first:

```bash
cd <repo>/hubstaff-wrapper/hubstaff-wrapper
source .venv/bin/activate
python -m pip install -e .
```

The two commands are:

- `hubstaff-wrapper` — read a task into JSON.
- `hubstaff-wrapper-writer` — create, update, or comment on tasks. It prints the resolved target and payload and sends nothing unless `--apply` is passed.

## Reading a task

Use the task display name (the v1 `subject`) as the positional argument. Always pass `--output`; the JSON is written atomically as UTF-8 to that path.

```bash
hubstaff-wrapper "Task display name" --output task.json
```

If the task name could exist in several projects, narrow the lookup with `--project "Project name"`. The wrapper then pages only that project's tasks instead of scanning every active project. If the output says `Ambiguous task name ...`, rerun with `--project`; never guess an ID from the candidate list.

Useful flags: `--project`, `--map-path` (cache directory), `--timeout` (seconds, default 30).

What the JSON contains, all from v1:

- `task_id`, `subject`, `description`
- `deadline` with `start_on`, `due_on`, `due_at`, `done_at`
- `estimate_hours`, `assignee_ids`, `follower_ids`, `mention_ids`, `label_ids`
- `status`, `done`, `list_id`, `list`, `position`, `author_id`
- `timestamps` with `created_at`, `updated_at`
- `project`, `resolved_names` (project, list, assignee/follower/label ID-to-name maps)
- `attachments` (v1 metadata: `id`, `file_name`, `user_id`, `task_id`, `created_at`, `updated_at`)
- `field_sources` showing which v1 endpoint supplied each section

Missing optional v1 fields appear as `null` or empty lists; do not invent values for them. The reader is read-only.

## Writing tasks

The writer reads a JSON file for every write command and always defaults to a dry run. First run without `--apply`, inspect `target` and `payload`, then run the same command with `--apply`. Never add `--apply` on the first attempt.

Write JSON uses flat wrapper field names, not the reader's nested output format. Unknown keys are rejected before any Hubstaff request. Files are UTF-8 JSON objects.

### Create a task

```bash
hubstaff-wrapper-writer create task.json \
  [--map-path DIR] [--timeout SECONDS]
```

```json
{
  "subject": "Task subject",
  "project": "Project name",
  "list": "List name",
  "description": "Task body",
  "due_on": "2026-02-01",
  "estimate_hours": 2.5,
  "assignees": ["Ann Smith", "Bob Jones"],
  "labels": ["Bug", "Feature"],
  "followers": ["Bob Jones"]
}
```

`subject`, `project`, and `list` are required. Use either `due_on` (date) or `due_at` (timezone-aware timestamp; offset is converted to UTC); never both. Names in `assignees`, `labels`, and `followers` must match project members or labels exactly. Null optional fields are treated as absent. Done-type lists are excluded unless the list lookup explicitly includes them; the CLI does not expose done lists for creation, so choose a normal list.

The create command posts to the resolved list, prints the created task, and caches the new task ID.

### Update a task

```bash
hubstaff-wrapper-writer update "Task display name" patch.json \
  [--project "Project name"] \
  [--map-path DIR] [--timeout SECONDS]
```

```json
{
  "subject": "New subject",
  "description": "New body",
  "due_on": "2026-03-01",
  "estimate_hours": 4,
  "assignees": ["Ann Smith"],
  "labels": ["Bug"],
  "external_id": 12345
}
```

The wrapper resolves the task, fetches the current task fresh, and reads the patch file. Only non-null fields from the JSON are applied; a field set to `null` or omitted preserves the current value. The payload sent to Hubstaff contains only fields that differ from the current v1 values. An empty list for `assignees` or `labels` clears that list; for scalar fields such as `description` or deadlines, use the Python API with an explicit `None` field in `TaskPatch` if clearing is required.

`followers` is rejected because v1 task update does not support `follower_ids`. Do not try to work around this by editing raw payloads.

If the subject changes, the ID cache is refreshed automatically. If the update reports no changes, do not retry with `--apply`.

### Add a comment

```bash
hubstaff-wrapper-writer comment "Task display name" comment.json \
  [--project "Project name"] [--map-path DIR] [--timeout SECONDS]
```

```json
{
  "content": "Comment text; links such as https://example.com stay plain text."
}
```

`content` is required and must be a non-empty string; unknown keys are rejected. `attachments` is rejected because Hubstaff Tasks API v1 has no attachment upload for comments. Add `--apply` only after reviewing the dry-run JSON. Comments are append-only; the wrapper cannot edit or delete them.

## Behavior to rely on

- **Name resolution:** names are trimmed and Unicode NFC-normalized, then matched exactly. There is no fuzzy matching. An ambiguous match raises an error listing candidate IDs and nothing is cached.
- **Cache:** `task_to_id_map.json` and `project_to_id_map.json` live under `~/.cache/hubstaff-wrapper`, or under `--map-path`. Cached task IDs are always verified with a fresh task fetch; a 404/403 or renamed task invalidates the entry and triggers one re-resolution.
- **Pagination:** all collection endpoints are paged until an empty page is returned.
- **Auth and token expiry:** an expired stored token is refreshed automatically before the request by running `hubstaff check`; an unexpired token is not refreshed. Refresh failures and 401/403 stop with guidance to run `hubstaff check` or set `HUBSTAFF_ACCESS_TOKEN`. Only HTTP 429 is retried, with `Retry-After` honored and bounded attempts.
- **Unknown create outcome:** if the connection fails while creating, the wrapper reports an unknown write outcome instead of retrying. Check in Hubstaff whether the task exists before recreating it.
- **JSON input validation:** create, update, and comment loaders reject malformed JSON, non-object roots, unknown keys, and invalid field types before resolving names or calling Hubstaff.
- **No server lock version:** v1 has no lock field; the wrapper relies on reading the task immediately before computing the diff.

## v1 limits

- Only v1 fields are used. There is no `metadata` object, no v2 IDs, and no v2 endpoints.
- Attachments are read-only metadata; upload is not available, and comment JSON rejects `attachments`.
- Hyperlinks and user mentions are passed through as plain string content; maintain the text the user gave without trying to serialize mention or link markup.

## Python API for scripts

When a script needs structured access, import the wrapper instead of shelling out:

```python
from hubstaff_wrapper import Task, TaskPatch, fetch_task_info
from hubstaff_wrapper.client import HubstaffClient
from hubstaff_wrapper.service import HubstaffService

info = fetch_task_info("Task display name", output_path="task.json")
service = HubstaffService(HubstaffClient())
service.create_task(Task(subject="Subject", project_name="Project", list_name="Todo"), dry_run=True)
service.update_task("Task display name", TaskPatch(description="New body"), dry_run=True)
service.add_comment("Task display name", "Text", dry_run=True)
```

See `references/hubstaff-tasks-v1-payloads.md` for exact v1 endpoints, envelopes, field schemas, and payload key names.
