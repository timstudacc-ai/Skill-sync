# Execution Plan: Alnicko Reports Wrapper (`alnicko_reports`)

## Context and decisions

- Create an independent Python package, `alnicko_reports`, in a new skill/project directory `alnicko-reports/`. It depends on the generic `gwscli-wrapper` distribution and imports only its public API.
- Keep `gwscli-wrapper` strictly generic. Move the glossary policy/API out of it, give it a neutral headerless-table capability, and add a generic Drive document copy service that any Google Docs project can use.
- Put all Alnicko-specific behavior in `alnicko_reports`: house style profile, template structural profiles (skeletons), builder base classes, final template builders, the builder factory, section authoring APIs, glossary behavior, references policy, template map lookup, template insertion orchestration, and company verification.
- Treat template insertion as two steps: resolve a template name to a Drive ID and copy the template into a new Google Doc, then open that new document, select the matching final builder through the factory, and regenerate its body from the first `Heading 1` onward.
- The template structure survey showed that one fixed six-section skeleton cannot cover all 78 mapped FW/SW templates. Standard English reports, Ukrainian-localized standard reports, CD design input requirements, tech tasks, test plans, client summaries, IS reports, legacy customer reports, meeting notes, workbooks, and blank templates differ in section count, section roles, numbering, language, and tab layout. The package therefore uses a factory and composable builder hierarchy instead of one fixed `ReportSkeleton`-based user API.
- Keep all section order, heading text, numbering, trailing-dot rules, and localization in immutable `ReportSkeleton` profiles. Keep each section method's behavior in a reusable base/mixin class. Final leaf builders compose only the methods that apply to their template family and bind the matching skeleton profile.
- Interpret "a single builder instance per template" as **one final builder class per structural template family** (templates with the same set of section methods), not one shared object reused across documents and not one universal builder for all 78 templates. A builder carries per-report state (completed sections and table/figure caption counters); sharing one instance across documents would corrupt ordering and caption numbering. Templates with different section sets get different final builders; templates with the same methods but different heading language use another skeleton profile. The factory registry stores builder classes/registrations and creates a fresh builder for every document.
- Do not create 78 nearly identical leaf classes. Templates with the same structural method set share one final leaf builder and one skeleton profile; exact template names and Drive IDs remain in `TemplateMap`. Add a leaf class only when a template family needs a different set of public section methods.
- Preserve the existing uncommitted `gwscli-wrapper` formatting work. Do not modify the legacy `google-docs-report/scripts/` generator.

## Factory design analysis

The proposed factory design is possible and is a better fit for the surveyed template set than the previous single `AlnickoReport`/single-skeleton design. The following corrections are required so it behaves safely:

| User proposal | Assessment | Decision in this plan |
| --- | --- | --- |
| Factory class with a `report_types` mapping from keys to builder classes | Feasible. The example snippet needs a missing dictionary comma, a `@classmethod` or `@staticmethod` on `create_report_builder`, and constructor arguments | `AlnickoReportBuilderFactory` has a class-level `report_types` registry of report-type keys to final builder class + skeleton registrations, a `@classmethod` factory method, and validates the key before opening a document |
| One builder instance per report type | A shared mutable instance is unsafe. Two reports would share the session, completed-section state, and caption counters. A single builder class per report type is safe | Registry stores classes, not objects. `create()` returns a new builder instance bound to one `DocumentSession`; caption and section state never leak between reports |
| Template-specific methods on final builders | Feasible. Each leaf exposes only its own section methods | Final leaf classes (`AlnickoReportBuilder`, `CanyondDevReportBuilder`, and later family builders) expose only inherited capability methods that apply to their templates |
| Common methods in base classes | Feasible, but one "base class with everything" would leak inapplicable methods into every builder and make order rules wrong | Split into a root lifecycle base (`ReportBuilder`) plus small capability bases/mixins grouped by common section behavior (introduction, references, glossary, results, conclusions, design-input sections). Final classes inherit only applicable bases |
| Several templates sharing the same methods | Do not duplicate a class per exact Drive title. Localized or artifact-only differences belong in skeleton profiles | One final builder class serves the structural family (same section method set). Localized headings are a second skeleton profile bound to the same builder class; a sibling leaf is added only when method sets differ or a template truly needs template-only methods |
| Template-specific method lists | The listed methods mostly match the survey. The Alnicko list omitted the standard `2. Purpose of the document` method, and the CD design input list omitted the template's `6. Requirements` section | Include `add_purpose` for standard reports and `add_requirements` for CD design input requirements, and list both as assumptions to confirm (see open questions) |
| No-argument builder construction in the example | Builders need a `DocumentSession` and house style/content writer. Construction must not perform a remote write | `create(report_type, document_id, ...)` opens the session with `DocumentSession.open()` (read-only), then constructs the builder. `create_from_session(report_type, session)` supports tests and callers that own a session |
| Hard-coded section numbers inside base methods | Would break templates whose sections are numbered differently (for example CD design input has references at 4 and requirements at 6) | Base methods ask the builder's `ReportSkeleton` profile for the section heading, level, and order; only the profile owns numbers and labels |
| Factory for every mapped template immediately | Possible later, but non-report templates (workbooks, meeting notes, blank forms) need different APIs and some templates have no report sections | First factory registry covers the requested report families and the survey's standard/localized report variants. Other families get new profiles/leaf builders; unsupported template families can still be copied through `TemplateInserter` but are rejected by the factory until a builder is added |

Verdict: **feasible with the corrections above**. No blocker exists in `gwscli-wrapper`; `DocumentSession`, `DocumentBuilder`, public style objects, and `DocumentCopier` already provide the needed per-document primitives.

## Template coverage strategy

| Profile / report type | Final builder | Section methods | Heading profile |
| --- | --- | --- | --- |
| `standard_report_en` / `"alnicko_report"` | `AlnickoReportBuilder` | `add_introduction`, `add_purpose`, `add_references`, `add_abbreviations_and_acronyms`, `add_definitions`, `add_report_results`, `add_conclusions` | `1. Introduction`, `2. Purpose of the document`, `3. References`, `4. Abbreviations, acronyms and definitions`, `4.1. Abbreviations and acronyms`, `4.2. Definitions`, `5. Report results`, `6. Conclusions`, `6.1. Verification conclusions` |
| `standard_report_uk` / planned `"alnicko_report_uk"` | `AlnickoReportBuilder` (same final builder class, bound to the UK skeleton profile) | Same methods as `AlnickoReportBuilder` | `1. Вступ`, `2. Мета документа`, `3. Посилання`, `4. Скорочення, абревіатури та визначення`, `4.1. Абревіатури та скорочення`, `4.2. Визначення`, `5. Результати звіту`, `6. Висновки`, `6.1. Висновки з верифікації` |
| `design_input_requirements` / `"canyond_dev_report"` | `CanyondDevReportBuilder` | `add_introduction`, `add_purpose_scope_objective`, `add_background`, `add_references`, `add_abbreviations_and_acronyms`, `add_definitions`, `add_requirements` | `1. Introduction`, `2. Purpose/ Scope/ Objective`, `3. Background`, `4. References`, `5. Abbreviations, acronyms and definitions`, `5.1. Abbreviations and acronyms`, `5.2. Definitions`, `6. Requirements` |

Nonstandard report families (tech tasks, test plans, client summaries, IS reports, legacy Canyon/GlinTech/ValiTech/TechFlex reports, `TF_SonoTherm` without `6.1`, `AL_Report_(vert)_v2.0` with its duplicated `Report results` heading) are not registered as initial builder types. They can be added by declaring a `ReportSkeleton` profile, composing the suitable capability bases, and registering a final leaf builder, without changing existing builders. Non-report templates (workbooks with two tabs, meeting notes, work plans, backlogs, blank forms/templates, generic Sensars templates, terms of reference) need dedicated builder APIs or remain copy-only; the factory raises a clear unknown-report-type error for them rather than pretending report sections fit.

## Class responsibilities

| Class / package | Owns | Changes when |
| --- | --- | --- |
| `DocumentCopier`, `CopiedDocument` (`gwscli_wrapper`) | Invoking `gwscli drive copy_file`, parsing the flat response, and reporting copy/auth errors | Drive copy CLI contract or response shape changes |
| `HouseStyle` (`alnicko_reports`) | Alnicko formatting values: caption styles, table styles, glossary style, alignment rules | Company presentation rules change |
| `SectionSpec`, `ReportSkeleton` (`alnicko_reports`) | One immutable section specification (`key`, heading, level, parent/group, requiredness, verification kind) and an ordered skeleton profile with heading numbering/trailing-dot rules and localization | A template family's section order, labels, language, or numbering changes |
| `ReportBuilder` (`alnicko_reports`) | Shared lifecycle for every builder: session, skeleton, content writer, section completion/order tracking, `save()` and `verify()` orchestration | Document lifecycle or order-enforcement rules change |
| Capability bases/mixins (`alnicko_reports`) | Shared section method implementations for groups of templates: introduction, purpose, references, glossary sections, report results, conclusions, design-input sections | A section behavior or validation rule changes for that template group |
| `AlnickoReportBuilder`, `CanyondDevReportBuilder` (`alnicko_reports`) | Final leaf builders exposing only their applicable section methods and binding a default skeleton profile | A template family gains/loses a section method or changes profile |
| `AlnickoReportBuilderFactory` (`alnicko_reports`) | Registry of report-type keys to final builder class + skeleton profile registrations, key validation, session opening, and fresh builder creation | A new report type/profile is added or factory construction rules change |
| `ReportContentWriter` (`alnicko_reports`) | House-styled block authoring over `DocumentSession.builder`, including caption numbering | A block type or its formatting rule changes |
| `AlnickoReportVerifier` (`alnicko_reports`) | Profile-aware read-back checks for skeleton headings/order and Alnicko formatting rules | Company verification checks or skeleton profiles change |
| `TemplateMap` (`alnicko_reports`) | Loading, validating, and resolving the template name-to-ID map | Map schema or storage source changes |
| `TemplateInserter` (`alnicko_reports`) | Resolving a template name, requiring a destination folder, and calling the generic copier | Template insertion flow changes |

## Composition

```mermaid
classDiagram
    class AlnickoReportBuilderFactory {
        +report_types
        +create(report_type, document_id)
        +create_from_session(report_type, session)
    }
    class ReportBuilder {
        -DocumentSession session
        -ReportSkeleton skeleton
        -ReportContentWriter content
        +save()
        +verify()
    }
    class IntroductionSectionMixin {
        +add_introduction(text)
    }
    class PurposeSectionMixin {
        +add_purpose(text)
    }
    class ReferencesSectionMixin {
        +add_references(hubstaff_task_url, references, client_facing)
    }
    class GlossarySectionsMixin {
        +add_abbreviations_and_acronyms(entries)
        +add_definitions(entries)
    }
    class ReportResultsSectionMixin {
        +add_report_results(build)
    }
    class ConclusionsSectionMixin {
        +add_conclusions(text, verification_conclusions)
    }
    class DesignInputSectionMixin {
        +add_purpose_scope_objective(text)
        +add_background(text)
        +add_requirements(build)
    }
    class AlnickoReportBuilder
    class CanyondDevReportBuilder
    class ReportContentWriter {
        -DocumentBuilder builder
        -HouseStyle style
        +paragraph()
        +subheading()
        +table()
        +figure()
        +glossary_table()
        +bullet_list()
        +numbered_list()
        +link_list()
    }
    class SectionSpec
    class ReportSkeleton
    class HouseStyle
    class AlnickoReportVerifier
    class TemplateInserter
    class TemplateMap
    class DocumentCopier {
        +copy_file()
    }
    class CopiedDocument
    class DocumentSession

    AlnickoReportBuilderFactory --> ReportBuilder : creates
    AlnickoReportBuilderFactory --> AlnickoReportBuilder
    AlnickoReportBuilderFactory --> CanyondDevReportBuilder
    ReportBuilder <|-- AlnickoReportBuilder
    ReportBuilder <|-- CanyondDevReportBuilder
    IntroductionSectionMixin <|.. AlnickoReportBuilder
    PurposeSectionMixin <|.. AlnickoReportBuilder
    ReferencesSectionMixin <|.. AlnickoReportBuilder
    GlossarySectionsMixin <|.. AlnickoReportBuilder
    ReportResultsSectionMixin <|.. AlnickoReportBuilder
    ConclusionsSectionMixin <|.. AlnickoReportBuilder
    IntroductionSectionMixin <|.. CanyondDevReportBuilder
    DesignInputSectionMixin <|.. CanyondDevReportBuilder
    ReferencesSectionMixin <|.. CanyondDevReportBuilder
    GlossarySectionsMixin <|.. CanyondDevReportBuilder
    ReportBuilder --> DocumentSession
    ReportBuilder --> ReportSkeleton
    ReportBuilder --> ReportContentWriter
    ReportSkeleton *-- SectionSpec
    ReportContentWriter --> HouseStyle
    ReportContentWriter --> DocumentSession
    AlnickoReportVerifier --> ReportBuilder
    TemplateInserter --> TemplateMap
    TemplateInserter --> DocumentCopier
    DocumentCopier --> CopiedDocument
    DocumentSession --> ReportContentWriter : delegates to builder
```

## Intended usage

```python
from alnicko_reports import (
    AlnickoReportBuilderFactory,
    Reference,
    TemplateInserter,
    TemplateMap,
)

copied = TemplateInserter(TemplateMap.default()).insert(
    template_name="AL: Report_(Vert)",
    title="Software verification report",
    parent_id="DRIVE_FOLDER_ID",
)
report = AlnickoReportBuilderFactory.create("alnicko_report", copied.document_id)
report.add_introduction("This document describes ...")
report.add_purpose("The purpose of this document is ...")
report.add_references(
    hubstaff_task_url="https://hubstaff.example/tasks/1",
    references=[
        Reference(
            label="Design note",
            url="https://example.test/note",
            description="Input specification",
        ),
    ],
)
report.add_abbreviations_and_acronyms(
    [("API", "Application Programming Interface")]
)
report.add_definitions(
    [("Template", "Preformatted document")]
)
report.add_report_results(
    lambda content: content.table(
        ["Parameter", "Value"],
        [["Mode", "Safe"]],
        description="Controller configuration",
    )
)
report.add_conclusions(
    "The results confirm ...",
    verification_conclusions="Verification covered ...",
)
report.save()
checks = report.verify()

design_copy = TemplateInserter(TemplateMap.default()).insert(
    template_name="CD_Design input requirements_(Vert)",
    title="Design input requirements",
    parent_id="DRIVE_FOLDER_ID",
)
design_report = AlnickoReportBuilderFactory.create(
    "canyond_dev_report", design_copy.document_id
)
design_report.add_introduction("This document defines ...")
design_report.add_purpose_scope_objective("The purpose, scope and objective are ...")
design_report.add_background("Background context ...")
design_report.add_references(
    hubstaff_task_url="https://hubstaff.example/tasks/2",
)
design_report.add_abbreviations_and_acronyms(
    [("API", "Application Programming Interface")]
)
design_report.add_definitions(
    [("Template", "Preformatted document")]
)
design_report.add_requirements(
    lambda content: content.bullet_list(["Requirement 1", "Requirement 2"])
)
design_report.save()
checks = design_report.verify()
```

## Steps

#### Step 1: Generic document copy service in `gwscli-wrapper`
* **Objective:** Add a company-neutral Google Docs copy capability that other packages can call with an explicit file ID.
* **Implementation Details:**
  - Add `gwscli_wrapper/drive_ops/__init__.py` and `gwscli_wrapper/drive_ops/document_copier.py`.
  - Define an immutable `CopiedDocument` result object with `document_id`, `title`, `view_url`, and `parent_id`.
  - Define `DocumentCopier(timeout: float = 30, executable: str | None = None)` with `copy_file(file_id: str, title: str, *, parent_id: str | None = None) -> CopiedDocument`.
  - Validate non-empty string inputs. Build the argument list as `[cli, "drive", "copy_file", "--fileId", file_id, "--title", title]` and add `["--parentId", parent_id]` only when provided.
  - Run through a shared JSON-command runner using `subprocess.run(..., shell=False, capture_output=True, text=True, timeout=timeout)`. Parse the flat JSON object returned by `drive copy_file`, validate the `id` field, and map `id`, `title`, `viewUrl`, and `parentId` into `CopiedDocument`.
  - Extract the existing auth-message detection and manual guidance from `writing_docs/document_writer.py` into a shared helper used by both the writer and the copier, preserving current writer messages and behavior. Report authentication/access failures with instructions to authorize manually in the user's own terminal.
  - Export `DocumentCopier` and `CopiedDocument` from `gwscli_wrapper.drive_ops`; document the import path in `gwscli-wrapper/SKILL.md`.
  - Add mocked tests covering success, optional `--parentId`, non-zero exit, timeout, invalid JSON, missing `id`, and auth-error guidance.
* **Operational Constraints:** Construction and imports perform no remote call. Only `copy_file()` invokes the copy command. Never invoke `gwscli auth login`. Keep template names, template IDs, and Alnicko logic out of the generic package. The generic service accepts explicit IDs and does not read a company map.

#### Step 2: Generalize tables and remove glossary policy from `gwscli-wrapper`
* **Objective:** Make the generic wrapper support headerless and first-column-styled tables while removing the Alnicko glossary-specific capability.
* **Implementation Details:**
  - Extend `TableBuilder.add_table` and `DocumentBuilder.add_table` with `header_rows: int = 1` and `first_column_text_style: TextStyle | None = None`. Allow `header_rows` values `0` or `1`.
  - For `header_rows=1`, retain current validation and emitted requests byte-for-byte. For `header_rows=0`, require `headers` to be empty and `rows` to be non-empty; treat all rows as body rows.
  - Update `TableWriter.structure_insert` and `compile_fill` to compute table dimensions from `header_rows`, apply header-only fill/bold/pinning only when a header exists, apply body styles to all cells in a headerless table, and merge `first_column_text_style` on first-column text runs.
  - Remove `add_glossary_table` from `DocumentBuilder` and `TableBuilder`, remove the `glossary_table` block rendering branch from `DocumentRenderer`/`TableWriter`, and remove `glossary_ok` from `DocumentVerifier`. Update `tables_ok` to include all table blocks.
  - Update generic tests: remove generic-package glossary tests, add headerless-table and first-column-style coverage, and keep existing data-table request-shape tests passing. Update `gwscli-wrapper/SKILL.md` examples and text to remove glossary/Hubstaff-specific examples and document the neutral headerless table capability plus company-owned formatting profiles.
* **Operational Constraints:** Generic table defaults must remain unchanged for existing callers. No Alnicko rule names, glossary API, or company template concepts remain in `gwscli-wrapper` code or documentation. Do not run tests or builds unless the user explicitly requests verification.

#### Step 3: Scaffold the independent `alnicko_reports` package
* **Objective:** Create a separately installable package that depends on `gwscli-wrapper` and has a clear public surface for the factory and final builders.
* **Implementation Details:**
  - Create `alnicko-reports/pyproject.toml` with distribution name `alnicko-reports`, import package `alnicko_reports`, Python `>=3.10`, package discovery under `src/`, and a dependency on `gwscli-wrapper`. Include package data for `references/*.json`.
  - Create `alnicko-reports/src/alnicko_reports/__init__.py` exporting `AlnickoReportBuilder`, `AlnickoReportBuilderFactory`, `AlnickoReportError`, `CanyondDevReportBuilder`, `Reference`, `TemplateInserter`, and `TemplateMap`. Keep extension bases importable from their documented modules.
  - Plan module layout: `house_style.py`, `skeleton.py`, `content_writer.py`, `reference.py`, `report_builder_base.py`, `section_mixins.py`, `alnicko_report_builder.py`, `canyond_dev_report_builder.py`, `factory.py`, `verifier.py`, `template_map.py`, `template_inserter.py`, and `errors.py`.
  - Create `alnicko-reports/src/alnicko_reports/errors.py` defining `AlnickoReportError(GwscliError)` for company-rule and builder-validation failures; allow `GwscliError` from the generic package to propagate unchanged for CLI and transport failures.
  - Create `alnicko-reports/SKILL.md` describing the package purpose, installation order (install `gwscli-wrapper` editable first, then `alnicko-reports`), public factory/builder API, and rule reference to `google-docs-report`.
  - Create `alnicko-reports/tests/` using the same offline, faked-subprocess testing style as `gwscli-wrapper/tests/`.
* **Operational Constraints:** `alnicko_reports` imports only documented public modules from `gwscli_wrapper`. It must not copy generic read/write/render code or edit `gwscli_wrapper` internals. No Alnicko package code is added to `gwscli-wrapper`.

#### Step 4: Define `HouseStyle`, section specs, and skeleton profiles
* **Objective:** Put all company formatting values and per-template-family structure in immutable policy objects so leaf builders inherit behavior without duplicating headings or rules.
* **Implementation Details:**
  - Add `alnicko_reports/house_style.py` with `HouseStyle` exposing immutable `TextStyle`, `ParagraphStyle`, `CaptionStyle`, `TableStyle`, and `TableCellStyle` values:
    - Table caption: `alignment="START"`, zero first-line/start indent, label `bold=True, italic=False`, description `italic=False`.
    - Figure caption: `alignment="CENTER"`, zero first-line/start indent, label `bold=True, italic=False`, description `italic=False`.
    - Data table: bold header text, gray header fill matching the company profile, 0.5 pt solid borders, header row pinned/repeated, left-aligned table paragraphs with zero indents, no cell paragraph spacing leak.
    - Glossary: headerless, zero-width borders on all four sides, bold first column through `first_column_text_style`, left-aligned with zero indents, no caption. Provide a helper for two-column glossary widths using the legacy 28%/72% ratio as a configurable constant.
    - Body paragraphs default to `JUSTIFIED`; do not set font family or font size so the template's named styles remain the single source of typography.
  - Add `alnicko_reports/skeleton.py` with immutable `SectionSpec` and `ReportSkeleton` value objects. `SectionSpec` records a stable key, exact heading text, heading level, parent/group key when it is a subsection, requiredness/group membership, and verification kind. `ReportSkeleton` validates the ordered sequence, centralizes heading numbering generation, and enforces the rule that every numbered heading level ends with a dot.
  - Provide immutable profile constants for the initial families: `STANDARD_REPORT_EN` (the 21 standard English report templates), `STANDARD_REPORT_UK` (the two `IA_Report` Ukrainian templates), and `CD_DESIGN_INPUT_REQUIREMENTS` (the two numbered `CD_Design input requirements` templates). Keep the headings listed in the template coverage table above and keep localized/profile differences in these objects, not in base methods.
  - Model the glossary group as a parent heading plus alternative subsection specs so `add_abbreviations_and_acronyms` and `add_definitions` share the parent section and keep profile-specific numbering (`4./4.1./4.2.` versus `5./5.1./5.2.`). Model conclusions and verification conclusions as ordered specs; profiles may omit verification where a template lacks it.
  - Treat `Template_Canyon_Design Input Requirements`, `TF_SonoTherm` variants without `6.1`, tech tasks, test plans, client summaries, IS reports, legacy customer reports, and non-report templates as future profiles/leaf builders rather than forcing them into the initial three profiles.
* **Operational Constraints:** Do not hard-code fonts, font sizes, or colors beyond the explicit house profile values. Do not modify template named styles or front matter. All style objects must remain immutable value objects from `gwscli_wrapper.styles`. Section headings and numbers must be read from the builder's skeleton profile, never hard-coded in shared methods or leaf classes.

#### Step 5: Implement `ReportContentWriter`
* **Objective:** Provide the only authoring path for house-styled blocks so every Alnicko section obeys the formatting profile.
* **Implementation Details:**
  - Add `alnicko_reports/content_writer.py` with `ReportContentWriter(session: DocumentSession, style: HouseStyle)` holding per-report table/figure caption counters.
  - Methods:
    - `paragraph(text)` adds a justified body paragraph through `DocumentSession.builder`.
    - `subheading(text, level=2)` validates numbered heading text with a trailing dot on the final number and adds a real heading style (`HEADING_2` through `HEADING_6`).
    - `table(headers, rows, *, description, column_widths=None)` auto-generates `Table N.` in sequence, adds the table caption above the table with the Alnicko table-caption style, then adds the data table with the Alnicko data-table style. Require a non-empty description.
    - `glossary_table(entries)` validates term/definition pairs, rejects empty values and terminal periods in terms or definitions, and calls generic `add_table` with `headers=[]`, `header_rows=0`, the glossary table style, bold first-column text style, and computed/explicit widths. It never adds a caption.
    - `figure(path, *, description, ...)` adds a centered image and a centered figure caption with the Alnicko figure-caption style using sequential `Figure N.` labels.
    - `bullet_list(items)`, `numbered_list(items)`, and `link_list(items, ordered=True)` add native list objects through the generic builder.
  - Ensure no public method exposes raw `DocumentBuilder` calls that bypass the house profile. If a future block type is needed, add a method here.
* **Operational Constraints:** Glossary tables must remain captionless. Captions must never be italic and must carry zero indents. Lists must be native Docs list objects. Image insertion inherits the generic wrapper behavior of uploading the image to Drive at authoring time; treat figure calls as remote-write steps requiring explicit confirmation.

#### Step 6: Implement builder base, capability bases, final builders, and factory
* **Objective:** Provide shared section behavior in base classes and expose only the suitable section methods on final leaf builders selected through a stateless factory.
* **Implementation Details:**
  - Add `alnicko_reports/reference.py` with the `Reference` dataclass (`label`, `url`, `description`, `internal=False`) and validation helpers shared by reference-section mixins.
  - Add `alnicko_reports/report_builder_base.py` with `ReportBuilder`, the root base for all builders. It owns the `DocumentSession`, the `ReportSkeleton` profile, a `ReportContentWriter`, and per-instance completed-section state. Constructor accepts a session and optional injected skeleton/style/content writer for tests; leaf classes provide a default skeleton class attribute.
    - Provide protected helpers that add a profile-defined heading, attach paragraphs/blocks, validate order against the skeleton, reject duplicate section calls, and track parent/child grouping for glossary sections.
    - Each section method must fail with `AlnickoReportError` if its section key is missing from the profile or if an earlier required section/group is incomplete; callbacks must not mark a section complete if they raise.
    - `save()` verifies that every required section/group in the profile is complete, lists missing sections otherwise, and calls `DocumentSession.save()` exactly once.
    - `verify()` runs generic `DocumentSession.verify()` first, then the profile-aware `AlnickoReportVerifier`, and returns one merged `dict[str, bool]`.
  - Add `alnicko_reports/section_mixins.py` with small capability bases consumed by final leaf classes. Their methods look up headings, numbers, and order from the builder's skeleton profile:
    - `IntroductionSectionMixin`: `add_introduction(text)` adds the profile introduction heading and justified paragraphs.
    - `PurposeSectionMixin`: `add_purpose(text)` adds the profile purpose-of-document section and justified paragraphs.
    - `ReferencesSectionMixin`: `add_references(hubstaff_task_url, references=(), *, client_facing=False)` adds the profile references section and a numbered link list. Require a non-empty Hubstaff task URL and always include the Hubstaff task link. Render entries as `Short label - [link]`, reject raw URL strings used as labels, and when `client_facing=True` omit links for internal entries while keeping names/descriptions.
    - `GlossarySectionsMixin`: `add_abbreviations_and_acronyms(entries)` and `add_definitions(entries)` validate term/definition pairs, reject empty values and terminal periods, and add captionless glossary tables through `ReportContentWriter`. The first glossary subsection opens the profile's parent glossary heading once; later subsections reuse it. Order and duplicate/call rules follow the profile, and `save()` requires the profile's glossary group to have at least one valid subsection, matching the existing policy.
    - `ReportResultsSectionMixin`: `add_report_results(build)` adds the profile's free-form report-results heading and calls `build(content: ReportContentWriter)` so arbitrary results content stays house-styled. The heading/title comes from the skeleton profile, not a per-call override, so numbering and verification remain centralized.
    - `ConclusionsSectionMixin`: `add_conclusions(text, verification_conclusions)` adds the profile conclusions heading plus justified paragraphs and, when the profile declares it, the verification-conclusions subsection.
    - `DesignInputSectionMixin`: `add_purpose_scope_objective(text)`, `add_background(text)`, and `add_requirements(build)` provide the CD design-input sections. `add_requirements` uses the same house-styled callback pattern as report results for arbitrary tables, lists, and figures.
  - Add `alnicko_reports/alnicko_report_builder.py` with final class `AlnickoReportBuilder`, composing `ReportBuilder` with `IntroductionSectionMixin`, `PurposeSectionMixin`, `ReferencesSectionMixin`, `GlossarySectionsMixin`, `ReportResultsSectionMixin`, and `ConclusionsSectionMixin`, and binding `STANDARD_REPORT_EN`. It exposes only those section methods and does not expose design-input methods or a raw `DocumentBuilder`.
  - Add `alnicko_reports/canyond_dev_report_builder.py` with final class `CanyondDevReportBuilder`, composing `ReportBuilder` with `IntroductionSectionMixin`, `DesignInputSectionMixin`, `ReferencesSectionMixin`, and `GlossarySectionsMixin`, and binding `CD_DESIGN_INPUT_REQUIREMENTS`. It exposes only its design-input section methods and no results/conclusions methods.
  - Add `alnicko_reports/factory.py` with `AlnickoReportBuilderFactory`:
    - `report_types` is a class-level registry mapping report-type keys to a small immutable registration containing the final builder class and skeleton profile: `"alnicko_report"` → `AlnickoReportBuilder` + `STANDARD_REPORT_EN`, `"canyond_dev_report"` → `CanyondDevReportBuilder` + `CD_DESIGN_INPUT_REQUIREMENTS`, and later `"alnicko_report_uk"` → `AlnickoReportBuilder` + `STANDARD_REPORT_UK`. Store classes/registrations, never instantiated builders.
    - `@classmethod create(cls, report_type, document_id, *, timeout=30, executable=None)` validates the non-empty report-type key before any remote call, opens the document with `DocumentSession.open(document_id, timeout=timeout, executable=executable)` (read-only), and returns a fresh builder instance bound to that session and the registered skeleton profile. Unknown keys raise `AlnickoReportError` listing available report-type keys.
    - `@classmethod create_from_session(cls, report_type, session)` performs key resolution and returns a fresh builder around the supplied session for tests or callers that already opened one. It performs no remote call and no save/copy.
    - Registration of a localized or new family is a new skeleton profile/registration; a sibling leaf class is added only when the section method set differs. No base method changes are needed.
* **Operational Constraints:** Section text is supplied by the caller; the package never invents prose. Never rebuild or edit the title page, front matter, headers, footers, dropdowns, or Contents. Never call `TemplateInserter` or any copy operation automatically from builder methods, factory creation, or `save()`. The factory takes an explicit report-type key; it does not infer a builder from the template title. On authentication failure, stop and report manual authorization guidance; never invoke `gwscli auth login`.

#### Step 7: Implement `TemplateMap` and `TemplateInserter`
* **Objective:** Resolve company template names safely and expose template insertion as an explicit copy-to-new-document operation separate from builder creation.
* **Implementation Details:**
  - Add `alnicko_reports/template_map.py` with `TemplateMap` loading the flat JSON map from package resource `alnicko_reports/references/templates.json` via `importlib.resources`, with an optional explicit path for tests.
  - Validate that the JSON is a flat object of non-empty string names to non-empty string IDs, reject duplicate keys, and expose `resolve(name) -> str` and `names() -> tuple[str, ...]`. Missing names raise `AlnickoReportError` listing available names. Provide `TemplateMap.default()`.
  - Add `alnicko_reports/template_inserter.py` with `TemplateInserter(template_map, copier=None, *, timeout=30, executable=None)`.
  - `TemplateInserter.insert(template_name, title, parent_id) -> CopiedDocument` validates non-empty title and parent ID, resolves the exact template name through `TemplateMap`, then calls the generic `DocumentCopier.copy_file(template_id, title, parent_id=parent_id)`. Return the `CopiedDocument` directly to the caller; do not open the session or save inside `insert()`.
  - Keep template insertion independent from builder selection: the caller passes `copied.document_id` and the matching report-type key to `AlnickoReportBuilderFactory`. Document the pairing in `SKILL.md` and tests.
  - Remove the stale `google-docs-report/references/templates.json` only after the new package map is written and validated; keep a single source of truth in the package.
* **Operational Constraints:** Copying is an explicit remote write performed only by `insert()`. Require an explicit `parent_id` so copies do not land in an arbitrary Drive root. Keep template IDs and names out of `gwscli-wrapper`. Never run authentication automatically.

#### Step 8: Implement `AlnickoReportVerifier`
* **Objective:** Verify that the saved body follows the selected template skeleton and house formatting after read-back.
* **Implementation Details:**
  - Add `alnicko_reports/verifier.py` with `AlnickoReportVerifier(builder)` running after the generic verifier has populated `session.last_snapshot`. It reads expected headings, order, levels, and required section kinds from `builder.skeleton`, so the same verifier handles standard reports and CD design input requirements.
  - Return boolean checks for at least:
    - Required section headings present in the profile's expected order and using real `HEADING_1`/`HEADING_2` styles.
    - Heading numbering uses a trailing dot on every numbered level and no heading uses `TITLE` style except the preserved title page.
    - Required section content blocks from the profile are present after the regeneration point: paragraph sections, references section, captionless glossary tables, free-form results/requirements blocks, and conclusions/verification conclusions where the profile declares them.
    - Caption paragraphs read back with bold label-only styling, non-italic description, expected alignment, and zero indents where the snapshot exposes run/paragraph style values.
    - Glossary tables have no header styling, no caption block immediately before them, and expected first-column emphasis where readable.
  - Keep checks robust when snapshot style fields inherit from named styles; if a property cannot be proven from the snapshot, rely on deterministic request-compilation unit tests rather than guessing. Return a flat `dict[str, bool]`.
* **Operational Constraints:** Verification is read-only. Never auto-correct or rewrite the document during verification. Report failed check names clearly to the caller.

#### Step 9: Update package and skill documentation
* **Objective:** Make the new package and factory/builder API discoverable and keep the generic skill free of company policy.
* **Implementation Details:**
  - Write `alnicko-reports/SKILL.md` with installation order, package layout, factory API, leaf builder methods and template-family coverage, skeleton profiles/localization, section behavior, template insertion sequence (copy → `AlnickoReportBuilderFactory.create` → section methods → `save` → `verify`), failure behavior, and the extension recipe for adding a new skeleton profile/capability base/leaf builder.
  - Update `google-docs-report/SKILL.md` tooling layer to point to `alnicko_reports` and its builder factory instead of saying a wrapper is only planned; keep the rules there as the authoritative company rules and remove duplicate code guidance.
  - Update `gwscli-wrapper/gwscli-wrapper/SKILL.md` to describe only generic read/write, generic table capabilities including headerless tables, and `DocumentCopier`; remove glossary/Hubstaff company examples and state that consuming skills own company profiles.
* **Operational Constraints:** Do not alter the rule content of `google-docs-report` beyond the tooling pointer unless needed for consistency. Do not add company IDs or template maps to generic documentation.

#### Step 10: Add offline tests and verification hooks
* **Objective:** Cover the new boundaries without touching live Google services.
* **Implementation Details:**
  - Generic wrapper tests: `DocumentCopier` success/optional parent/errors/auth guidance; generic `add_table` default byte-identical shape and headerless/first-column behavior; verifier updated without glossary check.
  - Alnicko tests: `TemplateMap` load, validation, duplicate keys, unknown name listing; `TemplateInserter` resolution, required parent ID, fake copier invocation, no copy on construction; `HouseStyle` caption/table/glossary values; `ReportContentWriter` caption auto-numbering, glossary validation, no caption on glossary, headerless table block specs.
  - Skeleton/profile tests: exact EN, UK, and CD design input headings/order/numbering; trailing-dot validation; parent glossary group and subsection alternatives; profile missing-section rejection.
  - Builder tests: root order enforcement per skeleton, duplicate and missing-section rejection, callback failure leaves section incomplete, `save()` calls session save once, `verify()` merges generic and Alnicko checks; `AlnickoReportBuilder` full workflow including references, separate abbreviation/definition methods, report-results callback, and conclusions; `CanyondDevReportBuilder` full workflow including purpose/scope/objective, background, and requirements; method-availability checks proving each leaf lacks the other family's methods; UK profile reuse or sibling leaf behavior if implemented.
  - Factory tests: registry keys, unknown report type listing available keys, key validation before session open, `create()` opens one session and returns a fresh builder each call, two builders keep independent section/caption state, `create_from_session()` performs no remote call, and construction/copy is not triggered by builder creation.
  - Verifier tests use saved snapshots shaped for both profile families and cover heading/order/style, glossary captionless/headerless checks, and caption formatting.
  - Tests use fakes/mocks only and never call `gwscli` or Google Drive/Docs.
* **Operational Constraints:** Write tests as part of implementation, but do not run test commands, builds, or live verification unless the user explicitly asks for verification.

## Acceptance criteria

- `gwscli-wrapper` contains no `add_glossary_table`, glossary block type, `glossary_ok`, or Alnicko template/map data; it exposes a generic `DocumentCopier` and generic headerless table support with existing defaults preserved.
- `alnicko-reports` is an independent installable package whose `alnicko_reports` package imports `gwscli_wrapper` as a declared dependency and holds the company style, skeleton profiles, builder base/capability bases, final leaf builders, factory, section APIs, glossary behavior, verifier, template map, and `TemplateInserter`.
- `AlnickoReportBuilderFactory` maps report-type keys to final builder class + skeleton profile registrations without shared mutable builder state; `create(report_type, document_id)` returns a fresh builder for one document, and unknown report types fail before any remote call with available keys listed. Initial registry covers `alnicko_report` and `canyond_dev_report`, with localized standard-report support defined through the same `AlnickoReportBuilder` class bound to a UK skeleton profile.
- `AlnickoReportBuilder` exposes standard report methods (`add_introduction`, `add_purpose`, `add_references`, `add_abbreviations_and_acronyms`, `add_definitions`, `add_report_results`, `add_conclusions`); `CanyondDevReportBuilder` exposes design-input methods (`add_introduction`, `add_purpose_scope_objective`, `add_background`, `add_references`, `add_abbreviations_and_acronyms`, `add_definitions`, `add_requirements`); shared behavior lives in base/mixin classes and leaf builders expose only their applicable methods.
- Section APIs enforce fixed profile order, numbering, and localization; the report-results and requirements sections remain house-styled free-form callbacks; missing or out-of-order sections are rejected before save; `save()` is the only body-generation remote write.
- `TemplateInserter.insert(template_name, title, parent_id)` performs an explicit confirmed copy through the generic copier and returns `CopiedDocument`; document body generation remains a separate `AlnickoReportBuilderFactory.create(...) → section methods → save()` flow.
- Documentation in both skills reflects the generic-vs-Alnicko split and the factory/builder architecture; tests are added and left unrun unless explicitly requested.

## Rejected alternatives

- **Keep one fixed `AlnickoReport`/`ReportSkeleton` for every template:** the 78-template survey shows different section roles, counts, numbering, languages, and non-report layouts; a single fixed skeleton fails on most families.
- **Share one mutable builder instance per report type:** per-report section state and caption counters would leak between documents and make order validation unreliable. Store classes and create fresh instances.
- **Create one leaf class for every exact Drive template title:** duplicates identical method sets and ties classes to fragile titles/trailing spaces; exact names stay in `TemplateMap` and structural variants share a leaf plus skeleton profile. Add a leaf only when methods differ.
- **Put every section method in one base class:** templates would expose section methods they cannot use (for example CD design input would inherit report-results/conclusions methods), and order rules would become a pile of conditional checks. Use capability bases composed into final leaves.
- **Hard-code section numbers or labels inside shared methods:** CD design input numbers references at 4 and requirements at 6, while standard reports use 3 and 6; base methods must read the skeleton profile.
- **Keep glossary handling inside `gwscli-wrapper` and only add an Alnicko wrapper:** the generic package would carry company-specific block types and verification; moving the profile out keeps generic behavior reusable.
- **Put template lookup, copy, and builder selection in one Alnicko class:** generic copy behavior would be locked to Alnicko data, and copy/build lifecycle steps would be impossible to test and confirm separately. Keep `DocumentCopier`, `TemplateInserter`, and the builder factory separate.
- **Expose raw `DocumentBuilder` in results/requirements callbacks:** callers could bypass caption/glossary/table styling and reintroduce italic captions or captioned glossaries; the content writer is the controlled authoring surface.

## Open questions and risks

- Confirm the two method-list assumptions from the handoff: `add_purpose` is needed for the standard Alnicko report profile (template section `2. Purpose of the document`), and `add_requirements` is needed for CD design input requirements (template section `6. Requirements`). Also confirm that normalized names such as `add_purpose_scope_objective`, `add_report_results`, and `add_conclusions` are acceptable public method names.
- Confirm what `CanyondDevReportBuilder` must cover: the two numbered `CD_Design input requirements` templates, or also the legacy unnumbered `Template_Canyon_Design Input Requirements` with a different section order. The plan currently targets the numbered CD templates; the legacy one would need a separate skeleton profile/leaf.
- Confirm whether the localized Ukrainian `IA_Report` templates should be registered in the initial implementation or only supported by the profile architecture. They have the same method set as standard reports but localized headings and section titles.
- Confirm how the factory should relate to the template map: currently the caller chooses the report-type key explicitly, so a mismatched template/builder pair is only caught by verification after save. A future lookup from exact template name/survey metadata to report-type key could reduce this risk without changing `templates.json`.
- The initial registry cannot cover all 78 mapped templates. Tech tasks, test plans, client summaries, IS reports, legacy customer reports, and contract/terms templates need additional profiles/leaf builders; workbooks, meeting notes, work plans, backlogs, and blank forms likely need dedicated APIs (for example multi-tab workbook handling) or remain copy-only. Confirm priority and required method lists for the next families.
- `TF_SonoTherm_Report` lacks the `6.1. Verification conclusions` subsection, and several templates contain empty or duplicated heading artifacts; profiles should declare optional sections and the verifier must tolerate harmless template artifacts after body regeneration.
- Whether CD design input requirements and other divisions use the same Alnicko house style profile (captions, table styling, glossary styling) as standard reports; the plan assumes one shared `HouseStyle`, with a profile override available later if a division differs.
- The copied document preserves a static table of contents; the Docs API cannot refresh it, so old TOC entries remain until refreshed in the Docs UI.
- Title-page fields, reviewer names, and dropdown selections are not filled by this wrapper; they remain outside the body-regeneration contract.
- Reverse glossary coverage (finding every abbreviation used in prose) is not reliably automatable; the wrapper can validate glossary entries and presence of glossary terms, while the manuscript-wide bidirectional check remains a reviewer step.
- ID drift in the template map is possible if templates are moved, renamed, or trashed; map rebuild is a manual maintenance operation. Two duplicate-title candidate groups from the structure survey still await user confirmation.
