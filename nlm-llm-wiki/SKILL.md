---
name: nlm-llm-wiki
description: >-
  Replicate a project's local memory-bank/ and artifacts/ files to Google Drive
  and register or sync them as Drive sources in Google NotebookLM notebooks
  with the nlm-llm-wiki wrapper. Use whenever the user asks to initialize,
  update, prune, or insert project memory into NotebookLM; register a
  documentation notebook for project memory; force-sync project memory
  sources; or diagnose the nlm-llm-wiki layer, even if they do not name the
  commands. Not for reading or querying notebooks; use nlm-cli-skill for
  retrieval.
---

# nlm-llm-wiki (project memory to Drive and NotebookLM)

This wrapper mirrors a local project memory root into Google Drive and keeps
NotebookLM Drive sources in sync with the mirrored files. Local project memory
remains the source of truth. The wrapper writes only the local hash state file
`.nlm-llm-wiki/hashes.json` under the project root; `memory-bank/` and
`artifacts/` stay read-only to the wrapper. It never manages wiki pages, schema
documents, aliases, or NotebookLM Studio content.

The wrapper exposes three shell commands: `nlm_llm_wiki_init`,
`nlm_llm_wiki_update`, and `nlm_llm_wiki_insert`. Use only these operations for
project memory replication.

## Installation and prerequisites

The package is a Python project with console scripts.

- Python 3.10 or newer.
- `markdown-it-py==3.0.0` for Markdown parsing. `run.sh` installs it into the
  editable virtual environment from `pyproject.toml`.
- `nlm` on `PATH` (version 0.21.3 or compatible newer). The wrapper uses the
  active `nlm` profile; no profile flag is exposed.
- `gwscli` on `PATH` (version 1.0.24 or compatible newer).
- One Google identity, or equivalent access, authorized in both `nlm` and
  `gwscli`. NotebookLM Drive sources require the notebook account to have
  access to the replicated Drive files.
- A local project memory root containing `memory-bank/` and `artifacts/` as
  real directories. Neither may be missing or a symlink.

Use `run.sh` from this directory as the stable entry point. It resolves the
skill directory even through a symlink, creates `.venv` automatically when it
is missing, installs both `gwscli-wrapper` (from the sibling checkout) and
`nlm-llm-wiki` editable so `gwscli_wrapper` source changes are reflected
immediately, and repairs stale absolute paths in `.venv` after the skill
directory moves:

```bash
./run.sh update \
  --local_path "/path/to/project-memory" \
  --project_name "example-project"
./run.sh init --local_path "/path/to/project-memory" --project_name "example-project"
./run.sh insert \
  --local_path "/path/to/project-memory" \
  --project_name "example-project" \
  --notebook_id "NOTEBOOK_ID"
./run.sh python -c "import nlm_llm_wiki, gwscli_wrapper; print(nlm_llm_wiki.__file__)"
./run.sh pip list
```

`init`, `update`, `insert`, `python`, `pip`, and `help` are the supported
subcommands; `./run.sh help` lists them. Prefer the launcher over calling
`.venv/bin/...` directly: moving or renaming the skill directory invalidates
the venv's shebangs and editable `.pth` files, and `run.sh` repairs them. If
`gwscli-wrapper` is not located in a sibling directory, set
`NLM_LLM_WIKI_GWSCLI_WRAPPER` to the wrapper checkout path.

The editable install also exposes `nlm_llm_wiki_init`, `nlm_llm_wiki_update`,
and `nlm_llm_wiki_insert` as console scripts. To create or rebuild the
environment manually:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ../gwscli-wrapper/gwscli-wrapper -e .
```

At the time of writing, the package tests had not been executed.

## Garbage validation (mandatory before every command)

The wrapper replicates every supported file under `memory-bank/` and
`artifacts/`. Anything left there becomes a Drive file and NotebookLM source,
so the local project memory root must be cleaned before every `init`, `update`,
or `insert`.

1. List every file under `memory-bank/` and `artifacts/`, including nested
   directories. Briefly inspect names and read just enough content to classify
   each file; do not paste whole files into chat.
2. Flag garbage that is not project memory:
   - documentation unrelated to this project, such as vendor API references,
     third-party manuals, or downloaded web pages;
   - temporary files, scratch notes, logs, caches, editor backups, and
     generated temporary outputs;
   - todo lists, task lists, and backlog scratch files (for example
     `TODO.md`, `todo.txt`), unless the user explicitly says the list is part
     of the project memory.
3. Keep project memory files: project overview, architecture and design notes,
   decisions, constraints, plans, project artifacts, and `INDEX.md` indexes.
   If a file's role is ambiguous, ask the user before moving it; do not guess
   and do not delete anything.
4. Move flagged files out of the project memory root, preserving their
   relative paths under a sibling quarantine directory such as
   `<parent>/<local-path-name>-garbage/`. Use a timestamped or unique suffix
   instead of overwriting an existing quarantine entry. Never move or delete
   files outside `memory-bank/` and `artifacts/`.
5. Re-scan `memory-bank/` and `artifacts/` to confirm only project memory
   remains, then run the wrapper command against that clean root. Report to
   the user which files were moved and where they went.

The wrapper does not filter filenames or file content; this validation step is
the agent's responsibility, and the wrapper operations must only be run after
the root is clean.

## Commands and arguments

```text
nlm_llm_wiki_init   --local_path PATH --project_name NAME [--override]
nlm_llm_wiki_update --local_path PATH --project_name NAME [--prune]
nlm_llm_wiki_insert --local_path PATH --project_name NAME --notebook_id ID
```

| Argument | Required | Meaning |
| --- | --- | --- |
| `--local_path` | Yes, all commands | Local project memory root. `~` is expanded and relative paths are resolved to absolute paths. It must exist as a directory containing real `memory-bank/` and `artifacts/` directories. |
| `--project_name` | Yes, all commands | Project name used in Drive titles and the project notebook title. It must be non-empty, have no leading or trailing whitespace, be at most 200 characters, not be `.` or `..`, and contain no `/`, `\`, NUL, or control characters. |
| `--notebook_id` | Yes, `insert` only | Non-empty NotebookLM notebook ID. It must refer to an existing notebook and must not be the project notebook. Aliases and notebook names are not accepted. |
| `--override` | No, `init` only | Repairs or overwrites an existing layer in place. Use only when the user explicitly asks to repair or override. |
| `--prune` | No, `update` only | Trashes orphaned Drive files under the project's `memory-bank/` and `artifacts/` trees. Use only when the user explicitly asks to prune. |

Boolean flags do not take values. Argument errors from `argparse` print usage
to stderr and exit 1 without a JSON report. Post-parse validation errors print
a JSON error report to stdout and exit 1.

## What each command does

### `nlm_llm_wiki_init`

Initializes the remote project memory layer on a fresh project or, with
`--override`, repairs or overwrites it.

- Fresh initialization creates the fixed Drive root folder `nlm-llm-wiki` under
  My Drive when absent, creates the project folder `<project_name>` under it,
  replicates supported local files, registers and syncs project memory sources
  in the project notebook, and writes the mapping file last.
- The project notebook is named `[PROJECT]<project_name>` with no space. Fresh
  initialization matches existing notebooks by exact title: zero matches
  creates a notebook, one match reuses it with a warning, and multiple matches
  fail with exit 2 (`notebook_ambiguous`).
- If the project folder and mapping file already exist and `--override` is not
  given, init is a no-op: it validates the layer and mapping and returns
  success with `changed=false` without remote writes.
- If the project folder exists but the mapping file is missing, init without
  `--override` fails with exit 2 (`layer_partial`). With `--override`, it
  repairs the layer using the existing folder and creates the mapping.
- With `--override`, existing Drive folder IDs and mapping file ID are kept
  when they exist. The existing mapping's `documentation_notebook_ids` are
  preserved. If the
  mapped project notebook still exists, it is reused; if NotebookLM reports it
  missing, a new `[PROJECT]<project_name>` notebook is created, a warning is
  emitted, and the new ID replaces the old one. `--override` also bypasses the
  local hash map: every supported file is uploaded or updated and every
  expected project source is marked stale and force-synced.
- Fresh init has no local hash state, so it uploads all supported files and
  marks every expected project source stale. Init writes the local hash map
  after a successful project notebook sync; if that sync records errors, the
  hash map is left unchanged.
- Init synchronizes only the project notebook. Documentation notebooks are not
  added or synchronized by init; their saved IDs are preserved for later
  updates.
- Init never deletes remote files or trashes orphan Drive files. A malformed
  mapping is rejected with exit 2 even with `--override`; fix or remove that
  mapping file manually in Drive, then rerun `init --override` if the folder
  should be repaired.
- On successful work, `changed` is true.

### `nlm_llm_wiki_update`

Updates an existing project memory layer and synchronizes every mapped
notebook.

- Requires a complete layer: root folder, project folder, and valid mapping
  file. A missing root, project folder, or mapping file fails with exit 2
  (`layer_missing`); a malformed or mismatched mapping fails with exit 2
  (`mapping_invalid` or `mapping_project_mismatch`).
- Supported local files are replicated in sorted relative-path order only
  when needed: when the path has no stored hash, its current SHA-256 hash
  differs from the stored value, the Drive file is missing, or the remote title
  has the wrong MIME type. Unchanged files whose Drive file exists with the
  expected MIME type are skipped: their Drive files are not rewritten and their
  NotebookLM sources are not re-synced. Missing Drive files are created;
  existing native Docs and PDFs are updated in place while keeping the same
  Drive file ID so NotebookLM Drive source references remain valid. A remote
  title with the wrong MIME type fails as an item error
  (`remote_type_conflict`) and is left unchanged.
- A local `INDEX.md` under `memory-bank/` or `artifacts/` is replicated and
  updated like any other Markdown file.
- Orphans are remote files under `memory-bank/` or `artifacts/` whose title
  does not match any local path. Local unsupported files still count as local
  paths, so a remote title matching an unsupported local file is not pruned.
  Without `--prune`, orphans are reported with action `reported` and nothing
  changes. With `--prune`, each orphan Drive file is trashed: success reports
  action `trashed`; failure reports action `failed` plus an
  `orphan_trash_failed` item error. Empty Drive folders are left in place.
  `--prune` never deletes NotebookLM sources or folders.
- Every mapped notebook is synchronized: project notebook first, then
  documentation notebooks in mapping order, deduplicated by ID. For each
  notebook, missing project memory Drive sources are added; newly added sources
  and stale expected sources (new, changed, or forced files) are force-synced
  by explicit source ID. Unchanged expected sources are not re-synced.
  Unrelated sources and unmapped notebooks are not modified.
- Dangling NotebookLM sources are reported in `dangling_sources` whether or
  not `--prune` is set.
- Pending hashes for successfully created or updated Drive files are committed
  only when every mapped notebook sync succeeded without errors. If any mapped
  notebook sync fails, `hashes.json` is left unchanged so the next update
  re-uploads the affected files and retries.
- Update reports `changed=true` once the run proceeds, even when every file is
  unchanged and no source is synced.

### `nlm_llm_wiki_insert`

Registers a documentation notebook in the mapping file and synchronizes
project memory into it.

- Requires a complete layer and valid mapping file. The target notebook must
  exist and must not be the mapped project notebook; otherwise the command
  fails with exit 2 (`notebook_not_found`, `target_is_project_notebook`,
  `layer_missing`, `mapping_invalid`, or `mapping_project_mismatch`).
- If the target notebook ID is not already in `documentation_notebook_ids`, it
  is appended and the mapping file is rewritten in place with the same mapping
  file ID, a deduplicated sorted list, and a fresh `updated_at`. If the ID is
  already present, the mapping is unchanged.
- Insert does not create or modify Drive files and does not commit local
  hashes. It checks supported local files against the remote tree: a supported
  local file missing from Drive records a `remote_file_missing` item error, and
  a remote title with the wrong MIME type records `remote_type_conflict`.
  Processing continues with the files present.
- The target documentation notebook is synchronized: missing project memory
  sources are added, and stale expected sources computed from the local hash
  map plus newly added sources are force-synced. Insert does not synchronize
  the project notebook or other documentation notebooks.
- Repeating insert with the same notebook ID is idempotent: no duplicate
  mapping entry, no duplicate sources, and only stale or newly added sources
  are synced.
- `changed` is true when the mapping changed, errors were recorded, sources
  were added, or `sources_synced` is greater than zero; a clean repeat with no
  mapping changes, no errors, no additions, and no stale sources reports
  `changed=false`.

## Local hash state and one-way synchronization

The wrapper keeps one local optimization cache at
`<local_path>/.nlm-llm-wiki/hashes.json`. It is the only local file the wrapper
writes; `memory-bank/` and `artifacts/` stay read-only to the wrapper, and the
scanner only walks those two folders so the cache is never replicated or
treated as project memory.

```json
{
  "schema_version": 1,
  "project_name": "example-project",
  "files": {
    "memory-bank/projectbrief.md": "<sha256 hex digest>",
    "artifacts/plans/plan.pdf": "<sha256 hex digest>"
  },
  "updated_at": "2027-01-01T13:00:00Z"
}
```

- Keys are the same POSIX relative paths used for Drive and NotebookLM titles.
- Hashes are SHA-256 digests of the local file bytes, read in chunks.
- `schema_version` must equal `1`; unknown fields are ignored on read and
  removed on write. Writes are atomic through a temporary file in
  `.nlm-llm-wiki/` followed by replacement of `hashes.json`.
- Missing or malformed state is treated as an empty hash map with a warning,
  causing a safe full upload and source sync. Deleting `hashes.json` or moving
  the project root has the same effect and is the documented recovery path.
- Fast path: unchanged files are not rewritten on Drive and their NotebookLM
  sources are not re-synced. First runs with a missing hash map and
  `init --override` rebuild the state with a full run.
- Failure behavior: if any mapped notebook sync fails, pending hash updates are
  not committed and the next update re-uploads and retries the affected files.
  Hash entries for deleted local files may remain; they are harmless because
  orphan deletion remains explicit.
- Synchronization is one-way: the local memory bank is the sole source of
  truth. Files or folders added on the remote side are not pulled back, remote
  edits are not preserved, and empty remote folders are not deleted
  automatically.
- `update --prune` trashes only orphaned Drive files and never deletes
  NotebookLM sources or folders.

## Remote layout and mapping file contract

```text
My Drive/
└── nlm-llm-wiki/
    └── <project_name>/
        ├── [PROJECT]<project_name>_mapping.json
        ├── memory-bank/
        │   └── ... files titled memory-bank/<relative path>
        └── artifacts/
            └── ... files titled artifacts/<relative path>
```

Each Drive file title and NotebookLM source title is the project-relative path
with forward slashes, for example `memory-bank/projectbrief.md` or
`artifacts/plans/plan.pdf`. Titles are unique across folders and are the live
matching key because `nlm source list --drive --json` exposes no Drive file ID.
Drive folders mirror the local directory hierarchy; parent folders are created
as needed when placing files. Duplicate remote folder paths or file titles are
remote state errors (exit 2).

| Local input | Drive representation | Drive MIME type | `nlm source add --type` | `nlm source list` type |
| --- | --- | --- | --- | --- |
| `*.md` | Native Google Doc created from Markdown | `application/vnd.google-apps.document` | `doc` | `google_docs` |
| `*.pdf` | PDF blob uploaded with conversion disabled | `application/pdf` | `pdf` | `pdf` |
| Mapping JSON | JSON blob at project folder root | `application/json` | Never added as a source | Not applicable |
| Any other file | Skipped and reported | Not uploaded | Not applicable | Not applicable |

Symlinks inside the topic folders are not followed and are reported as skipped
(`symlink_not_followed`). Unsupported file types are skipped and reported
(`unsupported_file_type`); unreadable entries are reported as `file_unreadable`.

The mapping file is named `[PROJECT]<project_name>_mapping.json` and is a JSON
blob at the project folder root. Its contract is:

```json
{
  "documentation_notebook_ids": [
    "documentation-notebook-uuid"
  ],
  "project_name": "hexapod-navigation",
  "project_notebook_id": "project-notebook-uuid",
  "schema_version": 1,
  "updated_at": "2026-12-26T09:20:20Z"
}
```

- `schema_version` must equal `1`.
- `project_name` must match `--project_name`.
- `project_notebook_id` must be a non-empty string.
- `documentation_notebook_ids` must be a list of non-empty strings. Entries
  are deduplicated; writing sorts and deduplicates the list.
- `updated_at` is optional on read and is set to the current UTC time in
  ISO 8601 seconds format on write.
- Unknown fields are ignored on read and removed on write.
- The mapping file never stores local paths, Drive file IDs, or NotebookLM
  source IDs.

## Source registration and synchronization

- The wrapper matches sources by exact live title through
  `nlm source list <notebook_id> --drive --skip-freshness --json`. It compares
  live titles and types with expected relative-path titles and does not persist
  a source mapping; the local content-hash map only decides which existing
  expected sources are stale.
- Only sources whose titles begin with `memory-bank/` or `artifacts/` are
  project memory sources. Sources outside that namespace are ignored.
- A live source in that namespace whose title is not expected from the current
  supported local files is a dangling source. Dangling sources are reported for
  manual removal in the NotebookLM GUI; the wrapper never calls
  `nlm source delete`.
- Missing sources are added only after checking existing titles, because adding
  the same Drive document twice creates a duplicate source. A live source with
  the same title but wrong type is reported as `source_title_conflict` and is
  not added again.
- After a source add, the wrapper re-lists sources to verify the title. Native
  Docs with slash-containing titles can briefly report `Untitled`; the wrapper
  retries the list up to five times, two seconds apart. An unverified title
  records `source_title_unverified`. An ambiguous add failure is re-checked by
  listing before at most one retry; the wrapper does not blindly replay
  mutations.
- Source sync uses explicit source IDs, because `nlm source sync` with no IDs
  selects only sources NotebookLM considers stale. Only sources marked stale by
  the local hash map, sources whose Drive file was added or changed this run,
  and sources newly added to the notebook are selected; unchanged sources are
  not re-synced. Stale IDs are resolved by matching live source titles and
  requiring the live type to match the expected source type, so a wrong-type
  conflict is never synced. IDs are deduplicated, sorted, and sent in chunks of
  20. The wrapper parses `Synced <N> source(s)` from each chunk; a mismatch
  between requested and reported sync counts records
  `source_sync_count_mismatch` as an item error. Exit code 0 alone is not
  treated as proof of sync.
- Source adds wait for processing with a 600-second wait timeout and can take
  several minutes per source. Allow long-running commands to finish; do not
  interrupt or blindly rerun an in-flight source add. Mutating `nlm` calls are
  paced at least two seconds apart.

## JSON report and exit codes

Every command that passes argument parsing writes one JSON object to stdout.
Diagnostics and progress go to stderr. The report envelope is:

```json
{
  "schema_version": 1,
  "operation": "update",
  "status": "ok",
  "project_name": "example-project",
  "changed": true,
  "remote": {
    "root_folder_id": "root-folder-id",
    "project_folder_id": "project-folder-id",
    "mapping_file_id": "mapping-file-id",
    "project_notebook_id": "project-notebook-uuid",
    "documentation_notebook_ids": ["documentation-notebook-uuid"]
  },
  "counts": {
    "local_files_scanned": 2,
    "markdown_files": 1,
    "pdf_files": 1,
    "skipped_files": 1,
    "drive_files_created": 0,
    "drive_files_updated": 2,
    "sources_added": 0,
    "sources_synced": 4,
    "orphans_reported": 1,
    "orphans_trashed": 0,
    "dangling_sources": 0
  },
  "notebooks": [
    {
      "notebook_id": "project-notebook-uuid",
      "title": "[PROJECT]example-project",
      "role": "project",
      "sources_added": 0,
      "sources_synced": 2,
      "errors": []
    },
    {
      "notebook_id": "documentation-notebook-uuid",
      "title": "",
      "role": "documentation",
      "sources_added": 0,
      "sources_synced": 2,
      "errors": []
    }
  ],
  "skipped": [
    {
      "path": "artifacts/images/diagram.png",
      "reason": "unsupported_file_type"
    }
  ],
  "orphans": [
    {
      "title": "artifacts/old.pdf",
      "drive_file_id": "old-drive-id",
      "mime_type": "application/pdf",
      "action": "reported"
    }
  ],
  "dangling_sources": [],
  "warnings": [],
  "errors": []
}
```

- `status` is `ok`, `partial`, or `error`. A recorded item or notebook error
  makes the final status `partial`; a fatal error makes it `error`.
- `changed` is false for an idempotent no-op init and for a clean no-op insert;
  update reports true once it proceeds.
- `remote` fields are null or empty when they were not resolved.
- `counts` always contains all eleven keys, with zero for unused counters.
  `local_files_scanned` counts supported `.md` and `.pdf` files. `sources_added`
  and `sources_synced` aggregate reported notebook results; unchanged sources
  are skipped, so a no-change update reports zero `sources_synced`.
  `orphans_reported` counts orphan entries in the report, including failed
  trash attempts; `orphans_trashed` counts successful trash operations.
- `notebooks` contains one entry per synchronized notebook. `role` is
  `project` or `documentation`; `title` is empty when not resolved. Notebook
  sync errors appear both in the notebook entry's `errors` and in top-level
  `errors`.
- `errors` entries have `code`, `message`, `path`, and `notebook_id`; `path` and
  `notebook_id` are null when not applicable.
- Diagnostics on stderr contain the command name, an error message, and, for
  authentication failures, the manual login instruction. Reports never include
  credentials, tokens, or cookies.

| Exit code | Meaning | Report status |
| --- | --- | --- |
| `0` | Success, including idempotent no-op and non-fatal warnings | `ok` |
| `1` | Usage, argument, project-name, or local input validation error | `error` for post-parse validation; argparse errors print stderr only |
| `2` | Remote layer precondition or remote state error: missing/partial layer, invalid mapping, duplicate remote entries, ambiguous notebook, missing or invalid insert target | `error` |
| `3` | Authentication, external tool, timeout, or unexpected failure that aborted the operation before completion | `error` |
| `4` | Partial completion: some files, sources, or notebooks failed while others succeeded | `partial` |

## Authentication and failure handling

Preflight runs before any remote write for all three commands. It checks that
`gwscli` and `nlm` are on `PATH`, that `gwscli` is authenticated, and that
`nlm` authentication is valid.

- The wrapper never starts a login flow and never attempts automatic
  re-authentication. On missing or expired credentials it stops before remote
  writes (or stops remaining work if auth fails mid-run), records an
  `auth_expired` error, and exits 3.
- When auth fails, tell the user to run the exact manual command in their own
  terminal:
  - NotebookLM: `nlm login`
  - Google Workspace: `gwscli auth login`
  Then ask them to rerun the wrapper command. Never run these commands for the
  user.
- Fatal errors stop before the next stage and produce an error report. Item
  errors during replication, orphan handling, or source work are collected and
  processing continues; the result is `partial` with exit 4. Always relay
  `errors`, `notebooks[].errors`, and warnings to the user rather than
  reporting success alone.
- Operations are staged, not transactional. A failed native Doc update may
  leave an intermediate document that the next update repairs by replacing the
  body again. `update` is safe to rerun after fixing an issue because changed
  files are updated in place and only stale or newly added sources are synced.
  A failed NotebookLM sync leaves the local hash map unchanged so the next
  update re-uploads and retries. `init` and `insert` are idempotent. After an
  ambiguous failure, inspect the report and remote state before retrying; the
  wrapper itself bounds retries with read-back checks.
- Do not fabricate IDs, titles, or results, and do not hide partial failures.

## Safety rules

- Never run `nlm login`, `gwscli auth login`, `nlm login switch`, or
  `nlm chat start`. Authentication belongs to the user in their own terminal.
- Never run `nlm source delete`, `nlm notebook delete`, or Drive permanent
  deletion. The wrapper never calls them. Dangling NotebookLM sources are
  removed manually in the NotebookLM GUI. Only `update --prune` trashes
  orphaned Drive files, and only on the user's explicit request; it never
  deletes NotebookLM sources or folders.
- Use `--prune` only when the user explicitly asks to trash orphaned Drive
  files. Use `--override` only when the user explicitly asks to repair or
  overwrite an existing layer. Without those flags, the commands preserve
  existing remote state where documented.
- Never create or rely on NotebookLM aliases. Pass notebook IDs only.
- Never store local paths, local file identifiers, Drive file IDs, or
  NotebookLM source IDs in the mapping file. The mapping file stores only
  schema version, project name, notebook IDs, and timestamp. The only
  persistent local state is `.nlm-llm-wiki/hashes.json`, which stores only
  schema version, project name, relative POSIX paths, SHA-256 digests, and a
  timestamp; it never stores Drive file IDs or NotebookLM source IDs. Treat
  report IDs and titles as private metadata and do not copy them into local
  project files.
- Local project memory is the source of truth. The wrapper writes only
  `.nlm-llm-wiki/hashes.json` under the project root; it never writes inside
  `memory-bank/` or `artifacts/`, never edits local `INDEX.md`, and generates
  no wiki pages, schema documents, logs, or other artifacts. Synchronization is
  one-way: remote files or folders are never pulled back, remote edits are not
  preserved, and empty remote folders are not deleted automatically. Before a
  wrapper command, the agent runs garbage validation and moves flagged files
  outside the project memory root; the wrapper itself never performs those
  moves.
- Never delete garbage files. Move them to the quarantine directory outside the
  project memory root so the user can inspect or restore them.
- Do not extend the layer with unlisted operations, notebooks unrelated to the
  project, custom topics, or generated content. If Drive or NotebookLM state
  is ambiguous (duplicate titles, multiple matching notebooks), stop and ask
  the user to resolve it rather than guessing.

## Maintainer notes

- Entry points are defined in `nlm-llm-wiki/pyproject.toml` and call
  `nlm_llm_wiki.cli:main_init`, `main_update`, and `main_insert`. Operation
  classes live under `src/nlm_llm_wiki/commands/`; domain models, naming,
  mapping validation, and errors live under `domain/`; local scanning is
  `local/scanner.py` and content-hash state is `local/hash_map.py`; Drive access
  and replication are under `remote/`; NotebookLM calls and source
  synchronization are under `notebooks/`, with missing-source adds in
  `notebooks/new_sources_adder.py`, stale-source sync in
  `notebooks/stale_sources_updater.py`, and staleness decisions in
  `notebooks/source_registry.py`; Markdown parsing and Doc writing are under
  `writing/`.
- The implementation uses `gwscli_wrapper.drive_ops.DriveOperations` and
  `gwscli_wrapper.drive_ops.DriveFile` directly. There is no separate
  `GwscliDriveAdapter` class; `remote/errors.py` translates `GwscliError` into
  layer errors (`AuthenticationError`, `RemoteStateError`, `ExternalToolError`).
  Native Doc body updates reuse `gwscli_wrapper.writing_docs.DocumentSession`.
- Neutral Markdown block dataclasses are currently defined in
  `writing/blocks.py` (`InlineRun`, `HeadingBlock`, `ParagraphBlock`,
  `ListBlock`, `TableBlock`, `CodeBlock`, `RuleBlock`). Moving them into
  `gwscli-wrapper` is tracked in `nlm-llm-wiki/TODO.md`.
- The package uses the Python standard library, `gwscli-wrapper` (which
  provides Pillow transitively), and `markdown-it-py==3.0.0` for Markdown
  parsing. Offline unit tests exist under `nlm-llm-wiki/tests/`.
