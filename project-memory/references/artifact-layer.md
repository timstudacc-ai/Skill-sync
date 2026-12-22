# Artifact layer

Operating manual for the artifact store: intermediate work products kept as plain Markdown files
next to the code. Read this before writing, revising, finding, or deleting an artifact.

## What the layer is — and is not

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

## Store layout

```
Artifacts/                  # or .agents/artifacts/ in new projects
├── INDEX.md                # the single discovery entry point
├── plans/
├── bug-reports/
├── documents/
└── others/                 # notes
```

Folders are for human navigation only. An artifact is discoverable because it is listed in
`INDEX.md`.

Resolve the store root before reading or writing: use the project's existing `Artifacts/` if it
has one, otherwise `.agents/artifacts/`.

## INDEX.md contract

`INDEX.md` is the single discovery entry point, maintained as plain Markdown. Every artifact gets
exactly one line, appended when the artifact is created:

```markdown
# Artifacts Index

- [2026-12-20 Feature A controller integration](plans/2026-12-20-feature-a-controller-integration.md) — Implementation plan for integrating the feature A controller into the nav2 pipeline; covers costmap, controller_server, and recovery behaviors.
- [2026-12-18 Costmap inflation oscillation](bug-reports/2026-12-18-costmap-inflation-oscillation.md) — Bug report: hexapod oscillates near inflated obstacles; symptoms, environment, reproduction steps, and workaround.
```

Rules:

- Link text is the artifact name; the target is the path **relative to the store root**; the text
  after the em dash is a one-line summary.
- Write the summary with the concrete words a future agent would search for: component names,
  symptoms, tools, file names, and the task or goal.
- Append new entries without rewriting unrelated lines.
- If `INDEX.md` does not exist, create it with the `# Artifacts Index` heading first.
- When an artifact is renamed, moved, or its summary changes, update its entry. When an artifact
  is deleted, remove its entry.

## Artifact file contract

- Plain Markdown, one artifact per file, starting with a single `# <Title>` heading.
- Filename: `YYYY-MM-DD-<slug>.md`, where the date is the creation or revision date and `<slug>`
  is a short lowercase hyphenated name (`2026-12-22-nav2-recovery-tuning.md`).
- The file body carries the content. Each artifact type's producer defines the body structure;
  the artifact layer governs where the file lives and how it is indexed.

## Writing an artifact

1. Resolve the store root and choose the destination folder and filename.
2. Write the plain Markdown file, starting with its `# <Title>` heading.
3. Append the artifact's `INDEX.md` entry immediately, in the same operation.
4. If the producer workflow requires approval before saving (for example, a plan awaiting
   "Proceed"), get that approval first, then write the file and index entry together.

Revising an artifact means editing the file in place and updating its `INDEX.md` entry if the
name, location, or summary changed. If the old version is worth keeping as evidence, save the new
version under a new date and add a separate index entry.

## Finding an artifact

`INDEX.md` is read first; artifact files are opened only after their entry resolves. This keeps
retrieval cheap and avoids loading unrelated files.

1. Resolve the store root and read `INDEX.md`.
2. Grep `INDEX.md` for concrete keywords from the request — component names, symptoms, tools, and
   synonyms:

   ```bash
   grep -in "costmap\|inflation\|oscillation" Artifacts/INDEX.md
   ```

3. If grep returns matches, use those entries. If grep returns nothing, read the **entire**
   `INDEX.md` — the entry may describe the artifact with different wording.
4. Resolve the artifact name and location from the matching entry, then open only that file.
5. If `INDEX.md` is missing, fall back to listing the store folders, tell the user the index is
   missing, and use the result only as a last resort.

Do not scan all artifact folders or open candidate files speculatively before checking the index.

## Deleting and cleanup

Deletion happens only on an explicit user request ("clean up old artifacts", "delete that bug
report"), never as a side effect of saving, retrieving, or finishing a task.

1. Identify the artifact through `INDEX.md`.
2. Show the user the file path and ask for confirmation before deleting.
3. Delete the file and remove its line from `INDEX.md`.
4. If the file was moved or removed outside the agent, remove the stale `INDEX.md` entry too.

An artifact stays until the user decides it should go.

## Rules

- Keep one `INDEX.md` line per artifact.
- Keep the artifact content in the file body; the index entry holds only name, relative location,
  and a one-line summary.
- Append new lines without rewriting unrelated lines of `INDEX.md`.
- Read `INDEX.md` before opening artifact files, unless the index is missing.
- Confirm with the user before deleting an artifact.
