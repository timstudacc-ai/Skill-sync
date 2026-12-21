---
name: debug-logging
description: Add, review, and fix diagnostic logging in any programming language - Python logging and loguru, JavaScript and TypeScript console/pino/winston, Java SLF4J and JUL, C and C++ printf and LOG macros, Go log/slog, Rust log and tracing. Use this skill whenever the user asks to add log statements, add debug prints, instrument a function, trace a value, improve or reduce logging, make logs useful, or diagnose why something fails at runtime and needs visibility into it - even if they never say "logging" or "logs". Language-agnostic: always inspects the project's existing logging stack and level scheme before writing a single line, and never introduces a second logging mechanism beside an existing one.
---

# Debug Logging

The paradigm:

**A log line earns its place when it records a runtime fact that the reader cannot recover from the code, the types, or a stack trace - and when that fact is still worth emitting in a release build.**

Two questions decide every line: does it help reconstruct a runtime state, and at which level does it live. Everything below serves those two questions.

## Step 1: Analyze the existing logging capability

Do not write a log line before you know how this codebase logs. A line written with the wrong mechanism gets deleted in review, a second logger splits the output into two streams that cannot be read together, and a raw print statement in a project with a logger bypasses level filtering entirely.

Investigate in this order:

1. **Mechanism** - find the logger import, the log macro, or the logging calls. Read one existing call site and copy its shape.
2. **Levels** - does the mechanism expose debug, info, warn, error? Where is the active level configured: config file, environment variable, build define, or nothing?
3. **Build control** - is there a compile-time switch (`DEBUG`, `NDEBUG`, `LOG_LEVEL`, a release flag) that removes logging from the binary?
4. **Format** - are the surrounding lines structured (key=value, JSON) or prose? The answer decides Step 3.
5. **Sink and cost** - console, file, ring buffer, network. Anything invoked from an interrupt handler or a hot loop changes how expensive a line may be.
6. **Sensitive data** - note what the existing lines already log, so you match the project's redaction habits and can flag real leaks.

Then choose the write strategy from what exists:

| Capability found | What to write |
|---|---|
| Distinct levels, filtering configured | All diagnostic lines at debug. Errors at error, degraded-but-recovered at warn. Info stays for production lifecycle facts. |
| Distinct levels, no filtering configured | Use the levels anyway. Proposing filtering is a separate change that needs approval. |
| Single level only | Write every line at that level. Report that the log cannot be quietened without a rebuild or code change. |
| Compile-time switch only | Wrap diagnostics in the switch. Keep the runtime level concept out of it. |
| No logging at all | Stop. Report the absence and propose the smallest fitting option for the language. Implement only after approval. |

Never add a logging library, wrapper, or shim beside an existing logger. Two sinks interleave, two format rules contradict each other, and there is no single place to change the level. If the existing mechanism is genuinely inadequate, that is a separate decision the user makes explicitly.

If the project logs at a single level and cannot be disabled in release, say so plainly: diagnostics written there ship to production and cost the same as an error log.

## Step 2: Decide what deserves a line

The placement rule is **boundaries, state changes, failures**. Each of these is a point where the code's internal state stops being reconstructable from the source alone.

- **Boundary** - data entering or leaving the component: network request and response, file read and write, queue put and get, hardware transaction, RPC, database call. Log the identifying keys and the outcome, not the payload.
- **State change** - state machine transition, mode switch, connection up or down, config reload, task or thread start and stop. Log the transition, not the code that performed it.
- **Failure** - caught exception, retry, fallback, timeout, rejected input, protocol mismatch. Level follows the consequence, not the emotion.
- **Decision input** - the value a branch acts on, when that value cannot be seen from the branch itself. This one is narrow: the code usually shows its own inputs.

What does not earn a line:

- Function entry and exit as a habit. At a boundary function the entry or exit is itself the boundary event, which is different.
- Every iteration of a loop. Log the aggregate, or the first and last item.
- Anything the exception message or stack trace already states.
- Compile-time constants and values always visible at the call site.
- The shape of the control flow. "Entering function", "loop done" - these restate the code.

The size test: a maintainer reading the log of a failing run should be able to reconstruct the path taken. Coverage of every branch is not the goal; the goal is enough facts to explain the outcome.

## Step 3: Write the line

Message order: the subject first, then the values that explain the outcome.

- **Match the environment.** If neighboring lines are prose, write prose in the same tense and phrasing. If they are key=value or JSON, use the same field names and a stable key order. Imposing key=value on a prose codebase, or prose files on a structured one, makes grep unreliable - and grep is the primary consumer of a log.
- **Identifiers.** Include the ids needed to join a line to a user report, request, device, session, or order. Without them the line is anecdote.
- **Units.** Put the unit in the key or the message (`timeout_ms`, `bytes`, `retry=3 of 5`). A bare `1500` is unreadable six months later.
- **Formatting.** Use the framework's parameterized form, not string concatenation. Concatenation evaluates and allocates even when the level is disabled, and it removes the framework's ability to escape or redact.
- **Cost.** In a hot path or an interrupt handler, guard the line with the level check or the project's macro so arguments are not evaluated when logging is off. Report the cost constraint when it applies.
- **One event, one line.** A path that emits five lines per request is a tracer, not logging. If the project has a tracer, use it for that.

## Step 4: Assign levels consistently

Use these meanings in every language, so a level means the same thing across a polyglot workspace:

- **error** - the operation failed and the caller or user is affected. Actionable by someone.
- **warn** - degraded but recovered, or a condition that will fail later. Worth noticing, not worth waking anyone.
- **info** - lifecycle facts that matter in production: service started, config loaded, mode switched. Rare by design.
- **debug** - what a maintainer needs to diagnose without a debugger. Off in production by default.
- **trace** - per-item detail inside a loop. Use only if the project already has it.

Diagnostics added by this skill are **debug** by default. Promote to info only when a production operator genuinely needs the fact. Promote to warn only when someone must act on it. A diagnostic line written at error level trains readers to ignore errors.

## Step 5: Never log sensitive data

Hard rule: these values do not appear in a log, at any level, in any build - passwords, API keys, tokens, session ids, private keys, full authorization headers, request or response bodies of auth endpoints, personal names, emails, phone numbers, addresses, and device identifiers that map to a person.

Write instead:

- Presence or absence - `has_token=true`, `credentials=present`.
- A non-reversible derivation - a hash prefix, or the last four characters when that is enough to disambiguate.
- A stable internal id that cannot be joined back to a person within the log retention window.

Use the project's existing redaction helper if one exists; do not write a second one. When editing a file that already leaks, flag those existing statements in the report. Do not silently rewrite unrelated calls, and do not quietly remove the leak on a line the user did not ask about.

## Step 6: Permanent logging only

Every line this skill adds stays in the codebase. That constraint decides what is allowed to be written:

- The line must be defensible in a release build. If it only matters for today's bug, it is a breakpoint, not a log line.
- Gate it by level so it can be turned off. Never add a marker comment telling someone to remove it later, and never maintain commented-out log lines.
- If a diagnostic is too expensive or too specific to keep, do not add it silently. Report it and propose the level or flag under which it could live, so the user decides.
- Do not instrument and then discard. A diagnostic that proved useful once is likely to be needed again, and the next person will not know it ever existed.

## Step 7: Verify before reporting

- Does the code build with logging disabled - the macro, the level constant, the release flag? A line that breaks the no-op build will be found by CI, not by the author.
- Does the output reach the intended sink, and is it filtered at the level chosen? A debug line inside a logger pinned to info is invisible and therefore pointless.
- Are placeholders and argument counts correct, and in the order the framework expects? Mismatched placeholders are the most common cause of logging-induced crashes.
- Is the line actually reachable on the path it claims to describe, including the early-return guards above it?
- Does any argument or format string contain a secret from Step 5?
- Will the message still be true after the surrounding code changes? Prefer facts over descriptions of the code that emits them.

## Applying the skill

- **Adding logging** - Step 1, then place per Step 2, write per Steps 3-5, verify per Step 7. Edit directly; do not ask for approval for each line.
- **Diagnosing a runtime problem** - identify the runtime facts that are missing, then add them as permanent, level-gated diagnostics at the boundaries and decision points of the suspect path. Tell the user which lines to read. Do not add temporary prints, and do not leave them behind if you did.
- **Reviewing logging** - report as a table of file:line, problem, and suggested fix. Check level, placement, secrecy, cost, and format. Do not rewrite unless asked.
- **Reducing noise** - raise diagnostics that were written at error or info, remove lines that restate control flow, and remove per-iteration lines or fold them into an aggregate.

## Common pitfalls

| Pitfall | Why it hurts |
|---|---|
| Diagnostics written at error level | Readers stop trusting error logs; real failures disappear into noise. |
| A new logger beside the existing one | Two sinks and two formats, and no single place to control the level. |
| Logging the payload instead of identifiers | Large output, secrets leak, and the line is unreadable. |
| Placeholder and argument count mismatch | Crashes at runtime, usually only on the error path where it matters most. |
| Logging inside a retry loop without a cap | A failing dependency floods the log and buries the original cause. |
| String concatenation instead of lazy formatting | Cost paid even when the level is off, and redaction hooks bypassed. |
| Logging in an interrupt handler or hot loop | Latency spike or missed deadline in exactly the moment being investigated. |
| `console.log` or `printf` next to a real logger | Bypasses level filtering and the project's format. |
| "An error occurred" with no identifying data | Unactionable; the log proves only that someone wrote a log line. |
| Duplicating the exception the framework already prints | Doubles output and hides the original traceback. |
| Level name drift (`verbose` vs `debug` vs `trace`) | Cross-service log queries silently miss lines. |
| Logging before the failure is handled | The log claims success on a path that then throws or rolls back. |

## Language examples

Read `references/language-examples.md` when you need the concrete mechanism for Python, JavaScript or TypeScript, Java, C, C++, Go, or Rust, or when the project has no logging at all and you must propose the smallest option. The reference shows detection first, then a level-gated line, then the no-logging fallback for each language.

## Review checklist

- Was the existing logging mechanism, level scheme, and build switch identified before any line was written?
- Is every diagnostic at debug, with error, warn, and info reserved for their stated meanings?
- Does every line sit at a boundary, a state change, a failure, or a genuinely non-obvious decision input?
- Does the message match the surrounding format, carry identifiers and units, and avoid restating control flow?
- Is any secret, credential, or personal identifier present in an argument or a format string?
- Is every added line permanent, level-gated, and defensible in a release build?
- Does the no-op or logging-disabled build still compile and pass?
- Were existing leaks flagged rather than silently rewritten?
