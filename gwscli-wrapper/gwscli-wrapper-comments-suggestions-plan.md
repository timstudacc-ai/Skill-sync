# GWSCLI Wrapper: Comments and Suggestions Reader — Implementation Plan

## Status and scope

- Investigation only. No wrapper code, tests, `SKILL.md`, or Google document was modified.
- Live evidence gathered on 2026-12-20 from document `1Ju9PjLsxq37TrXDVk9VJT4gC5nbykmTzmjY5Vshrmtc` using `gwscli docs read_doc --commentsIncluded`.
- In scope: plan for adding `--include-comments` and `--include-suggestions` to the Docs reader.
- Out of scope: implementation, writing/replying/resolving comments, suggestions acceptance, Sheets annotations, formatting-aware rendering.
- The existing reader remains read-only. `gwscli docs read_doc` has `readOnlyHint: true`, including with `--commentsIncluded`.

## 1. Investigation results

### 1.1 Current wrapper capabilities

The wrapper is at `/home/tim/skills/Skill-sync/gwscli-wrapper` (`/home/tim/.agents/skills/gwscli-wrapper` is the same tree).

| Surface | Current behavior |
|---|---|
| Python API | `read_document(document_id, *, timeout=30, executable=None)`, `parse_document(payload)` |
| CLI | `python -m gwscli_wrapper --document-type docs --document-id ID [--output FILE.md]` |
| gwscli command | `gwscli docs read_doc --documentId ID` |
| Docs parsing | `content.tabs[].documentTab.body.content[]`, legacy `content.body.content[]`; paragraphs, bullets, tables, ToC; ignores headers, footers, footnotes, positioned objects |
| Annotations | Not read, not parsed, not rendered |

`gwscli docs --help` exposes only `read_doc` and `update_doc`. The read command has a hidden-in-help capability that is critical here:

```text
gwscli docs read_doc --commentsIncluded
  Optional. If true, comments will be included in the response.
  By default, comments are not included.
```

`gwscli --schema` is not useful for annotations: it declares `content` as an open-ended object. The fields below were confirmed from the live response and the official Google Docs API reference.

### 1.2 Confirmed response layout

Without `--commentsIncluded`, the response contains only document content:

```text
content: { documentId, revisionId, title, tabs, suggestionsViewMode, commentsViewMode }
```

With `--commentsIncluded`, the same object gains two arrays and per-tab anchor maps:

```text
content.comments[]          # CommentThread
content.suggestions[]       # SuggestionThread
content.tabs[].documentTab.commentAnchors{ anchorId: CommentAnchor }
```

The live test document returned:

- `commentsViewMode: COMMENTS_VIEW_MODE_INCLUDED`
- `suggestionsViewMode: SUGGESTIONS_INLINE`
- 1 comment thread
- 1 suggestion thread
- `commentAnchors` present only on the tab where the comment is anchored, not on the other tab

Comment thread shape (document text omitted):

```json
{
  "commentId": "doco....",
  "anchorId": "kix....",
  "headPost": {
    "postId": "doco....",
    "content": "...",
    "contentHtml": "...",
    "author": {
      "displayName": "Tymofij Frolov",
      "me": true,
      "user": "users/..."
    },
    "createTime": "2026-12-19T12:22:09.022Z",
    "updateTime": "2026-12-19T12:22:09.022Z",
    "commentAction": "NO_COMMENT_ACTION_CHANGE"
  },
  "status": "OPEN",
  "plainTextQuote": "..."
}
```

`replies` is omitted when empty. When present it is an array of `Post` objects with the same `content`, `author`, `createTime`, `deleted`, and `commentAction` fields.

Suggestion thread shape:

```json
{
  "suggestionId": "suggest....",
  "headPost": {
    "postId": "doco....",
    "author": { "displayName": "Tymofij Frolov", "me": true, "user": "users/..." },
    "createTime": "2026-12-19T12:22:20.630Z",
    "updateTime": "2026-12-19T12:22:30.018Z",
    "suggestionAction": "NO_SUGGESTION_ACTION_CHANGE"
  },
  "replies": [
    {
      "postId": "doco....",
      "content": "...",
      "contentHtml": "...",
      "author": { "displayName": "Tymofij Frolov", "me": true, "user": "users/..." },
      "createTime": "2026-12-19T12:22:30.018Z",
      "updateTime": "2026-12-19T12:22:30.018Z",
      "suggestionAction": "NO_SUGGESTION_ACTION_CHANGE"
    }
  ],
  "status": "OPEN",
  "summaryText": "Delete: “...”",
  "summaryHtml": "<div ...>Delete: ...</div>"
}
```

Key difference: a suggestion head post normally has no `content`; the change description is in `summaryText` / `summaryHtml`. Replies carry the discussion text.

### 1.3 Comment anchoring

`CommentAnchor` maps an anchor ID to one or more ranges:

```json
{
  "anchorId": "kix....",
  "ranges": [
    { "startIndex": 1141, "endIndex": 1764, "tabId": "t.bvsgfn23xzm7" }
  ]
}
```

Official `Range` shape: `segmentId`, `startIndex`, `endIndex`, `tabId`. `segmentId` is empty for body content; non-empty identifies a header, footer, or footnote. Indexes are UTF-16 code units.

Live observation: the single comment range covered five consecutive paragraphs (1141–1764). Attaching the callout to every overlapping paragraph would duplicate the comment five times; the placement rule must emit it once, after the section.

### 1.4 Suggestion anchoring

Suggestions do not have an `anchorId` or a range list. They are located inline in the document body. Confirmed marker keys:

| Location | Key |
|---|---|
| `textRun` | `suggestedInsertionIds[]`, `suggestedDeletionIds[]` |
| Paragraph | `suggestedParagraphStyleChanges{}`, `suggestedBulletChanges{}`, `suggestedPositionedObjectIds{}` |
| Other paragraph elements (`autoText`, `pageBreak`, `columnBreak`, `footnoteReference`, `horizontalRule`, `equation`, `inlineObjectElement`, `person`, `richLink`, `dateElement`, `dropdown`) | `suggestedInsertionIds[]`, `suggestedDeletionIds[]`, `suggestedTextStyleChanges{}`, plus type-specific suggested maps |
| Document tab | `suggestedDocumentStyleChanges{}`, `suggestedNamedStylesChanges{}` (no body position) |

Live observation: suggestion `suggest.2kq6bivkjelf` appeared only as `suggestedDeletionIds` on text runs inside paragraphs 7 and 8 (indexes 772–1140). The same ID did not appear in the currently rendered paragraphs 9–13.

Design consequence: the robust locator is to collect every suggestion ID from `content.suggestions`, walk each tab body recursively, and record the nearest enclosing structural element span whenever a matching string is found. This handles text runs, paragraph-level maps, table cells, inline objects, and any future marker key without enumerating every field name. Do not attempt to match only `textRun.suggestedDeletionIds`.

### 1.5 Modes and text semantics

- `--commentsIncluded` forces `suggestionsViewMode = SUGGESTIONS_INLINE`.
- In this mode, suggested-deleted text remains present in `textRun.content`; the wrapper cannot tell from text alone whether a run is a pending deletion.
- Therefore `--include-suggestions` must annotate, not rewrite, the document text. It must not silently remove, accept, or reject suggested text.
- Without `--commentsIncluded`, inline suggestion markers may already exist in runs, but `content.suggestions` is absent. There is no author or summary to render, so the wrapper must not emit suggestion callouts in that mode.

### 1.6 Non-viable alternative

`gwscli drive read_file_content --includeComments` exists and is read-only, but it returns a natural-language representation with comments inlined. It has no anchor indexes and no structured comment/suggestion objects. Using it would require re-parsing generated prose and could not reliably tie an annotation to a document section. Rejected in favor of `docs read_doc --commentsIncluded`.

### 1.7 Authentication note

The wrapper must not authenticate. During this investigation the cached token had expired and a forced refresh failed with `oauth2: "deleted_client" "The OAuth client was deleted."`; the document became readable only after the user re-authorized manually. The wrapper should surface the existing actionable error and stop.

## 2. Design contract

### 2.1 Python API

Extend the existing functions with backward-compatible keyword-only flags:

```python
read_document(
    document_id: str,
    *,
    include_comments: bool = False,
    include_suggestions: bool = False,
    timeout: float = 30,
    executable: str | None = None,
) -> str

parse_document(
    payload,
    *,
    include_comments: bool = False,
    include_suggestions: bool = False,
) -> str
```

- Defaults preserve today's output byte-for-byte.
- Either flag causes `read_document` to append `--commentsIncluded` to the gwscli argument list.
- `include_comments` controls rendering `content.comments`.
- `include_suggestions` controls rendering `content.suggestions`.
- `include_suggestions=True` alone still fetches both arrays (single gwscli flag) and renders only suggestions.

### 2.2 CLI

Add two Docs-only flags in `__main__.py`:

```text
python -m gwscli_wrapper --document-type docs --document-id ID \
    [--include-comments] [--include-suggestions] [--output FILE.md]
```

- Both flags use `action="store_true"`.
- Passing either flag with `--document-type sheets` is a CLI error, matching the existing `--range` validation.
- Both flags are forwarded to `read_document` as keyword arguments.
- Help text states they are Docs-only and cannot author, reply to, or resolve annotations.

### 2.3 Markdown output contract

Annotations render as blockquote callouts immediately after the last rendered block that overlaps their anchor. Blank lines separate the callout from document content.

Comment:

```markdown
> **Comment · Tymofij Frolov · OPEN · 2026-12-19**
>
> bla bla
>
> Reply · Tymofij Frolov · 2026-12-20: bla ba
```

Suggestion:

```markdown
> **Suggestion · Tymofij Frolov · OPEN · 2026-12-19**
>
> Delete: “...”
>
> Reply · Tymofij Frolov · 2026-12-20: bla ba
```

Rules:

- One callout per thread, even when the anchor spans many paragraphs or has multiple ranges.
- Type label is `Comment` or `Suggestion`.
- Author: `headPost.author.displayName`; `anonymous: true` → `(anonymous)`; missing/empty → `(unknown author)`; `me: true` does not change the name.
- Status: `OPEN`, `RESOLVED`, `ACCEPTED`, or `REJECTED`. Resolved and accepted/rejected threads are included and labeled by default.
- Date: first 10 characters of `createTime` when it matches `YYYY-MM-DD`; otherwise the raw value. Full timestamps add noise and timezone ambiguity.
- Comment body: `headPost.content`; fall back to `plainTextQuote` only if content is empty and the post is an action-only post. If both are empty, render `*(no text)*`.
- Suggestion body: `summaryText`. If empty, render `*(suggestion has no summary)*`. Do not strip HTML from `contentHtml`; ignore it.
- Replies: render `content` in order. Skip `deleted: true` replies. Action-only replies render as `*resolved the thread*`, `*reopened the thread*`, `*accepted the suggestion*`, or `*rejected the suggestion*`.
- Multi-line content: prefix every line with `> ` so the blockquote cannot break out.
- No HTML entity escaping, matching the existing document-text behavior. User content is already trusted Workspace content.
- A quote line `*Anchored to: “…”*` is added only when the annotation is unplaced, sits in a header/footer/footnote, attaches to a table as a whole, or spans more than one rendered block. Collapse whitespace, truncate at 120 characters, append `…`.

Why blockquotes instead of literal `---` fences:

- A `---` line placed directly under a text line is parsed by CommonMark as a setext H2 underline, silently turning the document text into a heading.
- Repeating `---` before and after every annotation becomes visually noisy when several comments sit close together.
- A blockquote is unambiguous, visually distinct, and still separated from document content by blank lines. The callout header makes the author and type explicit.

If the user prefers literal horizontal rules, only the renderer changes; placement and parsing stay the same.

### 2.4 Placement algorithm

1. Build per-tab rendered blocks as `(text, start_index, end_index, tab_id)`. Paragraphs use the structural element span; tables use the table span; ToC nested elements keep their own spans; section breaks produce no block.
2. Build comment locations: for every comment thread, resolve `anchorId` through the per-tab `commentAnchors` maps. If `range.tabId` is present, use it; otherwise use the tab that owns the anchor map. Ignore ranges whose `segmentId` is non-empty for in-body placement.
3. Build suggestion locations by walking each tab body and recording the nearest enclosing element span for every occurrence of a known suggestion ID.
4. Merge and deduplicate ranges per thread (drop ranges contained by another range, merge touching ranges).
5. For each thread, find blocks in the same tab whose span overlaps any of its ranges. Emit the callout after the highest-index overlapping block, preserving document order. Track consumed threads so a multi-range or multi-paragraph anchor produces exactly one callout.
6. Threads with no overlapping block go to a wrapper-generated appendix at the end of the output: `## Comments and suggestions outside the rendered text`. The appendix entry includes the tab title, author, status, date, body/summary, and quote. This covers headers, footers, footnotes (`segmentId` non-empty), deleted anchors, unsupported elements, and legacy responses with missing spans.
7. Within one target block, order callouts by anchor start index, then by type (`Comment` before `Suggestion`), then by thread ID for determinism.

Index handling: all comparisons are API index to API index. Do not compute spans from Python string lengths; Docs indexes are UTF-16 code units and Python strings are code points.

Table limitation: the renderer collapses a table into one Markdown block. An anchor inside any cell attaches after the whole table. Per-cell placement would require rendering tables as span-carrying cell blocks, which is a separate refactor and is explicitly out of scope.

### 2.5 Error handling

- Flag set but `content.comments` is missing or not a list → `GwscliError`: response did not include comments despite the flag; verify gwscli supports `--commentsIncluded`.
- `include_suggestions` set but `content.suggestions` is missing or not a list → `GwscliError` with the same reasoning.
- `commentAnchors` absent, malformed, or an anchor ID missing → do not guess; send the thread to the appendix.
- Missing `startIndex`/`endIndex` on blocks → do not guess placement; send that tab's annotations to the appendix.
- Comments present but `include_comments=False` → ignore completely; no appendix, no change to existing output.
- Suggestion IDs referenced in the body but absent from `content.suggestions` → ignore the marker; there is no author or summary to render.
- A failure to fetch annotations must fail the whole read. Never return partial content as if complete.

### 2.6 Compatibility

- Default `parse_document(payload)` and `read_document(id)` output must remain byte-identical.
- The legacy `content.body.content[]` shape stays accepted. Its missing `commentAnchors` means annotations go to the appendix.
- Existing error messages and subprocess behavior stay unchanged.
- Keep `shell=False`, argument lists, and the finite timeout.

## 3. Recommended assumptions and decisions

These are the defaults used by the plan. They can be changed before implementation.

| Decision | Recommended default | Rationale |
|---|---|---|
| Resolved threads | Included, labeled `RESOLVED` | The user asked to read comments; hiding resolved threads loses history. A future filter flag can be added. |
| Resolved suggestions | Included, labeled `ACCEPTED`/`REJECTED` | Same reason; summary and replies remain useful. |
| Multi-paragraph anchors | One callout after the final overlapping paragraph | Avoids duplicating the same comment on every paragraph. |
| Blockquote vs `---` | Blockquote callouts | Avoids setext-heading ambiguity and repeated-rule noise. |
| Suggestion text | Left untouched; annotated only | `SUGGESTIONS_INLINE` means deleted text is still in the content; rewriting it would misrepresent the document. |
| Table anchors | Attach after the whole table | Per-cell spans are out of scope for this iteration. |
| Header/footer/footnote anchors | Appendix | The reader does not render those segments. |
| Unanchored threads | Appendix | The wrapper must not invent a location. |
| Empty comment text | `plainTextQuote` fallback, else `*(no text)*` | Preserves action-only threads without fabricating content. |
| Replies | Included by default | Threads are often resolved in replies. |
| Date format | `YYYY-MM-DD` | Shorter and timezone-stable. |
| HTML | Ignored | `contentHtml` and `summaryHtml` add no section information. |

## 4. Execution steps

### Step 1: Annotation data model and parser module

**Objective:** Add a self-contained module for Docs annotations without touching the sheets path.

**Implementation details:**
- New `gwscli_wrapper/annotations.py`.
- Small frozen dataclasses:
  - `DocRange(start_index, end_index, tab_id, segment_id)`
  - `Post(author, content, created, deleted, action)`
  - `CommentThread(comment_id, anchor_id, author, content, status, created, quote, replies)`
  - `SuggestionThread(suggestion_id, author, summary, status, created, quote, replies)`
  - `Placement(thread, tab_id, ranges)`
- Functions:
  - `parse_comment_threads(document, enabled)` — validate and normalize `content.comments`.
  - `parse_suggestion_threads(document, enabled)` — validate and normalize `content.suggestions`.
  - `collect_comment_anchors(tabs)` — `anchor_id -> list[DocRange]` with tab ownership.
  - `collect_suggestion_ranges(tabs, suggestion_ids)` — nearest-spanned-ancestor walk.
  - `render_callout(thread)` — Markdown blockquote.
- Defensive reads only: `Mapping`, `list`, `str` checks; no assumptions about optional fields.

**Operational constraints:**
- Standard library only.
- Never mutate the payload.
- Do not authenticate or call gwscli from this module.
- Do not include document text in logs or error messages.
- Do not HTML-escape or strip content beyond blockquote prefixing and whitespace normalization in quotes.

### Step 2: Refactor Docs rendering to carry spans

**Objective:** Preserve the exact current Markdown while making every rendered block carry its document index range.

**Implementation details:**
- In `documents.py`, introduce a private `RenderedBlock(text: str, start: int | None, end: int | None, tab_id: str)` and a per-tab render result.
- Change `_render_elements` to return blocks instead of strings. Propagate spans from structural elements:
  - paragraph → element `startIndex`/`endIndex`
  - table → table element `startIndex`/`endIndex`
  - table of contents → recurse; emitted nested blocks keep their own spans
  - section break → no block
  - unsupported element → keep the exact existing placeholder text with the element span
- `_render_paragraph` and `_render_table` return text only; the caller attaches the span. Table-cell rendering joins nested block text exactly as today.
- `parse_document` builds blocks per tab, then joins text when no annotations are requested.

**Operational constraints:**
- The default output must be byte-identical to the current implementation; the existing 20 tests are the regression gate.
- Do not change placeholder strings, bullet indentation, table pipe escaping, or block join behavior.
- Do not infer spans from text length.

### Step 3: Parse comments and anchors

**Objective:** Turn `content.comments` plus `commentAnchors` into placeable threads.

**Implementation details:**
- Validate `document["comments"]` only when `include_comments=True`.
- Normalize each thread: author, status, date, content, quote, replies.
- Resolve `anchorId` against a document-wide anchor map built from every tab's `documentTab.commentAnchors`.
- Preserve the owning tab ID from each range; fall back to the anchor map's tab when `range.tabId` is missing.
- Split off ranges with non-empty `segmentId` or missing indexes into the appendix bucket.
- Merge overlapping ranges per thread.

**Operational constraints:**
- A missing or malformed `comments` array with the flag on is a hard error, not an empty result.
- A missing anchor is not an error; it goes to the appendix.
- Comments must not affect output when `include_comments=False`.

### Step 4: Locate suggestions in the body

**Objective:** Map each `SuggestionThread` to one or more document ranges without enumerating every suggestion field.

**Implementation details:**
- Collect the set of `suggestionId` values from `content.suggestions` when `include_suggestions=True`.
- Recursively walk each `documentTab.body.content` list and table-cell contents, carrying the nearest `startIndex`/`endIndex` from a structural element or paragraph element.
- Whenever a scalar string equals a known suggestion ID, record the carried span for that tab.
- Also scan `documentTab`-level `suggestedDocumentStyleChanges` / `suggestedNamedStylesChanges`: these have no body span and go to the appendix.
- Merge duplicate and contained ranges.
- Ignore suggestion markers when `include_suggestions=False`.

**Operational constraints:**
- Do not treat arbitrary keys starting with `suggested` as IDs; compare values against the known ID set.
- Do not modify or filter text runs based on suggestion markers.
- Ignore IDs not present in `content.suggestions`.
- Missing spans send the suggestion to the appendix, never to a guessed block.

### Step 5: Place annotations and render callouts

**Objective:** Insert exactly one callout after the last rendered block of each anchor.

**Implementation details:**
- For every thread with ranges, binary-search or linearly scan the tab's block list for overlap.
- Select the highest-index overlapping block, emit the callout there, and mark the thread consumed.
- Emit multiple callouts for one block in deterministic order.
- Build the appendix for all unconsumed threads and for segments the reader does not render.
- Assemble: title, tab sections, per-block content, callouts, appendix, joined by `\n\n`.
- Add the shortest possible quote line only for multi-block, table, segment, or unplaced cases.

**Operational constraints:**
- Callouts must not be inserted inside tables or inside a paragraph's text.
- No duplicate callouts for multi-range anchors.
- No fabricated headings from comment text; callout labels are blockquote text, not Markdown headings.
- Keep the appendix heading distinct and generated.

### Step 6: CLI wiring

**Objective:** Expose the two requested flags with Docs-only validation.

**Implementation details:**
- In `__main__.py`, add `--include-comments` and `--include-suggestions` with `action="store_true"`.
- Reject either flag when `--document-type sheets`.
- Forward both to `read_document`.
- Keep stdout/file behavior and exit codes unchanged.
- Update `--help` text to mention Docs-only and read-only behavior.

**Operational constraints:**
- Do not add any write flags.
- Do not change when `--output` writes or what it prints to stderr.
- Do not auto-refresh or initiate login.

### Step 7: Update `SKILL.md`

**Objective:** Document the new capability and its limits for future agents.

**Implementation details:**
- Input contract: add the two flags to the Docs command lines.
- Python API: mention the new keyword arguments.
- New "Comments and suggestions output" section:
  - gwscli flag used internally (`--commentsIncluded`),
  - placement rule and callout format,
  - resolved/status behavior,
  - table, header/footer/footnote, legacy, and unplaced limitations,
  - suggestions are annotated, not accepted or rejected.
- Safety section: explicitly state that reading comments is still read-only and that the wrapper cannot reply, resolve, or apply suggestions.
- Deferred capabilities: keep comment writing, thread resolution, and suggestion acceptance out of scope.

**Operational constraints:**
- Do not claim capabilities that are not implemented.
- Keep the description's read-only wording accurate.

### Step 8: Tests

**Objective:** Prove both the new behavior and unchanged legacy behavior without live calls.

**Implementation details:**
- New `tests/test_annotations.py` with synthetic payload builders. Do not commit the 285 KB live response; it contains private document text.
- Extend `tests/test_docs.py` for flag forwarding and default-output regression.
- Extend the CLI tests for flag validation and argument forwarding.

**Operational constraints:**
- No live network calls in the default suite.
- Tests must not depend on document content or the user's token.
- Run tests only after explicit approval.

### Step 9: Live verification

**Objective:** Confirm placement against the real annotated document.

**Implementation details:**
- Plain read must match the pre-change output.
- `--include-comments` must produce exactly one comment callout for the test document.
- `--include-suggestions` must produce exactly one suggestion callout.
- Combined flags must produce both.
- Confirm the comment callout follows the paragraph section ending at index 1765 and the suggestion callout follows the section ending at index 1141.
- Confirm no document text is written to stderr or logs beyond the requested Markdown.

**Operational constraints:**
- Read-only commands only.
- Do not modify the test document.
- Do not run tests or live verification without user approval.

## 5. Test matrix

| ID | Case | Expected |
|---|---|---|
| T1 | Default `parse_document` on existing fixture | Byte-identical to current output |
| T2 | Comment anchored to two paragraphs | One callout after second paragraph |
| T3 | Two comments on separate sections | Each after its section, document order |
| T4 | Resolved comment | Callout labeled `RESOLVED` |
| T5 | Comment with replies | Replies listed in order |
| T6 | Deleted reply | Omitted |
| T7 | Comment with no `anchorId` | Appendix entry |
| T8 | Anchor with `segmentId` | Appendix entry |
| T9 | Suggestion deletion markers | Callout with `summaryText` after section |
| T10 | Suggestion insertion markers | Same behavior |
| T11 | Paragraph-level suggestion map | Callout after that paragraph |
| T12 | Same indexes in two tabs | No cross-tab placement |
| T13 | Missing `comments` key with flag | `GwscliError` |
| T14 | Missing `suggestions` key with flag | `GwscliError` |
| T15 | `include_comments=False` but comments present | No change |
| T16 | Legacy body without spans | Appendix entry, no crash |
| T17 | Table-cell anchor | Callout after whole table, quote line present |
| T18 | CLI flags forwarded | Command includes `--commentsIncluded` |
| T19 | CLI flags with sheets | Parser error, no subprocess call |
| T20 | `--include-suggestions` only | Suggestion rendered, comment not rendered |

## 6. Acceptance criteria mapping

| Criterion | Where satisfied |
|---|---|
| Current capabilities investigated | Sections 1.1–1.6 |
| Test document read successfully | Section 1.2, live response, 284,853 bytes |
| Comment and suggestion JSON structure identified | Sections 1.2–1.4 |
| Planning skill applied | Plan structure follows the four-phase protocol; implementation remains gated |
| Separate plan file | This document |
| No wrapper or document changes | Investigation used reads only; only this plan file was created |

## 7. Risks and open questions

1. **Live document only contains one deletion suggestion.** Insertion, paragraph-style, table-cell, and resolved-thread variants are covered from the official schema and synthetic tests, not from a live sample. If the user wants live coverage of every variant, a separate throwaway document would be needed; that is out of scope here.
2. **gwscli field stability.** `--commentsIncluded` returns flattened `headPost`/`replies`/`status` objects rather than raw Drive comments. The parser should validate shapes and fail clearly if gwscli changes them.
3. **Scope of suggestion scanning.** The nearest-enclosing-span walk is intentionally generic. Document-level style suggestions cannot be placed in body text and always go to the appendix.
4. **Literal `---` layout.** The plan uses blockquotes. If the user requires the exact horizontal-rule layout from the artifact, rendering changes but placement does not.
5. **Resolved-thread filtering.** Included by default. A follow-up `--exclude-resolved` flag is a separate decision.
6. **Auth refresh failure.** The wrapper must keep instructing the user to authorize manually; it must not attempt login or token repair.

## 8. Verification commands (not run)

```bash
cd /home/tim/skills/Skill-sync/gwscli-wrapper

# Regression and new unit tests — only after approval
python -m unittest discover -s tests

# Live smoke tests — only after approval
python -m gwscli_wrapper --document-type docs \
  --document-id 1Ju9PjLsxq37TrXDVk9VJT4gC5nbykmTzmjY5Vshrmtc
python -m gwscli_wrapper --document-type docs \
  --document-id 1Ju9PjLsxq37TrXDVk9VJT4gC5nbykmTzmjY5Vshrmtc --include-comments
python -m gwscli_wrapper --document-type docs \
  --document-id 1Ju9PjLsxq37TrXDVk9VJT4gC5nbykmTzmjY5Vshrmtc --include-suggestions
```

---

Please review this execution plan. Approve to proceed to implementation, or provide feedback for revisions. No code will be changed until approval.
