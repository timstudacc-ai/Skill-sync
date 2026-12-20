---
name: code-documentation-writing
description: Write, review, and clean up code documentation in any programming language, including docstrings, JSDoc, Javadoc, Doxygen, rustdoc, XML doc comments, module and file headers, and inline comments. Use this skill whenever the user asks to document code, add or improve comments, write or fix docstrings, review or trim existing comments, remove stale or redundant comments, or make documentation consistent, even if they only say "document this", "add docs", "comment this file", "clean up the comments", or "make the docs match". Language-agnostic and applicable to C, C++, Python, JavaScript and TypeScript, Java, C#, Rust, Go, and others. Also use it before writing any new doc block, in any language, so the comment explains WHY instead of restating WHAT.
---

# Code Documentation Writing

One-sentence paradigm:

**A comment earns its place by explaining why this code exists in exactly this form, never by restating what the code visibly does.**

Assume the code is self-documenting first. Names, types, signatures, and control flow already carry the WHAT. The comment exists for the part a reader cannot recover from the code: the design decision, the constraint, the ownership rule, the external quirk, the reason the obvious alternative was rejected.

Apply this test before writing any comment: if deleting it loses no information the reader cannot get from the code, do not write it.

This skill is language-agnostic. The principles stay the same in every language; only the syntax adapts to the project's native documentation mechanism.

## Before you write

1. Read the entity and its call sites. Ownership, consumer, and execution-context claims must be verified, never guessed.
2. Decide who the reader is: a caller of the public API, a maintainer of this file, or a reviewer.
3. Decide whether a comment is needed at all. Trivial accessors, forwarding wrappers, and self-evident names need none.

## What to document and what to skip

Document:

- Module or file: purpose and what it owns, in one or two sentences.
- Public entity: the full caller contract.
- Private helper: only the intent that its name and call sites do not reveal.
- Type, constant, macro: semantic constraints not visible from the declaration, such as valid ranges, lifecycle order, or units.
- In-body: only the four WHY shapes in this guide.

Skip:

- Anything whose name and signature state the complete contract.
- Per-value comments on self-evident enum values. Keep them only where the name alone would mislead.
- Guard clauses, idempotence, call ordering, and assignments. The body already shows them.
- Narration of control flow: no comment above every `if`, loop, or assignment.

## Doc block anatomy

A doc block carries four concepts in a fixed order. Use only the ones that apply.

1. **Summary**: one sentence at intent level, stating purpose and contract.
2. **Parameters**: the role each value plays for this entity.
3. **Return**: the complete result contract, including how errors are signaled.
4. **Notes**: constraints, quirks, ownership, invariants.

Keep the order stable within a codebase, so a reader who learned it once can locate any field without scanning.

Use the mechanism native to the language and its toolchain. Native syntax is machine-readable, so generated reference documentation, editor hovers, and linters pick it up. Inventing a private comment format loses all three.

| Concept | C / C++ | JavaScript / TypeScript | Python | Rust | Java | C# |
|---|---|---|---|---|---|---|
| Module or file | `@file` | `@fileoverview` | module docstring | `//!` or `//!` module doc | `package-info` | file doc |
| Summary | `@brief` | first line | first line | first line | first sentence | `<summary>` |
| Parameter | `@param` | `@param` | `Args:` | `# Arguments` | `@param` | `<param>` |
| Return | `@return` | `@returns` | `Returns:` | `# Returns` | `@return` | `<returns>` |
| Notes | `@note` | `@remarks` | `Note:` | `# Notes` | `@note` | `<remarks>` |

The table is illustrative. If the project uses another tool or a house convention, follow the project.

## Placement

- Keep exactly one canonical block per entity. Two copies drift apart, and the reader cannot tell which is authoritative.
- Public entity: attach the block to the surface the consumer sees, such as a header, an interface, an exported signature, or the top of a module.
- Private entity: attach the block to its definition, because no consumer outside the file can see it.
- Put the block immediately above the entity, with no blank line between them, so every tool binds the documentation to the right symbol.
- If the language separates declaration and definition, document the declaration where the consumer reads it, and leave the definition without a duplicate block. Put an implementation note on the definition only when it carries a distinct fact.

## Writing the summary

State intent one level above the mechanism, compressed to the contract the caller must know.

**Example, an initialization routine:**

- Rejected (step enumeration): "Probe the device, hard reset it, initialize the component and register the status callback."
- Accepted (intent): "Initialize the module with statically provided credentials."

The accepted version keeps the design fact a caller cannot infer from the signature: the credentials are compile-time constants. The probe, reset, and register sequence is visible in the body, so it disappeared.

**Example, leanness:**

- Rejected: "Enqueue a message, dropping the oldest queued message when the queue is full so the newest data always wins."
- Accepted: "Enqueue a message, drop-oldest policy."

When a design decision inside the entity has a reason, put the reason in the block as bare prose, one line per decision:

- Rejected: "Set the reuse-address option plus the send and receive timeouts on the socket."
- Accepted:
  - "Set the options needed for the broker connection."
  - "Reuse-address is required so the client can reconnect without recreating the socket."
  - "Configure the timeout in milliseconds."

A step list goes stale on the first refactor and duplicates what the body already says. Do not write one.

## Parameters and return values

- Describe the role a parameter plays for this entity, at intent level. Do not restate its type, its name, or its mechanical layout.
- Add a parameter note only when the caller could otherwise misuse it: ownership transfer, permitted range, lifetime requirement, sentinel value, or a precondition.
- State the return contract completely: the normal result and every other outcome the caller must handle, including how failure is signaled.
- Record a quirk that inverts the normal contract, together with its cause. Example: "Returns the number of bytes sent, or -1 on error. The underlying driver never reports a full buffer as 0, so every non-positive return is an error."
- Omit nothing a correct caller must know, and add nothing the signature already says.

## Notes: constraints, quirks, ownership

The note field holds non-visible facts a maintainer would otherwise get wrong.

- **Execution context**: state reentrancy, thread-safety, and interrupt-context safety as a bare claim, such as "ISR-safe" or "not reentrant". The mechanism belongs in the code or a separate design note.
- **Ownership and consumers**: state who owns a resource and who may consume it. This is the highest-value WHY content, because it tells every future maintainer where a change is safe.
- **Deferral and lifetime**: state when initialization or teardown happens when it is deliberately not at the obvious point, such as "initializes on demand, not at boot".
- **External quirks**: document behavior of a driver, protocol, or library that cannot be changed and that callers must compensate for. Mechanism explanations survive here because the mechanism is outside the reader's reach.
- **Invariants**: state the condition that must remain true between calls, and what breaks if it does not.

State the claim, not the citation. Keep the constraint and drop its attribution: "mandatory" survives, "(framework requirement)" does not.

## In-body comments: the four WHY shapes

Write these shapes, and only these:

1. **Why this branch, and not the obvious alternative.** A flag is deliberately left set because clearing it would make a later recovery step consume a stale value.
2. **Who owns or consumes the data.** A policy row explains which component performs a teardown, so no handler is needed on that path.
3. **An external quirk at the call site.** A zero return means the configuration is wrong; or a polling yield is required because the driver is not interrupt-driven.
4. **Why a surprising choice is safe.** An error record supersedes stale data, so the queue is drained first and the consumer can only read the error.

Place the comment on the line above the code, keep it short, and use a trailing comment only for a very short note. Use the project's regular comment syntax, never a documentation block, because tools would extract the note as documentation for a symbol.

## File and module headers

- State the purpose and what the file owns in one or two sentences.
- Include a copyright and license notice only when the project requires it, in the mandated format.
- Do not list the file's contents; the declarations already do, and the list drifts.
- Do not record authors, creation dates, or change history. Version control holds them and stays accurate.
- Section banners are navigation, not documentation. Keep them consistent with the surrounding files; never use a banner where a real doc block is required.

## Editing existing documentation

- Follow the conventions already used in the file for tags, placement, and comment syntax.
- Update or delete a stale comment in the same change that touches the code. A stale comment is worse than none, because the reader trusts it.
- Remove commented-out code rather than keeping it as a record. Version control already stores the history.
- Fix a typo in a line you are already editing, but never let polish inflate a comment.
- When documentation and code disagree, trust the code and fix the documentation. If the code is wrong, report it instead of describing the intended behavior.
- Match the project's own style guide when one exists. Its syntax and tag rules win; the WHY principles here still apply.

## Applying the skill

- **Writing new documentation**: read the call sites first, then write blocks for the public surface and for private helpers whose intent is not obvious. Leave self-evident entities undocumented.
- **Reviewing documentation**: report findings as a table (file:line, problem, current text, suggested fix). Do not silently rewrite unless the user asked for edits.
- **Cleaning up**: delete WHAT narration and stale text, compress long blocks to the WHY, and collapse duplicate blocks to one canonical location.

## Review checklist

- Does every comment explain why the code exists in this form, rather than what it does?
- Is the summary at intent level, with no step enumeration?
- Does each parameter description give its role without restating its type or name?
- Is the return contract complete, including every error path and any contract-inverting quirk?
- Are ownership, consumer, and execution-context claims verified against the code?
- Is each doc block stored in exactly one place, with no duplicate in a declaration and a definition?
- Are self-evident names and trivial accessors left undocumented?
- Were stale comments updated or deleted with the code change?
- Is there any commented-out code left behind?
- Does the project's documentation tool bind every block to the correct symbol?
