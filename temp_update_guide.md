## Updating an existing document after implementation changes

Use this workflow when the user supplies an existing document ID and asks to bring the document in line with the repository. It replaces Steps 1-4 of the creation workflow; the wrapper mechanics and formatting rules above still apply.

### Preconditions (halt instead of guessing)

- Require a concrete document ID, the repository root, the documentation artifacts directory (for example `Artifacts/documents/`), and the inputs that describe the change. If any is empty, `TBD`, or a placeholder such as "were attached", stop and ask the user. Do not search for a document to update and do not regenerate from memory.
- The update is read-only for the implementation. Never edit source, tests, configuration, or deployment files. Write only documentation artifacts: the regeneration script, the discrepancy report, the change summary, the links ledger, and rendered diagram files.
- Require explicit approval of the full draft before any remote write.

### Establish the current state

1. Read the current document: the raw Docs JSON, for structure, tables, inline images, and link styles, and the Markdown rendering, for text.
2. Read the implementation for the behavior the user wants documented: data flow, configuration surface, error handling, and tests.
3. Inventory the document by section: headings, tables, figures, links, and the front matter (Document history, Verification, Contents).
4. Compare the current document against the behavior the user wants documented. The live document and the current implementation are the only sources; do not rely on stored notes or earlier summaries.

### Discrepancy report (artifact 1)

Write `<document>_discrepancies.md` with two parts:

1. **Discrepancies**: one row per documented claim that the implementation contradicts, with the documented statement, the observed behavior, and the code or test that shows it.
2. **Changes since the last update**: one row per behavior that the document does not describe yet.

Separate missing content from wrong content. Do not list a change that cannot be tied to observed behavior.

### Interview gate (mandatory)

Stop and ask the user why each behavioral change was made. Code shows what changed, never why. Do not draft the body and do not estimate a rationale. If the user declines to answer, leave the reason out of the document; never invent one.

### Self-contained document (hard rule)

The regenerated body states the current mechanism and its reasons. It never narrates the update itself:

- Never write "was removed", "previously", "now", "instead of", or any comparison with an earlier version.
- Never mention the regeneration, the script, the review, or the document's own history inside the body.
- Wrong: "The idempotency key was removed because its expiry cannot be compared."
- Correct: "To avoid duplicate sends, the service stores the task id and the send time in a local journal. Before each send it loads the journal and skips the task when the stored entry is younger than one day."

The Document history table carries the update history; the body carries only the current design.

### Content constraints

- Describe functional roles and behavior. Do not name source files, modules, classes, functions, or configuration variables in the body. Stable external interfaces, such as a public API route or a wire-format field, may keep their literal name.
- Do not hard-code configurable values in narrative: "at the configured interval", never a specific default; "at the scheduled time", never a clock time.
- Support every claim with the implementation or with the user's answer.
- Run the `no-ai-slop` skill over the complete body draft and apply its corrections before the draft review.

### Preserve references and links

Regeneration replaces the References section, and the builder cannot write hyperlinks, so links are lost unless restored.

1. Before the draft, read the raw Docs JSON and record every link in section 3 as `{label, url}` in `references.links.json` next to the script.
2. Build section 3 as a numbered list with the same labels.
3. After `save()`, restore each link with a targeted text-style patch: read the fresh body, find the paragraph that contains exactly one occurrence of the label, apply `updateTextStyle` with `textStyle: {"link": {"url": ...}}` over the label range, then read back and confirm every URL.
4. Use one fresh raw read per patch and pass `requiredRevisionId`; indices shift after every write.
5. Halt when a label matches zero paragraphs or more than one. Never guess the anchor.
6. Smart chips cannot be read or written through the Docs API. If section 3 uses chips, tell the user they must be re-added in the Docs UI after regeneration; do not silently drop them.

```bash
gwscli docs update_doc --documentId="DOCUMENT_ID" \
  --requests='{"updateTextStyle":{"range":{"startIndex":123,"endIndex":130},"textStyle":{"link":{"url":"https://example.com"}},"fields":"link"}}' \
  --writeControl='{"requiredRevisionId":"REVISION_ID"}'
```

### Document history row (precise insert)

The Document history table sits above the regeneration marker and is preserved, but the wrapper cannot edit it, so a row must be inserted with a targeted patch.

1. Keep `doc_history.json` next to the script with one row per regeneration: version, date, author, sections changed, status.
2. After the body save, read the raw JSON; locate the Document history heading and the first table after it; confirm the table column count matches the ledger.
3. Insert exactly one row at the end of that table (`insertTableRow` below the last row), then write the ledger values into the new cells with `insertText`, highest cell index first, copying the formatting of the row above.
4. Read back and confirm the row count increased by one, the values match, and no existing row changed.
5. Halt on a missing table, a column mismatch, or any change to an existing row. Never rebuild or delete the history table.

### Diagrams (drawio and images)

The builder inserts raster images only. It cannot embed a drawio source, and an inline drawing in the document cannot be read back as a diagram.

1. Before saving, check the artifacts directory for an existing `.drawio` source for each diagram. When it exists, render it to PNG and add it with `add_image`, then continue.
2. Otherwise read the raw JSON and inventory every inline image by the heading it sits under and by its description or alt text.
3. When the description stores the diagram source, extract it, save it next to the script as `<name>.drawio`, render it to PNG (`drawio --export --format png --output <name>.png <name>.drawio`), and add it with `add_image(path=<png>, name=<name>, alt=<description>)` plus a figure caption.
4. When the inline image has no recoverable source, download it from its Drive ID (`contentUri` or `sourceUri`) into the artifacts directory and add it with `add_image`.
5. Keep the `.drawio` source and the rendered PNG next to the script. The script is the source of truth; the document is one of its products.
6. When a diagram exists in the document but cannot be recovered, halt and ask the user to export it. Never replace a diagram with a text placeholder and never drop it silently.
7. Verify the image count after save. A missing or extra image is a failed update.

### Draft review gate

Present in the chat, before any write:

1. The full body as Markdown, section by section.
2. The change summary.
3. The planned Document history row.
4. The link restoration list and the diagram list.

Wait for explicit approval. If the user edits the text, revise the draft and show the affected sections again; approval does not carry over to a revision the user has not seen.

### Change summary format (artifact 2)

`Section X.X : Description of changes.` One line per changed section, at most 20 words after the colon, one sentence. Write it as a Markdown list and save it as `<document>_changelog.md`. Cover every changed section once; add no introduction and no recap.

### Update sequence

1. Check preconditions and establish the current state.
2. Read the live document; capture links and diagrams.
3. Write the discrepancy report; run the interview gate; stop for answers.
4. Rewrite the generation script body; run the `no-ai-slop` pass; check self-containment.
5. Run the draft review; obtain explicit approval.
6. Run the wrapper writer and save.
7. Restore links; insert the Document history row; run `document.verify()` and the read-back checks for links, history row, images, and headings.
8. Deliver the document URL, the discrepancy report, and the change summary.
