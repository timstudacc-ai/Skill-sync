# Artifact layer

Operating manual for the artifact store: intermediate work products kept as plain Markdown files
next to the code. Read this before writing, revising, or searching for an artifact.

## Contents

1. [What the layer is — and is not](#1-what-the-layer-is--and-is-not)
2. [Store layout](#2-store-layout)
3. [Filename contract](#3-filename-contract)
4. [Header contract](#4-header-contract)
5. [Choosing keywords](#5-choosing-keywords)
6. [Insertion workflow](#6-insertion-workflow)
7. [Retrieval workflow](#7-retrieval-workflow)
8. [Script reference](#8-script-reference)
9. [Do-not list](#9-do-not-list)

## 1. What the layer is — and is not

The artifact layer stores **evidence and intermediate work products**: a bug report with its
symptoms, an approved implementation plan, a captured library document, a note worth keeping but
not worth promoting to project truth.

- It **is** a git-versioned folder of Markdown files, read on demand.
- It **is not** project truth. Architecture, scope, and long-lived decisions belong in the
  long-term memory bank and `AGENTS.md`.
- It **is not** short-term memory. Active state and session continuity belong in Kilo's native
  memory.
- It **is independent**: nothing here reads or writes the native memory store. No pointer records,
  no shared keys. Deleting an artifact cannot corrupt memory, and clearing memory cannot lose an
  artifact.

Rule of thumb: if the user would want to re-read, quote, or attach the content, it is an artifact.
If it is one durable fact, it is memory. If it describes the system for all future sessions, it is
the memory bank.

## 2. Store layout

```
Artifacts/                  # or .agents/artifacts/ in new projects
├── bug-reports/
├── plans/
├── documents/
├── others/                 # notes
├── .staging/               # drafts, gitignored
│   └── .gitignore
└── INDEX.md                # generated, never edited
```

| `type` token | Folder | Holds |
| --- | --- | --- |
| `bug-report` | `bug-reports/` | Reproduced defects, symptoms, environment, workarounds |
| `plan` | `plans/` | Approved implementation plans, designs, task breakdowns |
| `document` | `documents/` | Captured library/API documentation, excerpts, reference snapshots |
| `note` | `others/` | Everything else worth keeping |

The store root is never guessed or hardcoded: every script takes `--memory-folder <path>`. The
mapping `note → others/` is intentional; folder names are not derived by pluralizing type tokens.

Only the four type folders are scanned. The store root, `.staging/`, and `INDEX.md` are invisible to
retrieval, so a draft cannot be returned as an artifact even if it is named like one.

## 3. Filename contract

```
YYYY-MM-DD-<slug>.md
```

Regex: `^(?P<date>\d{4}-\d{2}-\d{2})-(?P<slug>[a-z0-9][a-z0-9-]*)\.md$`

| Part | Rule |
| --- | --- |
| Date | `YYYY-MM-DD`, must parse as a real calendar date |
| Separator | exactly one `-` between date and slug |
| Slug | lowercase letters, digits, hyphens; starts alphanumeric; no trailing hyphen |
| Extension | `.md` |

The **filename is the source of truth** for both date and name; the display name is the slug with
hyphens replaced by spaces. The header does not repeat them, because a rename would leave the copy
stale and two sources of truth eventually disagree.

Files that do not match the grammar are ignored, never reported as errors: `INDEX.md`,
`.gitignore`, editor backups, stray drafts. Example:
`2026-12-20-feature-a-controller-integration.md` is displayed as
`feature a controller integration`, dated 2026-12-20.

## 4. Header contract

Every artifact begins with a two-key YAML header:

```yaml
---
type: plan
keywords: [nav2, controller, recovery, follow-path]
---
```

| Key | Required | Rule |
| --- | --- | --- |
| `type` | yes | One of `bug-report`, `plan`, `document`, `note`; must match the folder |
| `keywords` | yes | 1–8 lowercase strings, no commas inside an item |

- **No `name`, `date`, or `id`.** All three come from the filename.
- `type` exists only for integrity: a file moved into the wrong folder is reported as an error
  instead of being silently misfiled. It is the one redundant line, kept deliberately.
- **Unknown keys are an error.** A header with `status:`, `owner:`, or any other invented key is
  rejected rather than partially understood.
- Real YAML is parsed (`safe_load`) and emitted deterministically (`safe_dump`, flow-style keyword
  lists). A broken header drops that file from a query with a warning; it never fails the whole
  query.
- The header ends at the first line that is exactly `---` after line 0. A later `---` is a Markdown
  rule and stays in the body.

Artifacts do **not** carry a status field. Staleness is handled by deletion and re-saving, not by a
lifecycle field every reader would have to interpret.

## 5. Choosing keywords

Keywords are the retrieval contract. The list script filters on them and the filename slug is not
searched, so a file with wrong keywords is unreachable no matter how good its content is. Choose
2–5 words a future agent would actually type when looking for this file:

| Include | Why | Example |
| --- | --- | --- |
| The component | The user names the subsystem | `nav2`, `costmap`, `ekf` |
| The symptom or task | The user describes the failure or goal | `oscillation`, `inflation`, `tuning` |
| The tool or file | The user remembers the instrument | `rviz`, `controller_server`, `urdf` |
| The name's distinguishing words | The slug is not searched; copy the title's words into keywords | `feature`, `recovery` |

Avoid category words (`problem`, `issue`, `document`, `misc`): they match everything and therefore
narrow nothing. Prefer concrete nouns over verbs. Hyphenated compounds split into parts during
matching, so `follow-path` also matches `path`.

Bad: `[problems, improvements, general]`
Good: `[nav2, controller, oscillation, recovery, follow-path]`

## 6. Insertion workflow

Artifacts are written at defined events, not continuously: a bug is reproduced and its symptoms are
worth keeping; a plan is approved and should survive the session; a library document or API
reference is captured; a note accumulates enough value to outlive the task.

1. **Draft first.** Write the content to `<store>/.staging/<name>.md`. Drafts are gitignored and
   never scanned. A draft may carry its own header; the save script strips it.
2. **Get approval.** Show the user the draft and its intended type, name, and keywords. "Approved"
   means the user saw this content with this name — not merely that the task succeeded.
3. **Save.** The name must begin with the date, matching the user's own
   `--name "YYYY-MM-DD <exact name>"` convention:

   ```bash
   python3 scripts/prj_memory_save.py \
     --memory-folder /path/to/Artifacts \
     --type plan \
     --name "2026-12-20 Feature A controller integration" \
     --keywords "nav2 controller recovery follow-path" \
     --file /path/to/Artifacts/.staging/feature-a.md
   ```

4. **Automatic cleanup.** Saving from `.staging/` deletes the draft, keeps `.staging/.gitignore`,
   and regenerates `INDEX.md`.
5. **Conflicts.** An existing target is refused (`rc=3`) unless `--replace` is passed. A source file
   already inside a type folder is refused (`rc=3`): that is a re-ingest, not a save.

Revising an artifact means saving corrected content with `--replace`, or saving under a new date if
the old version is worth keeping as evidence.

## 7. Retrieval workflow

Retrieval is two steps: list candidate paths with `prj_memory_list.py`, then read the files that
look relevant. The script returns paths only — no scoring, no snippets, no ranking — so the
calling agent decides which candidates are worth opening.

Translate the user's sentence into flags before touching the store:

| User says | Flags |
| --- | --- |
| "the plan from last week" | `--type plan --date-range 2026-12-13:2026-12-20` |
| "the bug report about costmap inflation" | `--type bug-report --keywords "costmap inflation"` |
| "that doc about the NAV2 controller" | `--type document --keywords "nav2 controller"` |
| "the feature A integration work" | `--keywords "feature integration"` |
| "anything about recovery tuning" | `--keywords "recovery tuning"` |
| "what artifacts exist?" | no filters, optionally `--type TYPE` |

Filters combine with AND; every supplied flag narrows the candidate set:

| Filter | Semantics |
| --- | --- |
| `--type` | Scan only that type folder (`bug-report`, `plan`, `document`, `note`) |
| `--date-range` | Filename date within `START:END`, both bounds inclusive; `START:` or `:END` leaves one side open |
| `--keywords` | At least one request token overlaps the tokens of the header keywords (OR, case-insensitive) |

The keyword filter is a **hard filter**, not a ranking hint. Splitting `--keywords` on commas and
whitespace yields request tokens, and a file qualifies when at least one of them appears in its
header keywords; hyphenated compounds split into parts, so `follow-path` also matches `path`. A
query that returns nothing exits `2`; widen the range, drop `--keywords`, or use fewer specific
tokens. Malformed or misfiled headers are dropped with a warning on stderr and never fail the
whole query.

Output is absolute paths, one per line, sorted by filename date then store-relative path. Read the
candidates directly and answer from their content.

Exit codes: `0` at least one result, `1` usage error, `2` no matches.

## 8. Script reference

All scripts require `--memory-folder` and `python3` with PyYAML.

### Save

```
prj_memory_save.py --memory-folder PATH --type TYPE --name "YYYY-MM-DD Title"
                   --keywords "a b c" --file PATH|- [--replace]
```

Keywords split on commas and whitespace, are lowercased and deduplicated. The body must be non-empty
after stripping an optional header. Exit: `0` saved, `1` usage/bad draft, `3` conflict or source
inside the store.

### List

```
prj_memory_list.py --memory-folder PATH [--type TYPE] [--keywords "TEXT"]
                   [--date-range "START:END"]
```

All filters are optional; with none, every valid artifact in the four type folders is listed.
`--keywords` splits on commas and whitespace, lowercases, and keeps files whose header keywords
share at least one token with the request (OR). `--date-range` takes `START:END` in `YYYY-MM-DD`
with both bounds inclusive; `START:` and `:END` leave one side open. Output is one absolute path
per line, sorted by date then path. Exit: `0` matches, `1` usage/bad arguments, `2` no matches.

### Cleanup

```
prj_memory_cleanup.py --memory-folder PATH [--older-than 180d] [--type TYPE]
                      [--match "TEXT"] [--apply [--yes]] [--reindex]
```

See `artifact-cleanup.md` for the approval protocol. Cleanup is the only deletion mechanism; there
is no status field to hide an artifact instead.

## 9. Do-not list

- Do not hand-edit a header to add keys. Only `type` and `keywords` exist.
- Do not name a file outside the grammar, and do not create a fifth type folder.
- Do not put a status, owner, priority, or "related" field in an artifact.
- Do not save content the user has not approved as an artifact.
- Do not edit `INDEX.md`; it is regenerated.
- Do not hardcode the store root or read it from an environment variable; pass `--memory-folder`.
- Do not write an artifact into `.staging/` and stop there: a draft is not an artifact until saved.
