# Execution Plan: Alnicko FW/SW Template Map and Structure Survey

## Context and decisions

- Source of truth for company templates: Drive folder `https://drive.google.com/drive/folders/1x8znYoIf-FPCar2EVi8wsHwk3_EzwZi4?hl=ru` (folder ID `1x8znYoIf-FPCar2EVi8wsHwk3_EzwZi4`).
- Canonical map destination for the independent Alnicko package: `alnicko-reports/src/alnicko_reports/references/templates.json`. The existing `google-docs-report/references/templates.json` was built from the superseded folder `1CI-_KBcx2GXvxI5xXEVZqQgiD5hMVmvs`, so it must not remain as a competing source of truth.
- Map shape: flat UTF-8 JSON object `{ "<exact template name>": "<Drive file ID>" }`, sorted by key, with no wrapper metadata.
- Scope: all templates needed by FW/SW department members; include native Google Docs templates only. Exclude HW, MD, QA, and other department-specific templates, archive entries/folders, spreadsheets, `.drawio` files, and trashed items.
- Also survey each included template's body structure to see how section 5 is named and organized and whether the planned single free-form "Report results" section can cover all FW/SW template needs.
- Read-only on Google Drive/Docs throughout. If authentication fails, halt and report the exact failure; never run `gwscli auth login`. Do not modify template documents in Drive.

## Steps

#### Step 1: Check read-only tooling and authentication preconditions
* **Objective:** Confirm `gwscli` is runnable for read-only discovery/reading before changing any repository file.
* **Implementation Details:**
  - Verify `gwscli` is on `PATH` and note its version (for example `gwscli version`).
  - Use read-only commands only: `gwscli drive search_files`, `gwscli drive get_file_metadata`, and `gwscli docs read_doc` (or the generic wrapper read API). No `drive copy_file`, `drive create`, or `docs update_doc`.
  - If a command reports an authentication/access error, stop immediately and report the command and error text with instructions for manual authorization in the user's terminal.
* **Operational Constraints:** Never launch `gwscli auth login` from a script or automated workflow. Keep all commands non-destructive and output bounded (parse JSON with Python/jq and print summaries, not full folder dumps). Preserve existing repository changes.

#### Step 2: Enumerate and classify the real template folder tree
* **Objective:** Discover every direct child and relevant subfolder under the real template folder and separate FW/SW templates from other-department and archive material.
* **Implementation Details:**
  - List direct children with:
    `gwscli drive search_files --query "parentId = '1x8znYoIf-FPCar2EVi8wsHwk3_EzwZi4' and trashed = false"`
  - Parse the returned JSON and record each item's `id`, `name`, `mimeType`, and whether it is a folder. Do not add unsupported sorting flags.
  - For each folder child, list its children with the same `parentId = '<folder_id>'` query and recurse only as deep as needed to classify template ownership.
  - Identify and exclude folders/items clearly specific to other departments (for example `HW Templates`, `MD Templates`, `QA Templates`), archive folders/entries (names containing `архив`, `archive`, or equivalent), non-Docs files such as spreadsheets and `.drawio`, and trashed items.
  - Treat shared/general folders such as `Общие` and any ambiguous folder/name as candidates requiring explicit user confirmation; present the folder name, path, and candidate template names and ask which belong to FW/SW before adding them.
* **Operational Constraints:** Do not guess department ownership from a filename alone when the parent folder is unclear. Do not modify or trash any Drive items. Record the exact observed names and IDs; do not reuse entries from the stale map without matching them to the real folder.

#### Step 3: Build and validate the flat FW/SW template map
* **Objective:** Write a validated exact-name-to-ID JSON map for all confirmed FW/SW templates.
* **Implementation Details:**
  - Keep only native Google Docs templates (`mimeType == "application/vnd.google-apps.document"`) confirmed as FW/SW-required by Step 2.
  - Use the exact Drive title as the JSON key and the Drive file ID as the value. If two included templates share the same exact title, halt and ask the user how to resolve the duplicate rather than silently overwriting.
  - Build the map with a small Python script (or equivalent deterministic generation), sort keys, and write UTF-8 JSON with 2-space indentation and a trailing newline to `alnicko-reports/src/alnicko_reports/references/templates.json` (create the directory if needed).
  - Optionally spot-check IDs with `gwscli drive get_file_metadata --fileId <id>` read-only, especially if a candidate's folder classification is unusual.
  - Validate the written file with `python3 -m json.tool` or an equivalent schema check: every key and value is a non-empty string, no duplicate keys were silently dropped, and the file is a flat object.
  - Remove or replace the stale `google-docs-report/references/templates.json` only after the new map validates, so there is one canonical map in the repository.
* **Operational Constraints:** Do not include template IDs in `gwscli-wrapper`. Do not write entries for excluded departments, archives, or non-Docs files. Use exact names, never guessed names or partial matches. If no FW/SW templates are found or classification remains unresolved, stop and report instead of writing an empty or guessed map.

#### Step 4: Survey included FW/SW template structures
* **Objective:** Determine how FW/SW templates structure their bodies and whether one free-form fifth "Report results" section suffices for all of them.
* **Implementation Details:**
  - For each template in the map, run read-only `gwscli docs read_doc --documentId <template_id>` (or the generic read API) and parse `tabs[].documentTab.body.content` or legacy `body.content`.
  - Extract only structural metadata: top-level paragraph heading styles (`HEADING_1`, `HEADING_2`, etc.) and their heading text, count of tables/figures/section breaks, and the position of the first content heading after the template front matter.
  - For each template, record the sequence of section headings and specifically the heading used for section 5 (for example `5. Report results`, or any different template-specific title/numbering). Note any extra sections, missing standard sections, or subgroupings that differ from the standard Alnicko skeleton (`Document history → Verification → Contents → 1. Introduction → 2. Purpose → 3. References → 4. Abbreviations/Definitions → 5. Report results → 6. Conclusions → 6.1. Verification conclusions`).
  - Produce a concise comparison table for the final report: template name, ID, heading sequence, section 5 heading/title, whether it matches the standard skeleton, and notes on variations that might require distinct section APIs or section-profile variants.
  - State clearly whether the single free-form styled section 5 hook planned for `alnicko_reports` appears sufficient for all FW/SW templates, or list templates needing further design.
* **Operational Constraints:** Read-only only; never edit templates. Do not copy template prose, private content, names of people, or raw payloads into the report; include only structural headings and counts needed for the assessment. Keep output summarized. If reading a template fails due to permissions/auth, halt and report the failing template ID and error.

#### Step 5: Final validation and report
* **Objective:** Confirm the map and survey are complete and return a concise handoff-ready result.
* **Implementation Details:**
  - Re-check that the map file exists at `alnicko-reports/src/alnicko_reports/references/templates.json`, is valid flat JSON, and that every included template appears in the survey table.
  - Confirm excluded categories are absent by comparing the map against the classified folder listing from Step 2.
  - Confirm the stale map was removed/replaced and no unrelated repository files were changed.
  - Report: canonical map path, number of templates, included names/IDs, excluded department/archive groups, ambiguous choices resolved with the user, and the full structure-survey table with the section-5 sufficiency conclusion.
* **Operational Constraints:** Do not run builds, tests, or live writes. Validation commands are limited to read-only inspection and JSON syntax/schema validation. If any step was blocked, report exactly what was not completed and the failure reason.

## Acceptance criteria

- [ ] `alnicko-reports/src/alnicko_reports/references/templates.json` exists, is valid flat JSON mapping exact FW/SW template names to Drive IDs, and contains only native Google Docs templates required by FW/SW.
- [ ] HW/MD/QA and other-department templates, archives, spreadsheets, `.drawio`, and trashed items are excluded; ambiguous candidates were raised with the user rather than guessed.
- [ ] The stale `google-docs-report/references/templates.json` is no longer a competing canonical map.
- [ ] Every included template was read-only surveyed for its heading structure and section 5 naming; a summary table and explicit conclusion about free-form section 5 sufficiency are produced.
- [ ] Authentication failures were halted and documented; no `gwscli auth login` was invoked and no Drive content was modified.

## Fallback behavior

`ask_clarification` for ambiguous folder/template classification, duplicate titles, or unclear FW/SW ownership; `halt` and document for authentication/access failures or CLI failures. Do not guess template membership or IDs.

## Expected output

1. A validated flat template map at `alnicko-reports/src/alnicko_reports/references/templates.json` containing all confirmed FW/SW templates from folder `1x8znYoIf-FPCar2EVi8wsHwk3_EzwZi4`, with other-department templates and archives excluded.
2. A concise structure-survey report (in the final response and available for the Alnicko wrapper plan) listing each template's heading structure, section-5 title, deviations from the standard skeleton, and whether the single free-form results section suffices.
3. No remote writes and no builds/tests run.
