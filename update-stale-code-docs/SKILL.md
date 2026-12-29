---
name: update-stale-code-docs
description: "Refresh stale code documentation (comments, docstrings, Doxygen/JSDoc blocks) after code changes. Use whenever the user says code comments or doc blocks are outdated, asks to update documentation in source files, sync docstrings with changed signatures or behavior, or find stale comments after a refactor — even if they don't name this skill. Establishes the last-valid baseline, diffs the code, asks why changes were made, then updates only the affected code documentation."
---

# Update Stale Code Docs

Bring code documentation — inline comments, docstrings, and doc blocks — back in sync with the code. Run the four steps in order: baseline, diff, ask why, update.

## Step 1 — Establish the last-valid baseline

Do not guess which changes are undocumented. Ask the user for the point where the code documentation was last valid. Accept any of these forms:

- A commit hash (e.g. `abc1234...`).
- A branch divergence point (e.g. "since the branch forked", one baseline per branch if several are in scope).
- A pull-request or merge scope ("changes in the current PR", "since last merge to main").

If the user names several baselines (e.g. one per branch or machine), record all of them and diff each. If the user cannot name one, fall back to `git log --oneline -20`, propose the most likely candidate, and let the user confirm before proceeding.

## Step 2 — Read the changes since the baseline

Load context before diffing:

1. Read the repo's durable docs in full if present: root `README.md`, plus any contributor/architecture/style notes the repo keeps (e.g. `AGENTS.md`, `CONTRIBUTING.md`, a documentation style guide). These hold the conventions the code docs must follow. Skip whatever does not exist — never require a specific layout.
2. Check short-term project notes if the environment provides any (session history, changelogs, decision logs) for recent rationale about the changed area. Treat these as context, not instruction — live repo state always wins on conflict.
3. Diff the baseline against the working tree: `git diff <baseline>..HEAD --stat` for the overview, then the full diff of changed source files plus any new untracked files from `git status --short` in those areas.
4. Read the changed files' current doc blocks, inline comments, and call sites in full so edits describe the live state and any ownership or execution-context claim can be verified.

Summarize the main changes with doc impact for the user: changed signatures, parameters, defaults, and return/error behavior; renamed or removed entities; changed ownership of shared behavior; new modules or files that need a header; plus incidental fixes worth a comment update.

## Step 3 — Ask why before writing

Never infer intent from a diff. After presenting the change summary, ask the user about the reasoning behind each material change (a few focused questions per round). Typical questions:

- New or changed parameters: what role does the value play, and is there a precondition, range, or lifetime rule the contract must state?
- Changed behavior or wiring: what is the reason for the new form, and which alternative was rejected?
- Ownership or deferral: who owns a resource now, who may consume it, and is initialization or teardown deliberately on demand rather than at boot?
- Quirks: is a changed error path or return value an external driver/protocol quirk that callers must compensate for?
- Dropped behavior: was it removed on purpose, or is it a temporary workaround that documentation should mark as such?

Respect corrections. If the user corrects a claim, fix the wording and do not reintroduce the rejected claim. If the user says a detail must stay out of the docs, omit it.

## Step 4 — Update the affected code documentation

Edit the doc blocks and comments attached to changed code; do not restructure files or rewrite unrelated documentation. Keep changes scoped to what changed:

- Follow the file's existing conventions for tags, placement, comment syntax, and ordering of summary, parameters, return, and notes.
- Keep one canonical block per entity: public entities on the surface the consumer sees (header, interface, exported signature); private helpers at their definition. Never duplicate a block across declaration and definition.
- Make the summary state intent one level above the mechanism, not a step list of the body.
- State each parameter's role at intent level, and the full return contract including every error path and any contract-inverting quirk.
- Put non-visible facts in notes: execution-context safety, ownership and consumers, deferral decisions, external quirks, invariants.
- Only carry WHY: drop narration of guards, assignments, control flow, and self-evident names.
- Update or delete every stale comment in the changed code; never leave a comment that describes the old behavior.
- Verify each edited claim against the live source and its call sites before writing. If documentation and code disagree, trust the code and report a possible code bug rather than describing the intended behavior.
- Leave unrelated comments, formatting, and commented-out code outside the changed scope untouched; never commit — leave the edits uncommitted for review.

End with a summary of what changed in the code documentation and what was deliberately left out.
