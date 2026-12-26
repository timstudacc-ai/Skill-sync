# TODO

## Move Markdown block dataclasses into gwscli-wrapper

- [ ] Move the neutral Markdown block declarations from
  `nlm-llm-wiki/src/nlm_llm_wiki/writing/blocks.py` into `gwscli-wrapper`
  (for example under `gwscli_wrapper.writing_docs.blocks`).
- [ ] Export the block classes from `gwscli_wrapper.writing_docs` so the
  `nlm-llm-wiki` writing layer can consume them from the wrapper.
- [ ] Update `nlm_llm_wiki.writing.blocks`, `markdown_parser.py`,
  `document_writer.py`, and tests to import or re-export the wrapper-owned
  declarations instead of defining duplicate classes.
- [ ] Preserve the current block set: `InlineRun`, `HeadingBlock`,
  `ParagraphBlock` (including optional link runs), `ListBlock`, `TableBlock`,
  `CodeBlock`, and `RuleBlock`.

Reason: Google Docs formatting and body rendering belong to `gwscli-wrapper`;
the neutral block model used to feed its `DocumentSession` builder should live
with that wrapper rather than inside `nlm-llm-wiki`.
