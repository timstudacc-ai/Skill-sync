# Universal Documentation Writing Guidelines

Writing guidance for any document an agent produces: reports, specifications, design notes, procedures, analyses, proposals, and similar business or technical documents. No rule in this file depends on a company template, a fixed document outline, a specific editor, a specific product domain, or a specific natural language.

## How to use this file

- Each rule states the behavior and the reason behind it. Apply the reason, not only the letter, when the situation differs from the examples.
- Rules marked conditional apply only when the condition holds (for example, the document contains measurements, or its audience is not the software maintainers).
- Keep the document internally consistent. When several rules offer a choice (list or prose, one tolerance form, one numbering scheme), pick one option and use it for the whole document.

## 1. Purpose and audience

- Establish the document's purpose and its primary reader before drafting. Every later choice, from section order to table style, follows from these two facts.
- Include information when it supports the purpose, helps the reader understand a result, or is needed to make a decision. Leave out details that add neither context nor decision value.
- Match the level of detail to the audience. Readers who implement or verify need methods and specifics; decision makers need the main point first and the supporting detail after it.
- When the reader must assess a decision, state the reasons for it and the trade-offs that were accepted.
- Do not hide or soften failed tests, inconvenient results, risks, or limitations to make the document look better. A document that omits them misleads the reader who relies on it.
- State conclusions objectively and support each one with evidence. Never present an assumption or an impression as a measured result; name the uncertainty where it exists.
- Describe risks and next steps only to the depth needed to understand their consequences and act on them.

## 2. Narrative organization

- Move from the general to the specific: problem and context first, then method and detail, then analysis, results, and conclusions.
- Group related material. Do not interleave methodology, results, and commentary unless the connection is stated in the text.
- Use chronological order when the sequence of events matters to the reader.
- Add brief transitions that tell the reader how a section relates to the previous one and to the next one.
- For an explanatory document, a question-driven outline works well: what happened, why it matters, how it was investigated or addressed, what the results show, what should happen next.
- After a data-heavy passage, state what the data means and how it connects to the document's purpose. A table or a chart without an interpretation is an unfinished section.
- Cover every significant stage and outcome. Do not repeat the same fact in several places unless each mention adds a distinct purpose or interpretation.

## 3. Register, voice, and tense

- Write in clear, concise language. Keep the register formal but not stiff; remove words and constructions that carry no meaning.
- Prefer the active voice: a named actor performs a named action. Use the passive when the actor is unknown or genuinely irrelevant.
- Do not give inanimate subjects human verbs. A module does not "decide" or "believe"; name the component that performs the action.
- Choose the tense by what the sentence reports:
  - present tense for how a design or system works;
  - past tense for what was done or observed during a test, procedure, or verification;
  - present tense for verdicts and conclusions, regardless of genre.
- Keep one rhetorical role per paragraph: description, rationale, methodology, reporting, or analysis. When a paragraph needs a second role, split it.

| Role | Typical markers | Tense and shape |
|---|---|---|
| Descriptive (what it is) | "the X is", "the X shall" | present, short declarative sentences |
| Rationale (why) | "the choice was driven by", "this avoids" | present, longer clauses linked by cause |
| Methodology (how it was done) | "the input was", "the device was" | past, enumerative |
| Reporting (what happened) | "the link was re-established" | past, factual |
| Analytical (what it means) | "the deviation indicates", "this confirms" | present, inferential |

## 4. Certainty and requirement words

Use requirement words by their strength, and only when the document actually states a requirement:

| Word | Meaning |
|---|---|
| shall | mandatory requirement |
| must | contract-level requirement, use sparingly |
| should | recommendation |
| may | optional or permitted |
| is expected to | design intent, not a contract |
| ensures | behavior that is proven or verifiable |

- Do not mix levels in one list. A "should" item and a "shall" item look alike to a reader scanning a requirements table.
- Remove filler intensifiers from formal text: just, literally, honestly, actually, simply, fundamentally, essentially, basically. They add emphasis, not information.

## 5. Terminology and abbreviations

- Use the terms established by the relevant professional community. Refer to the same entity by the same name for the whole document; synonym rotation reads as imprecision.
- Spell out an acronym on first use with a parenthetical gloss, then use the acronym only. Do not gloss it again later in the same document.
- Use the capitalization that the owning standards body publishes for protocols and standards.
- Keep established technical terms in their canonical form. Translate or transliterate them only when the target language has an accepted equivalent.
- Avoid unnecessary anglicisms when a well-established native equivalent exists. Avoid colloquialisms, slang, and abbreviations the intended reader may not know.
- For a mixed or non-technical audience, explain specialized terms at first use, without more technical detail than comprehension requires.

## 6. Describing software (conditional)

Apply this section when the document describes a software system and its readers are not the software maintainers.

- Name functional roles, not internal identifiers. Prose says "the application thread", "the connection routine", "the initial state", not a function name, type name, enum tag, macro name, struct field, or file path.
- Naming is allowed for hardware modules, products, standards, and standard clause numbers, because those names are contractual and survive revisions.
- The reason is durability: internal identifiers change between revisions, differ between codebases, and mean nothing to a reader who evaluates behavior.

| Avoid in prose | Use instead |
|---|---|
| function, method, and type names | the component, the routine, the manager |
| enum tags and state constants | the initial state, the connected state |
| macros and log constants | the logging facility |
| struct fields and pointers | the client context |
| source file names and paths | the firmware, the configuration module |

## 7. Punctuation and typography

- Do not use the em dash as a punctuation mark. Join clauses with a comma, a colon, a semicolon, or parentheses, or split them into two sentences. An editorial pause in the middle of a formal sentence obscures which words belong together.
- Use quotation marks only for direct quotations from an external source, never for emphasis.
- Use a hyphen for compound modifiers ("five-volt rail"), an en dash for ranges ("5 V to 12 V", "24 to 28 °C"), and no em dash (see above).
- Do not bold words mid-sentence for emphasis. Reserve bold for table headers, verdict labels, and field labels; use italics for explanations and monospace for code and identifiers.
- Do not use emoji, decorative horizontal rules, or a heading over a section of one or two sentences.

## 8. Numbers, units, and measurements (conditional)

Apply when the document contains measured or specified quantities.

- Include the unit every time, even when the context seems to make it obvious.
- Use SI units. Put a non-breaking space between the value and the unit: `5 V`, `100 ms`, `4 kB`.
- Express quantities in the appropriate SI multiple inside prose: `4.7 kΩ`, `2.4 GHz`, not `4 700 Ω` or `2 400 000 000 Hz`.
- Choose one tolerance form per document and keep it:
  - inline: `5.0 V ± 0.1 V`;
  - range: `5.0 V (4.9 V to 5.1 V)`.

## 9. References and cross-references (conditional)

Apply when the document cites standards, other documents, or other parts of itself.

- Put short inline cross-references in parentheses: `(see 4.2)`, `(per IEC 61000-4-2)`.
- Collect full references at the end of the document with edition and date, so the reader can obtain the cited source.
- Reference by a meaningful label, not by a raw URL. A raw address in running text breaks the sentence and ages badly; a label plus a link survives a target move.
- Never invent a document title, identifier, number, date, or result to fill a gap. Leave an explicit placeholder and complete it before delivery, or omit the claim.
- Name the source of any fact that needs attribution. "Experts agree" and "studies show" are not sources; either name the source or strike the claim.

## 10. Choosing the format for the content

Use the shape that fits the data and the reader's scanning pattern:

| Content | Format |
|---|---|
| ordered sequence or state-bearing flow, 3 or more items | numbered list |
| unordered enumeration, 3 or more items | bulleted list |
| structured payload (parameter ranges, error fields) | table |
| causal chain or analysis | prose with conjunctions |

- One or two items fold into the surrounding prose; a two-item list is usually a sentence.
- Prefer prose for descriptive content. Use a table only when the content is genuinely tabular, because a table fragments prose and forces the reader to reconstruct the argument.
- Keep one format per role across the document. If procedures are numbered lists in one section and prose in another, the document reads as if written by two authors.
- Caption and number every table and figure, reference each one from the body text, and keep caption placement and styling identical for every instance.

## 11. Native document structures

- Build headings with the editor's real heading styles, in a strict hierarchy. Real headings drive the table of contents, navigation, and screen-reader structure; bold text that looks like a heading breaks all three.
- Build lists with the editor's real list feature. Typed `•` or `1.` prefixes do not renumber when items change, cannot be extended by a later editor, and do not survive conversion.
- Build tables as native tables with a repeating header row. Text aligned with tabs or spaces collapses as soon as the content changes.
- Use one font family and a consistent type scale. Keep paragraph alignment, indents, and spacing uniform across the document.
- When creating a document through an API, write whole sections and whole tables in one operation. Cell-by-cell construction is slow and leaves a half-built document when a step fails.

## 12. Patterns to avoid

These patterns appear in generic machine-generated text and read as filler in any formal document:

- Throat-clearing openers: "This document describes...", "The purpose of this section is to...". Open with the subject.
- Importance puffery: "plays a vital role", "marks a pivotal moment". State the fact instead.
- Faux-insight setups: "What most people get wrong...". Let the claim stand on its own.
- Fake-profound endings: a final aphorism or metaphor. End on the last concrete fact, the verdict, or the next step.
- Summary-recap endings: "In conclusion...", "Overall...". Close on the next concrete action.
- Weasel attribution: "experts agree", "industry reports suggest". Name the source or strike the claim.
- Synonym cycling: rotating different words for the same entity. Repeat the clear name.
- Mid-sentence bold for emphasis.
- Emoji, decorative rules, and headings over one or two sentences.

## 13. Self-review before delivery

Read the finished document against these questions:

- Can the reader understand the problem, the context, and the purpose without asking for more material?
- Does the document move from general context to specific detail, with a section order that follows the logic or chronology of the subject?
- Does each substantial passage support the document's purpose, and is the coverage complete without needless repetition?
- Is the detail matched to the audience, including the reasons for decisions, relevant risks, and unsuccessful results?
- Do the conclusions follow from the evidence and connect back to the stated purpose?
- Are terms and entity names used consistently, and are abbreviations clear to the intended reader?
- Are long passages split into logical paragraphs under informative headings?
- Are headings, lists, tables, and captions real, consistent, and complete?
- Has every AI-slop pattern from section 12 been removed, and every source, title, and number checked against its origin?
