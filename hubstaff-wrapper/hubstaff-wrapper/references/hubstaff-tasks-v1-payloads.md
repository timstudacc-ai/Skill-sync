# Hubstaff Tasks API v1 payload reference

Base URL: `https://tasks.hubstaff.com/api/v1`. Auth: OAuth2 bearer token with `tasks:read` and `tasks:write` scopes. The wrapper does not exchange tokens; it reads an existing token.

## Endpoints and envelopes

| Operation | Method and path | Success envelope |
| --- | --- | --- |
| List projects | `GET /v1/projects?status=active\|archived` | `{"projects": [...]}` |
| Get project | `GET /v1/projects/{project_id}` | `{"project": {...}}` |
| List project lists | `GET /v1/projects/{project_id}/lists` | `{"lists": [...]}` |
| List project tasks | `GET /v1/projects/{project_id}/tasks` | `{"tasks": [...]}` |
| List project members | `GET /v1/projects/{project_id}/members` | `{"members": [...]}` |
| List project labels | `GET /v1/projects/{project_id}/labels` | `{"labels": [...]}` |
| Get task | `GET /v1/tasks/{task_id}` | `{"task": {...}}` |
| Update task | `PATCH /v1/tasks/{task_id}` | `{"task": {...}}` |
| Create task | `POST /v1/lists/{list_id}/tasks` | `{"task": {...}}` |
| List task attachments | `GET /v1/tasks/{task_id}/attachments` | `{"attachments": [...]}` |
| List task comments | `GET /v1/tasks/{task_id}/comments` | `{"comments": [...]}` |
| Create comment | `POST /v1/tasks/{task_id}/comments` | `{"comment": {...}}` |

Collection endpoints accept `page_start_id` (default 0) and `page_limit`. `page_start_id` is inclusive, so the wrapper sends `page_limit=100`, advances `page_start_id` to the last returned item's `id` plus 1, and stops on an empty page. A cursor that does not advance or a non-integer item ID raises `PaginationError`.

## Error envelope

```json
{"code": "string", "error": "string"}
```

Retry only HTTP 429, honoring `Retry-After` with bounded attempts. HTTP 401/403 surface as `AuthError`; others as `ApiError`.

## Writer JSON input

The writer CLI accepts flat JSON files and validates them before resolving names or calling Hubstaff. Unknown keys are rejected. Write JSON is distinct from the reader's nested output.

- Create: `create task.json`; required keys `subject`, `project`, `list`. Optional keys: `description`, `due_on` or `due_at` (not both), `estimate_hours`, `assignees`, `labels`, `followers`.
- Update: `update "Task display name" patch.json`; allowed keys: `subject`, `description`, `due_on`, `due_at`, `estimate_hours`, `assignees`, `labels`, `external_id`. Non-null values update the field; `null` and omitted fields preserve the current value. An empty `assignees` or `labels` list clears that list. `followers` is rejected. Null/omitted fields are passed to the model as `UNSET`, so only changed non-null values appear in the PATCH payload.
- Comment: `comment "Task display name" comment.json`; required key `content` (non-empty plain-text string). `attachments` is rejected because v1 has no comment attachment upload; links remain literal text.

## Request bodies

The wrapper sends nested JSON. The API also accepts form-urlencoded bodies using the bracketed names in the left column.

### Create task (`POST /v1/lists/{list_id}/tasks`)

| Form key | JSON key under `task` | Type | Required |
| --- | --- | --- | --- |
| `task[subject]` | `subject` | string | yes |
| `task[description]` | `description` | string | no |
| `task[due_on]` | `due_on` | date `YYYY-MM-DD` | no |
| `task[due_at]` | `due_at` | date-time UTC | no |
| `task[estimate_hours]` | `estimate_hours` | number | no |
| `task[assignee_ids]` | `assignee_ids` | integer array | no |
| `task[label_ids]` | `label_ids` | integer array | no |
| `task[follower_ids]` | `follower_ids` | integer array | no |
| `task[assigned_to_id]` | `assigned_to_id` | integer | no |

### Update task (`PATCH /v1/tasks/{task_id}`)

Accepted payload fields: `task[subject]`, `task[description]`, `task[due_at]`, `task[due_on]`, `task[estimate_hours]`, `task[assignee_ids]`, `task[label_ids]`, `task[external_id]`. Only changed fields are sent. `follower_ids` is not accepted. The wrapper sends `null` to clear `description`, deadline, or `estimate_hours`, and `[]` to clear assignee or label lists.

### Create comment (`POST /v1/tasks/{task_id}/comments`)

Body: `{"comment": {"content": "text"}}`; form key `comment[content]`.

## v1 entity fields

- Task: `id`, `subject`, `description`, `author_id`, `assignee_ids`, `estimate_hours`, `follower_ids`, `mention_ids`, `label_ids`, `position`, `list_id`, `done`, `status`, `list`, `start_on`, `due_on`, `due_at`, `done_at`, `created_at`, `updated_at`.
- Project: `id`, `name`, `archived`, `organization_id`, `folder_id`, `created_at`, `updated_at`.
- List: `id`, `name`, `project_id`, `position`, `task_count`, `type`, `created_at`, `updated_at`.
- Member: `id`, `email`, `name`, `screen_name`, `time_zone`, `created_at`, `updated_at`.
- Label: `id`, `name`, `color`, `project_id`, `created_at`, `updated_at`.
- Attachment: `id`, `file_name`, `user_id`, `task_id`, `created_at`, `updated_at`.
- Comment: `id`, `content`, `user_id`, `mentions`, `task_id`, `created_at`, `updated_at`.

## Anonymized examples

```json
{"projects": [{"id": 1001, "name": "Project Example", "archived": false, "organization_id": 10, "folder_id": 5, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-02T00:00:00Z"}]}
```

```json
{"task": {"id": 2002, "subject": "Example task", "description": "Example body", "author_id": 4, "assignee_ids": [5], "estimate_hours": 2.0, "follower_ids": [], "mention_ids": [], "label_ids": [7], "position": 1, "list_id": 101, "done": false, "status": "open", "list": {"id": 101, "name": "Todo", "project_id": 1001, "type": "normal"}, "start_on": null, "due_on": "2026-02-01", "due_at": null, "done_at": null, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-02T00:00:00Z"}}
```

```json
{"attachments": [{"id": 3, "file_name": "example.pdf", "user_id": 5, "task_id": 2002, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}]}
```

```json
{"comment": {"id": 8, "content": "Example comment", "user_id": 5, "mentions": [], "task_id": 2002, "created_at": "2026-01-03T00:00:00Z", "updated_at": "2026-01-03T00:00:00Z"}}
```

## Deferred capabilities

- Attachment upload: v1 exposes only attachment listing metadata.
- Hyperlinks: description and comment bodies are strings; the wrapper passes text unchanged.
- Mentions: task `mention_ids` and comment `mentions` exist, but inline mention syntax is undocumented; the wrapper passes text unchanged.
