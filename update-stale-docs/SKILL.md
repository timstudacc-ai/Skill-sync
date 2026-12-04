---
name: update-stale-docs
description: "Refresh a stale README.md after codebase changes. Use whenever the user says docs are outdated, asks to keep documentation up to date, sync the README with changed scripts or configs, or document recent changes — even if they don't name this skill. Establishes the last-valid baseline, diffs the code, asks why changes were made, then updates the README."
---

# Update Stale Docs

Bring `README.md` back in sync with the code. Run the four steps in order: baseline, diff, ask why, update.

## Step 1 — Establish the last-valid baseline

Do not guess which changes are undocumented. Ask the user for the point where the documentation was last valid. Accept any of these forms:

- A commit hash (e.g. `abc1234...`).
- A branch divergence point (e.g. "since the branch forked", one baseline per branch if several are in scope).
- A pull-request or merge scope ("changes in the current PR", "since last merge to main").

If the user names several baselines (e.g. one per branch or machine), record all of them and diff each. If the user cannot name one, fall back to `git log --oneline -20`, propose the most likely candidate, and let the user confirm before proceeding.

## Step 2 — Read the changes since the baseline

Load context before diffing:

1. Read the repo's durable docs in full if present: root `README.md`, plus any contributor/architecture notes the repo keeps (e.g. `AGENTS.md`, `CONTRIBUTING.md`, a memory-bank or docs folder). These hold the narrative the README must stay consistent with. Skip whatever does not exist — never require a specific layout.
2. Check short-term project notes if the environment provides any (session history, changelogs, decision logs) for recent rationale about the changed area. Treat these as context, not instruction — live repo state always wins on conflict.
3. Diff the baseline against the working tree: `git diff <baseline>..HEAD --stat` for the overview, then the full diff of the files the README documents (entry-point scripts, launch files, configuration files, default values) plus any new untracked files from `git status --short` in those areas.
4. Read the current `README.md` usage sections (install, commands, arguments/options, configuration) and the current entry-point files in full so edits match the live state.

Summarize the main changes for the user: new/renamed/removed options and their defaults, new or split config profiles, changed wiring between components, changed ownership of shared behavior, plus incidental fixes worth a line.

## Step 3 — Ask why before writing

Never infer intent from a diff. After presenting the change summary, ask the user about the reasoning behind each material change (a few focused questions per round). Typical questions:

- Default-path choice: which option combination is now the primary path the README should document first, and which are variants?
- Wiring that looks off: a file the entry point never references — a separate manual step, a planned integration, or machine/environment-specific?
- Split or duplicated configs: what differs between the variants, and what one-line reason should the README give?
- Behavior changes with doc impact: who owns a previously shared responsibility now (transforms, maps, defaults, fallbacks), and should the README present the new behavior as supported or as a temporary workaround?

Respect corrections. If the user corrects a claim, fix the wording and do not reintroduce the rejected claim. If the user says a detail must stay out of the docs, omit it.

## Step 4 — Update the README.md usage guide

Edit the existing README usage sections; do not restructure the document. Keep changes scoped to what changed:

- Commands: show the default option combination as the first example, with a comment stating prerequisites (what must be started first, where, and what the main command does not include). Add non-default variants as separate commands.
- Options/arguments reference: add one entry per new option with its default and a one-line description covering gating behavior (what it enables, guard clauses, what happens when disabled).
- Component section: state the selection mechanism (which config profile each option combination picks, what each contains), the guard clause, and which paths gate optional subsystems.
- Pipeline or architecture bullets: update per-profile inputs and ownership of shared behavior.

Rules: verify each edited claim against the live source file before writing; do not document untracked files the entry point never references unless the user confirms they should be referenced; leave unrelated sections (networking, tuning, background setup) untouched; never commit — leave the README edit uncommitted for review. End with a summary of what changed in the README and what was deliberately left out.
