---
name: handoff
description: Compact the current conversation into a structured handoff document for another agent to pick up.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

Write a concise handoff document that lets a fresh agent continue the work without rereading the conversation. Treat any user arguments as the next session's focus: prioritize the state, decisions, and next steps needed for that work instead of giving a general transcript summary.

Save the document as `handoff-YYYY-MM-DD-short-task.md` in the user's OS temporary directory: `$TMPDIR` when set, otherwise `/tmp`; use `%TEMP%` on Windows. Do not save it in the current workspace. Return the saved path to the user.

## Prepare the handoff

1. Identify the user's goal, the next session's focus, completed work, active work, decisions, constraints, and completion criteria.
2. Inspect only the artifacts and current state needed for an accurate handoff. Do not run builds, tests, or other verification solely to populate the document.
3. Reference specifications, plans, ADRs, issues, commits, diffs, generated files, and other durable artifacts by path or URL. Add a short note explaining each reference's relevance instead of copying its contents.
4. Redact API keys, tokens, passwords, private keys, secrets, and personally identifying information. Never dump environment variables or credential-bearing configuration into the handoff.
5. Record validation honestly. Distinguish passed, failed, and not-run checks; do not imply that work was verified when it was not.
6. Select suggested skills from skills known to be available or explicitly named by the user. Use their exact Skill tool names and explain why each is useful. Do not invent skill names.

## Required document structure

Use every section below exactly once and in the displayed order. Do not add, remove, rename, or reorder sections. Keep the fixed field labels within `Environment`, `Current state`, and `Scope`. Use `None` when a section or field is empty and `Unknown` when information is unavailable; never invent missing details.

```markdown
# Handoff: <short task title>

## Role
<Role the next agent should adopt; default to "Expert Assistant" when no specialization is needed.>

## Suggested skills
- `<skill-name>` — <Why the next agent should call the Skill tool for this skill.>

## Context
<Background, relevant system state, prior decisions, and user preferences. Include only facts needed to continue.>

## Environment
- OS: <Operating system and architecture, when known.>
- Working directory: <Current project or task directory.>
- Workspace root: <Workspace root, or None.>
- Repository and branch: <Repository path and current branch, or Not a repository.>
- Runtime and tools: <Relevant installed runtimes, frameworks, tools, and versions, when known.>
- Relevant processes and services: <Running processes, sessions, containers, ports, or services needed to resume; otherwise None.>

## Inputs
- <Path, URL, or concise description of source material> — <What it is and how it was supplied or used.>

## Current state
- Completed: <Work already finished.>
- In progress: <Work underway, including the exact resume point.>
- Validation: <Relevant checks and their results, or Not run.>
- Blockers: <Current blockers, or None.>

## Artifacts and references
- <Path or URL> — <Why the next agent needs it. Do not duplicate its contents.>

## Task
<One primary objective for the next session, tailored to the user's handoff arguments.>

## Steps
1. <First action from the current resume point.>
2. <Next action in dependency order.>

## Scope
- In-scope: <Work the next agent should perform.>
- Out-of-scope: <Work the next agent should not perform.>

## Constraints
- <Hard rule that must not be violated, including relevant user, project, safety, or compatibility constraints.>

## Acceptance criteria
- [ ] <Objective condition that confirms completion.>

## Fallback behavior
<ask_clarification | halt | assume_and_document> — <When to use this behavior and what to record.>

## Expected output
<Required deliverables, file locations, format, structure, style, and final user-facing response.>

## Open questions and risks
- <Unresolved question, uncertainty, or risk; otherwise None.>
```

## Field rules

- **Role:** Describe the expertise needed for the task without granting new permissions or overriding instructions.
- **Suggested skills:** Use `None` when no skill is relevant. List only skills that materially help the next session.
- **Context:** Capture decisions and rationale that are not already preserved elsewhere. Do not reproduce the transcript or private reasoning.
- **Environment:** Include only actionable environment facts. Never include secret environment variables or credentials.
- **Inputs:** Point to large inputs instead of embedding them. Quote short user-provided values only when the next agent cannot proceed without them.
- **Current state:** Make the resume point explicit. Under `Validation`, name the relevant commands and outcomes when known, or write `Not run`.
- **Artifacts and references:** Prefer durable paths and URLs over pasted code, diffs, plans, or document contents.
- **Task:** State a single actionable objective. If the user supplied several objectives, identify the immediate one and place later work in `Steps` or `Scope`.
- **Steps:** Start at the first unfinished action. Keep steps ordered, concrete, and limited to work required by the objective.
- **Scope:** Include explicit exclusions when they prevent accidental expansion of the task; otherwise use `None` for out-of-scope work only when genuinely unrestricted.
- **Constraints:** Preserve hard requirements verbatim when exact wording matters. Do not manufacture constraints from guesses.
- **Acceptance criteria:** Use observable, checkable conditions. Do not list a check as passed merely because it appears here.
- **Fallback behavior:** Choose exactly one primary behavior. Use `halt` for unsafe or unauthorized actions, `ask_clarification` when only the user can resolve a material ambiguity, and `assume_and_document` only for safe, reversible assumptions.
- **Expected output:** Describe both the required artifact and any response the next agent should give the user.
- **Open questions and risks:** Record uncertainty without turning it into a fabricated decision.

Keep the handoff brief enough to scan quickly while preserving every required field. Do not include hidden reasoning, sensitive data, or duplicated artifact contents.