---
name: bug-report-skill
description: "Write, format, and store bug reports as project-memory artifacts. Use whenever the user reports a bug, defect, crash, regression, or unexpected behavior and wants it documented, logged, saved, or investigated; when they say 'write a bug report', 'log this bug', 'file this defect', or ask to capture reproduction steps, environment details, logs, or a workaround. Produces a structured plain-Markdown report and registers it in the artifact store's INDEX.md."
---

# Bug Report

A bug report is an artifact: evidence about a defect, stored as plain Markdown in the project's
artifact store. This skill defines the report structure and how the report is stored, indexed,
found, revised, and deleted.

## Before writing

1. **Check for an existing report.** Resolve the artifact store root and read `INDEX.md` (grep for
   the component, symptom, and error text; if grep finds nothing, read the whole file). If a
   report for the same defect already exists, update that file and its index entry instead of
   creating a duplicate.
2. **Collect evidence, do not invent it.** Ground the report in what you actually observed in the
   repository, logs, commands, or the user's message. Mark anything unknown as `Unknown` or an
   open question. Never fabricate versions, stack traces, or reproduction steps.
3. **Ask only for missing facts that matter.** If environment, reproduction steps, or actual vs
   expected behavior are missing and cannot be derived, ask the user. Otherwise proceed with what
   is known and list the gaps in Open questions.

## Report structure

Use this exact structure (omit a section only if it is genuinely not applicable):

```markdown
# <Short bug title>

## Summary
One or two sentences: what fails, where, and how it shows up.

## Environment
- Repository / commit / branch:
- OS / runtime / toolchain versions:
- Hardware or target (if relevant):
- Relevant config or launch command:

## Steps to reproduce
1. ...

## Expected behavior
What should happen.

## Actual behavior
What happens instead; include the exact error message or failure mode.

## Evidence
Logs, tracebacks, command output, or links to files. Prefer short relevant excerpts over full logs.

## Investigation notes
What you checked and ruled out; root-cause hypotheses with evidence. Label hypotheses as hypotheses.

## Workaround / attempted fixes
Any workaround the user can apply now, or fixes already tried and their results.

## Open questions / next steps
What remains unknown and what to check next.
```

## Storing the report

The artifact store uses plain Markdown files and one central index. Follow this contract:

1. **Store root:** use the project's existing `Artifacts/` if it has one, otherwise
   `.agents/artifacts/`.
2. **File location and name:** write the report to
   `<store>/bug-reports/YYYY-MM-DD-<slug>.md`, where the date is the creation or revision date and
   `<slug>` is a short lowercase hyphenated name. The file starts with its `# <Short bug title>`
   heading and has no frontmatter or metadata block.
3. **Index entry:** append exactly one line to `<store>/INDEX.md` immediately after writing the
   file:

   ```markdown
   - [YYYY-MM-DD <Short bug title>](bug-reports/YYYY-MM-DD-<slug>.md) — One-line summary naming the component, symptom, and trigger.
   ```

   If `INDEX.md` does not exist, create it with the `# Artifacts Index` heading first. Write the
   summary with the concrete words a future agent would search for (component, symptom, tool,
   error text) so keyword grep finds it.
4. **One entry per artifact:** keep the index entry and the file in sync. An artifact without an
   index entry is not discoverable.

## Finding a report

Read `INDEX.md` first; open report files only after an entry resolves:

1. Resolve the store root and read `INDEX.md`.
2. Grep it for concrete keywords from the request, for example:
   `grep -in "costmap\|inflation\|oscillation" Artifacts/INDEX.md`.
3. If grep returns nothing, read the entire `INDEX.md` — the entry may use different wording.
4. Resolve the report name and relative path from the matching entry, then open only that file.
5. If `INDEX.md` is missing, list the store folders as a fallback and tell the user the index is
   missing.

## Revising and deleting

- **Revise:** edit the report file in place and update its `INDEX.md` entry if the title, path, or
  summary changed. If the old version is worth keeping as evidence, save the new version under a
  new date and add a separate index entry.
- **Delete:** only on an explicit user request. Show the file path, get confirmation, then delete
  the file and remove its line from `INDEX.md`.
