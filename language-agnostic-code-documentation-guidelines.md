# Language-Agnostic Code Documentation Guidelines

Guidance for in-code documentation: doc blocks on public and private entities, file and module headers, and in-body comments. Every rule here is stated in terms of intent and reader need, so it applies to any programming language and any documentation tool. Concrete syntax appears only as an illustration of a mechanism, never as a requirement.

The guidelines were consolidated from the repository's code-documentation material and stripped of C and Doxygen specifics. The source mapping is listed at the end.

## 1. The core principle: document WHY, not WHAT

A comment earns its place by explaining why this code exists in exactly this form. It never earns its place by restating what the code visibly does.

- Assume the code is self-documenting first. Names, types, signatures, and control flow already carry the WHAT.
- The reader can see every step, guard clause, and assignment by reading the body. A comment that repeats them goes stale the moment the implementation changes, while the code stays correct.
- Apply one test before writing either a doc block or an inline comment: if deleting the comment loses no information the reader cannot recover from the code, delete the comment.
- The remaining information is the WHY: the design decision, the constraint, the ownership rule, the external quirk, the reason the obvious alternative was rejected.

This single rule drives every section that follows.

## 2. Documentation levels and placement

Treat four levels, each with its own job:

| Level | What it covers | What it must state |
|---|---|---|
| Module or file header | the whole file or module | its purpose and what it owns |
| Public entity doc block | exported function, type, constant, macro | the contract a caller needs |
| Private entity doc block | file-local helper | intent that is not obvious from its name and callers |
| In-body comment | a single line or branch | a non-visible reason for that line |

Placement rules that generalize across languages:

- Attach the doc block to the canonical surface the consumer sees. When a language separates declaration from definition (a header, an interface, an exported signature), the public doc block lives there. Otherwise it lives on the single definition.
- A private entity gets its block at the definition, because no consumer outside the file can see it.
- Keep exactly one copy of each doc block. Duplicating the same block in a declaration and a definition creates two versions that drift apart, and the reader cannot tell which one is authoritative.
- Put the block immediately above the entity it describes, with no blank line between them, so every extraction tool binds the documentation to the right symbol.
- Use the documentation convention native to the language and its toolchain. Native conventions are machine-readable, so generated reference documentation, editor hovers, and linters all pick them up. Inventing a private comment format loses all three benefits.

## 3. Doc block structure, in language-neutral terms

A doc block carries an ordered set of concepts. Use only the ones that apply.

1. **Summary**: one sentence at intent level, stating the purpose and contract.
2. **Parameters**: the role each value plays for this entity.
3. **Return**: the contract of the result, including how errors are signaled.
4. **Notes**: constraints, quirks, ownership, and other non-visible facts.

Keep the order fixed within a codebase. A reader who learns the order once can locate any field without scanning.

The mechanisms below are examples of the same four concepts. Use whichever the project's language provides, and use its tags only.

| Concept | C / C++ (Doxygen) | JavaScript / TypeScript (JSDoc) | Python (docstring) | Rust (rustdoc) | Java (Javadoc) | C# (XML) |
|---|---|---|---|---|---|---|
| Module or file | `@file` | `@fileoverview` | module docstring | `//!` crate or module doc | `package-info` | leading file doc |
| Summary | `@brief` | first line | first line | first line | first sentence | `<summary>` |
| Parameter | `@param` | `@param` | `Args:` section | `# Arguments` | `@param` | `<param>` |
| Return | `@return` | `@returns` | `Returns:` section | `# Returns` | `@return` | `<returns>` |
| Notes | `@note` | `@remarks` | `Note:` section | `# Notes` | `@note` | `<remarks>` |

If the language or project has no documentation tool, use a block comment directly above the entity and keep the same four-part order inside it.

## 4. Writing the summary line

The summary states intent one level above the mechanism. Compress it to the contract the caller must know, and drop the internal steps.

- Rejected: "Probe the device, hard reset it, initialize the component and register the status callback."
- Accepted: "Initialize the module with statically provided credentials."

The accepted version keeps the design fact (the credentials are compile-time constants, not runtime input) because a caller cannot see that from the signature. The probe, reset, and register sequence is visible in the body, and it disappeared.

Keep a summary lean. When a design decision inside the entity has a reason, put the reason in the block as bare prose, one line per decision:

- Rejected: "Set the reuse-address option plus the send and receive timeouts on the socket."
- Accepted:
  - "Set the options needed for the broker connection."
  - "Reuse-address is required so the client can reconnect without recreating the socket."
  - "Configure the timeout in milliseconds."

Do not enumerate the body. A step list duplicates the implementation and misleads the reader after the first refactor.

## 5. Parameters and return values

- Document the role a parameter plays for this entity, at intent level. Do not restate its type, its name, or its mechanical layout, because the signature already shows those.
- Add a parameter note only when the caller could otherwise misuse it: ownership transfer, a permitted range, a lifetime requirement, a sentinel value, or a state that must hold before the call.
- State the return contract completely. Name the normal result and every other outcome the caller must handle, including how failure is signaled.
- Record a quirk that inverts the normal contract, together with its cause. Example: "Returns the number of bytes sent, or -1 on error. The underlying driver never reports a full buffer as 0, so every non-positive return is an error."
- Omit nothing that a correct caller must know, and add nothing that the signature already says.

## 6. Notes: constraints, quirks, and ownership

The note field holds the non-visible facts a maintainer would otherwise get wrong.

- **Execution-context safety.** State reentrancy, thread-safety, and interrupt-context safety as a bare claim: "ISR-safe", "not ISR-safe", "not reentrant". The mechanism belongs in the code or in a separate design note.
- **Ownership and consumers.** This is the highest-value WHY content. State who owns a resource and who is allowed to consume it: "the event flag is set on initialization and is only consumed by the sensor state machine". It tells every future maintainer where a change is safe.
- **Deferral and lifetime decisions.** State when initialization or teardown happens when it is deliberately not at the obvious point: "initializes the peripheral on demand, not at boot".
- **External quirks.** Document behavior of a driver, protocol, or library that cannot be changed and that callers must compensate for. Mechanism explanations survive here precisely because the mechanism is outside the reader's reach.
- **Invariants.** State the condition that must remain true between calls, and what breaks if it does not.

State the claim, not the citation. Keep the constraint and drop its attribution: "mandatory" survives, "(framework requirement)" does not.

## 7. What stays undocumented

Do not document what the name or the body already states.

- Self-evident names and values: skip the comment. A per-value comment on an enum whose names are self-explanatory adds noise. Keep per-value comments where the name alone would mislead, such as a lifecycle distinction that the tag names do not convey.
- Guard clauses, idempotence, call ordering, and assignments: if the body shows them, the comment only duplicates them.
- Trivial accessors, forwarding wrappers, and one-line getters: the signature is the documentation.
- Do not narrate control flow inside a body. No comment above every `if`, every loop, or every assignment.

When code changes, update or delete the affected comment in the same change. A stale comment is worse than no comment, because a reader trusts it.

Remove commented-out code rather than keeping it as a record. Version control already stores the history, and disabled code rots without tests.

## 8. In-body comments: the four WHY shapes

The surviving in-body comments in a mature codebase fall into four shapes. Write these, and only these:

1. **Why this branch, and not the obvious alternative.** Example: a flag is deliberately left set because clearing it would make a later recovery step consume a stale value.
2. **Who owns or consumes the data.** Example: a policy row explains which component performs a teardown, so no handler is needed on that path.
3. **An external quirk at the call site.** Example: a zero return here means the configuration is wrong rather than that no data was read; or a polling yield is required because the driver is not interrupt-driven.
4. **Why a surprising choice is safe.** Example: an error record supersedes stale data, so the queue is drained first and the consumer can only read the error.

Keep each comment short, place it on the line above the code, and use a trailing comment only for a very short note. Match the project's comment syntax, and do not use a documentation block for an in-body note, because tools would then extract the note as documentation for a symbol.

## 9. File and module headers

- State the purpose of the file or module in one or two sentences, and what it owns.
- Include a copyright and license notice only when the project requires it. Keep it in the format the project mandates.
- Do not list the file's contents. The declarations below already do that, and the list drifts with every edit.
- Do not record author names, creation dates, or change history. Version control holds that information and it stays accurate.
- Section banners and separators, when a project uses them, are formatting for navigation, not documentation. Keep them consistent with the surrounding files, and never use a banner where a real doc block is required.

## 10. Coverage: which entities get a doc block

Write a doc block for:

- every exported or public entity whose contract is not fully visible from its signature;
- every file or module;
- every private helper whose intent is not obvious from its name and call sites;
- every type whose semantic constraints are not visible from its fields, such as valid ranges, lifecycle order, or unit conventions;
- any macro, constant, or configuration value whose meaning or permitted values are not self-evident.

Skip the doc block for trivial accessors, forwarding wrappers, and entities whose name and type state the complete contract.

## 11. Verify before you write

Ownership and consumer claims must be confirmed, never guessed.

- Read the call sites before documenting what calls an entity, and read the consumers before documenting who owns a result.
- Confirm thread-safety and execution-context claims against the implementation and its documentation, not against the function's name.
- Do not invent a behavior, a contract, a range, or an error case to fill a gap. If a fact cannot be established, document the weaker fact that is true, or leave it out.
- When documentation and code disagree, trust the code and fix the documentation. If the code is wrong, report it rather than describing the intended behavior.

## 12. Meaning over polish

- Fix a typo in a line you are already editing, but never let polish inflate a comment.
- The review question is always "does this carry the WHY, leanly", not "is this well written".
- Prefer a plain, short sentence over a polished paragraph. A shorter comment that states the constraint is more valuable than a longer one that reads well.

## 13. Review checklist

- Does every comment explain why the code exists in this form, rather than what it does?
- Is the summary at intent level, with no step enumeration?
- Does each documented parameter describe its role, without restating its type or name?
- Is the return contract complete, including every error path and any quirk that inverts it?
- Are thread-safety, ownership, and consumer claims verified against the code?
- Is each doc block stored in exactly one place, with no duplicate in a declaration and a definition?
- Are obvious names and trivial accessors left undocumented?
- Were stale comments updated or deleted alongside the code change?
- Is there any commented-out code left behind?
- Does the project's documentation tool extract every doc block and bind it to the correct symbol?

## Source mapping

The rules above were consolidated from the following repository material. Language-specific syntax was generalized; the WHY-oriented principles were kept intact.

| Source | Used for |
|---|---|
| `code-documentation-style/SKILL.md` | the WHY principle, summary-at-intent, leanness, ownership notes, the four in-body WHY shapes, what stays undocumented, verify-before-writing |
| `code-style-embedded/SKILL.md` | module and file headers, banner and section conventions, comment syntax placement |
| `c-coding-rules.md` (sections 3 and 4) | file-purpose headers, documentation-versus-comment separation, why-not-what inline comments |
| `other_markdowns/c_coding_Style.md` | short doc blocks, no in-function narration, self-documenting default |
| `GLOBAL.md` and `AGENT.md` | comment length discipline, documentation over narration |
