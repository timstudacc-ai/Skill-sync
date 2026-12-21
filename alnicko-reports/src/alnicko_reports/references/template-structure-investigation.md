# Alnicko FW/SW Template Structure Investigation

- Source Drive folder: `1x8znYoIf-FPCar2EVi8wsHwk3_EzwZi4`
- Mapped templates: **78**
- Structure data: `template-structures.json`
- Template map: `templates.json`
- Read-only investigation; no Drive documents were modified.

## Conclusion

A single free-form fifth section cannot cover all FW/SW templates. The mapped set contains reports that follow the standard six-section skeleton, a Ukrainian-localized standard report, reports with duplicated/empty headings, and many non-report templates with a different section count, section 5 meaning, or report body position (for example section 3, 5, 6, 7, 9, or unnumbered headings). Several templates have no numbered section 5 at all. A template-profile or variant mechanism is therefore required instead of one fixed section-5 hook.

## High-level structure families

| Family | Count |
| --- | ---: |
| `backlog` | 2 |
| `blank_form` | 2 |
| `blank_template` | 3 |
| `client_summary` | 4 |
| `design_input_requirements` | 3 |
| `fw_sw_workbook` | 5 |
| `generic_template` | 2 |
| `meeting_notes` | 6 |
| `report` | 9 |
| `speck_design_report` | 2 |
| `standard_report_en` | 21 |
| `standard_report_uk` | 2 |
| `tech_task` | 10 |
| `terms_of_reference` | 1 |
| `test_plan` | 3 |
| `test_report` | 1 |
| `work_plan` | 2 |

## Template-by-template heading investigation

### `backlog`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CD_SW/FW_Backlog_(Vert) | `1vm8VpE8ous234hdGkFO7MMxr3X4quUUHkT9-I_rB8iU` | `nonstandard` | none | `TITLE: <Project name> → SUBTITLE:  → SUBTITLE: <Document name> → SUBTITLE:  → HEADING_1: 1. Backlog` — no_section_5_structure |
| Template Canyon Backlog | `1RhSzrjAUEBsQ8wQm-9wMGfHz8SAsQbOTxfoBF42jono` | `nonstandard` | none (5th H1: 'Backlog') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Definitions and Abbreviations → HEADING_1: References → HEADING_1: In Progress → HEADING_1: Backlog → HEADING_1: Done → HEADING_1: Reasons for falling behind schedule` — no_numbered_section_5; fifth_level1_heading='Backlog' |

### `blank_form`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CU_Blank form_(Vert)  | `12Us9GbMH9zRVvxVxbNKIQM4SKzwBJHl62wnOE-IpgMY` | `nonstandard` | none | `TITLE: <Назва документа>` — no_level1_headings; no_section_5_structure |
| Копия Копия CU_Blank form_(Vert)  | `1JXGTPVGnUIe6bFZPHVDqU5Xezyb3RSo_dWYBeAie5sQ` | `nonstandard` | none | `TITLE: <Назва документа>` — no_level1_headings; no_section_5_structure |

### `blank_template`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| AL_(Пустой) | `1E_UD6c0ZvGASeO5dN-lMozO4eIEwnqiEw6SsIVaTqO0` | `nonstandard` | none | `TITLE: Document name → HEADING_1: Introduction` — no_section_5_structure |
| CD_(Пустой) | `1Kf3ZjcU2GphTPCaU4xt0xO3FxbUPl2s-xznBJvZEVCg` | `nonstandard` | none | `TITLE: Document name → HEADING_1: Introduction` — no_section_5_structure |
| CD_Пустой шаблон | `1P8_vQ_GYT49YUmRHSH2AK8Vax-6PTiNrKY72jhX2cb8` | `nonstandard` | none | `TITLE: <Project Name> → SUBTITLE: <Document name> → HEADING_1: 1. Xxx` — no_section_5_structure |

### `client_summary`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| AL_Client Summary_(Vert) | `1NR4MrnEj7NpFirYxdjfSIkB6tEFGBAWn_uwjyXuC-go` | `nonstandard` | 5. Контент документа | `TITLE: From Client Summary → HEADING_1: 1. Project Info Table → HEADING_1: 2. References → HEADING_1: 3. Abbreviations, acronyms and definitions → HEADING_2: 3.1. Abbreviations and acronyms → HEADING_2: 3.2. Definitions → HEADING_1: 4. Развитие проекта → HEADING_1: 5. Контент документа` — section_5_is_not_report_results='5. Контент документа' |
| CD_Client Summary_(Vert) | `1OETn6MWnLMXJiI9IesexyuoOxiQ5jZ0NVVPF0-DoSWQ` | `nonstandard` | 5. Контент документа | `TITLE: From Client Summary → HEADING_1:  → HEADING_1: 1. Project Info table → HEADING_1: 2. References → HEADING_1: 3. Abbreviations, acronyms and definitions → HEADING_2: 3.1. Abbreviations and acronyms → HEADING_2: 3.2. Definitions → HEADING_1: 4. Развитие проекта → HEADING_1: 5. Контент документа` — empty_heading_elements (1): HEADING_1; section_5_is_not_report_results='5. Контент документа' |
| CD_Client summary_(Vert) | `1LwdO7BlRJbVtf_9K6VwNBvX7t2Sl-LavQtgMmO8euok` | `nonstandard` | 5. Контент документа | `TITLE: <Project name> → SUBTITLE: From client summary → HEADING_1: 1. Project Info Table → HEADING_1: 2. References → HEADING_1: 3. Abbreviations, acronyms and definitions → HEADING_2: 3.1. Abbreviations and acronyms → HEADING_2: 3.2. Definitions → HEADING_1: 4. Развитие проекта → HEADING_1: 5. Контент документа` — section_5_is_not_report_results='5. Контент документа' |
| Template_Canyon_Client Summary | `1AS9PwymuFnxwyHstPpiZRo7mKgBBzVeJ7QVzmGoVW1M` | `nonstandard` | none (5th H1: 'Project progression') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Definitions and abbreviations → HEADING_1: References → HEADING_1: Project info table → HEADING_1: Project progression → HEADING_1: Document content` — no_numbered_section_5; fifth_level1_heading='Project progression' |

### `design_input_requirements`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CD_Design input requirements  | `1X6vIOS9gvRe2JXBWcIzUnSXH87imEG60DH38gPMoM3Q` | `nonstandard` | 5. Abbreviations, acronyms and definitions | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose/ Scope/ Objective → HEADING_1: 3. Background → HEADING_1: 4. References → HEADING_1: 5. Abbreviations, acronyms and definitions → HEADING_2: 5.1. Abbreviations and acronyms → HEADING_2: 5.2. Definitions → HEADING_1:  → HEADING_1: 6. Requirements` — empty_heading_elements (1): HEADING_1; section_5_is_not_report_results='5. Abbreviations, acronyms and definitions' |
| CD_Design input requirements_(Vert) | `1hzdi4UP1Gy1g-9otO6DaJONFjr-JpyXOlYGktQspjHU` | `nonstandard` | 5. Abbreviations, acronyms and definitions | `TITLE: <Project name> → SUBTITLE: <Document name> → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose/ Scope/ Objective → HEADING_1: 3. Background → HEADING_1: 4. References → HEADING_1: 5. Abbreviations, acronyms and definitions → HEADING_2: 5.1. Abbreviations and acronyms → HEADING_2: 5.2. Definitions → HEADING_1: 6. Requirements` — section_5_is_not_report_results='5. Abbreviations, acronyms and definitions' |
| Template_Canyon_Design Input Requirements | `1-2zJiW2JgUi2RpJ2rDBJH4rziiLZb2h-IAmtq5nbojk` | `nonstandard` | none (5th H1: 'Requirements') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Purpose / Scope / Objective → HEADING_1: Background → HEADING_1: References → HEADING_1: Requirements` — no_numbered_section_5; fifth_level1_heading='Requirements' |

### `fw_sw_workbook`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| AL_FW/SW Workbook | `1O_IZsDArIN59UmEYRZjGHpsbftMX_GQnqLTDp4yOlsc` | `nonstandard` | none | `tab 0 ('Backlog') → TITLE: Backlog → TITLE:  → tab 1 ('Workbook') → TITLE: Workbook → TITLE:  → HEADING_1: 2025-00-00 Title` — multi_tab (2 tabs); no_section_5_structure |
| CD_FW/SW Workbook | `1PRgaCZz8EPRthXkRxeEl6MJFDWNQICWh2NLCAyIN4pY` | `nonstandard` | none | `tab 0 ('Backlog') → TITLE: Backlog → TITLE:  → tab 1 ('Workbook') → TITLE: Workbook → TITLE:  → HEADING_1: 2025-00-00 Title` — multi_tab (2 tabs); no_section_5_structure |
| CM_FW/SW Workbook | `1Zi_Bvz7un9Sg07vIN6CHqjZ4IKglunsoCtWrqyNrPiE` | `nonstandard` | none | `tab 0 ('Backlog') → TITLE: Backlog → TITLE:  → tab 1 ('Workbook') → TITLE: Workbook → TITLE:  → HEADING_1: 2025-00-00 Title` — multi_tab (2 tabs); no_section_5_structure |
| GT_FW/SW Workbook | `1iveoL8teJZIXYUbTpaJixwWIAsM_vt78SupYvgZ6UfE` | `nonstandard` | none | `tab 0 ('Backlog') → TITLE: Backlog → TITLE:  → tab 1 ('Workbook') → TITLE: Workbook → TITLE:  → HEADING_1: 2025-00-00 Title` — multi_tab (2 tabs); no_section_5_structure |
| TF_FW/SW Workbook | `1V0nUaw8kNcOlq0MZK66CxcAVmPavhqULbht2TpaD7Do` | `nonstandard` | none | `tab 0 ('Backlog') → TITLE: Backlog → TITLE:  → tab 1 ('Workbook') → TITLE: Workbook → TITLE:  → HEADING_1: 2026-01-01 Title` — multi_tab (2 tabs); no_section_5_structure |

### `generic_template`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| Sensars Template Doc (horiz) | `1YX4jRgitRuc5QrcMuZYsQtB1akDNubliucm0n2w43NE` | `nonstandard` | none | `TITLE: Document Name → HEADING_1: 1. Title → HEADING_1: 2. Title` — no_section_5_structure |
| Sensars Template Doc (vert) | `1QhHjUFb_0o8LXO2rvLgPpkF-IIhb2Q9ZX2pfh7LFG6E` | `nonstandard` | none | `TITLE: Document Name → HEADING_1: 1. Title → HEADING_1: 2. Title` — no_section_5_structure |

### `meeting_notes`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| AL_Meeting notes_Date_(Vert) | `1WWjUJJjmcDXyrKp744FHrXak0qt87xZDQzt_TnBhghU` | `nonstandard` | none | `TITLE: Document name → TITLE:  → HEADING_1: Meeting notes → HEADING_3: Date of meeting: dd Month abbreviation yyyy → HEADING_3: Date of meeting:  dd Month abbreviation yyyy → HEADING_3: Date of meeting: dd Month abbreviation yyyy → HEADING_3: Date of meeting: dd Month abbreviation yyyy` — no_section_5_structure |
| CD_Meeting notes_<Date>_(Vert) | `1_aQTpZk7IkK_lJl0iDTOa0zyMx3C8WzKDLzDRL4oWiw` | `nonstandard` | none | `TITLE: Document name → TITLE:  → HEADING_1: Meeting notes → HEADING_3: Date of meeting: dd Month abbreviation yyyy → HEADING_3: Date of meeting: dd Month abbreviation yyyy → HEADING_3: Date of meeting: dd Month abbreviation yyyy → HEADING_3: Date of meeting: dd Month abbreviation yyyy` — no_section_5_structure |
| CD_Meeting notes_<date>_(Vert) | `111PZtqeoj0kZMeUDZlabeKftsOliLFzS8dcp7PMnm5w` | `nonstandard` | none | `TITLE: <Project name> → SUBTITLE: <Document name> → HEADING_1:  → HEADING_1: Meeting notes → HEADING_3: Date of meeting: <dd Month abb yyyy> → HEADING_3: Date of meeting: <dd Month abb yyyy> → HEADING_3: Date of meeting: <dd Month abb yyyy> → HEADING_3: Date of meeting: <dd Month abb yyyy>` — empty_heading_elements (1): HEADING_1; no_section_5_structure |
| IA_Meeting notes_<Date>_(Vert) | `1nn_luuT80_JNa8RTp3hFRc-II3jOjvbG59vZT6DTSV8` | `nonstandard` | none | `TITLE: <Document Name> → TITLE:  → HEADING_1: Meeting notes → HEADING_3: Date of meeting: <dd Month abbreviation yyyy> → HEADING_3: Date of meeting: <dd Month abbreviation yyyy> → HEADING_3: Date of meeting: <dd Month abbreviation yyyy> → HEADING_3: Date of meeting: <dd Month abbreviation yyyy>` — no_section_5_structure |
| ST: SENSY_Meeting Notes_Template | `1dR0s_pv2RNpcpTinsZSbUaBjlsk02F21bpYexx9-3ec` | `nonstandard` | 5. Next Scheduled Meetings | `TITLE: Meeting Notes (dd Mon 2026) → HEADING_1: 1. Action Items and Next Steps from Previous Meeting → HEADING_1: 2. Executive Summary → HEADING_1: 3. Meeting Notes → HEADING_1: 4. Action Items → HEADING_1: 5. Next Scheduled Meetings` — section_5_is_not_report_results='5. Next Scheduled Meetings' |
| Template Canyon Meeting Notes_<date> | `1Pf9U54mgHi_IMePS_GlOVdLgvXdeZ43oPFlrtDa7aJY` | `nonstandard` | none | `TITLE: <PROJECT_NAME> → HEADING_1:  → HEADING_1: Meeting notes → HEADING_2: Date of meeting: <mm/dd/yy> → HEADING_2: Date of meeting: <mm/dd/yy> → HEADING_2: Date of meeting: <mm/dd/yy> → HEADING_2: Date of meeting: <mm/dd/yy>` — empty_heading_elements (1): HEADING_1; no_section_5_structure |

### `report`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| 1. Копия CM (Respire)_Report_(Vert) | `1mxTJYYCdAS9ZLg1X9JFcLTc_lfMtYcVdpF1f996ioDM` | `standard_report_en` | 5. Report results | `TITLE: <Document Name> → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| 2. Копия CM (Respire)_Report_(Vert) | `1U2fRTLbEZNrH5NakOCxVj4EmnzMRjrSsXCA3o7kLQL4` | `standard_report_en` | 5. Report results | `TITLE: <Document Name> → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| 3. Копия CM (Respire)_Report_(Vert) | `1rvxEmnEJuY4_r2zLBgB69wn70tAQ2NHyczQIx2FMwj0` | `standard_report_en` | 5. Report results | `TITLE: <Document Name> → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| AL: Report_(Vert) | `1H5vszdNNunGChWisOtafbJxkkW6b4MfSahfUYidg_KI` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| AL_No logo_(Horiz) | `1AqXmrKV-8aWShch1mARiV8ArbfIJfjoc1Jt2XPlB35U` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| AL_No logo_(Vert) | `1E8XUjZmmn3LlNTGtr0ls9PQ6-PXxEKrot7rZu1W-S_4` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| AL_Report_(Horiz) | `1nl3t8lxB1OmnbybvXcSWN1UC9ozleIa10neyN143u3g` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| AL_Report_(vert)_v2.0 | `1fBCnErCpYjFPJ0n6IiC0uMORNgRGaaPbHW-CSFASTHI` | `nonstandard` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| CD: Report_(Vert)  | `1VSVW80t67nVlewMvB2Wr0O5oyDMI1U9PGJTPxzRVc8w` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| CD_No logo_(Vert) | `157NdOXApUiK-yHa57Cni81hv9BI_0G8L5z3tNXgh_ik` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (2): HEADING_1, HEADING_1 |
| CD_Report | `1R_OIVQqD_1arYPH67EwFK0LZpDhvciAJS8hGr-Ko2VI` | `standard_report_en` | 5. Report results | `TITLE: Project Name → SUBTITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| CD_Report_(Horiz) | `1Xux3qzD4LuAlUqUfp1vyHfi3xY__SmmSdwa22uaVBhY` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — duplicate_title_resolution: More recently modified of two exact-title docs (modified 2026-10-29 vs 2024-09-24); newer structure matches standard skeleton more closely. |
| CM: Report_(Vert) | `1yA8zBJSoUlf3F02AOMevZGN1Xh2YdetYbH9kU3mcZNM` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| CM_Report_(Horiz) | `1Yq6s-4MYtYAPTcKoQcVsC6nEVS533qB0iiUNekt196A` | `standard_report_en` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| GT_Report_(Horiz) | `16sNtgAcv-U7Lg8D7R7vPsmH-5Y1DRd5WTtqNQiTjSi8` | `standard_report_en` | 5. Report results | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| GT_Report_(Vert) | `19nXh-Uw-fEQ4je_MDdZ35RpAW5IHGrxUIs3Tp5pr_X8` | `standard_report_en` | 5. Report results | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| IA_Report_(Horiz) | `1fccnoikjw-xxpSSduYWMATIwU3YR1drV2YH2WYKVJ78` | `standard_report_uk` | 5. Результати звіту | `TITLE: <Назва документа> → HEADING_1: 1. Вступ → HEADING_1: 2. Мета документа → HEADING_1: 3. Посилання → HEADING_1: 4. Скорочення, абревіатури та визначення → HEADING_2: 4.1. Абревіатури та скорочення → HEADING_2: 4.2. Визначення → HEADING_1: 5. Результати звіту → HEADING_1: 6. Висновки → HEADING_2: 6.1. Висновки з верифікації` |
| IA_Report_(Vert) | `1qrXAe6BZvx4cY3W_b07yAb5UYcpT7jeAeLbE7VuJ8XY` | `standard_report_uk` | 5. Результати звіту | `TITLE: <Назва документа> → HEADING_1: 1. Вступ → HEADING_1: 2. Мета документа → HEADING_1: 3. Посилання → HEADING_1: 4. Скорочення, абревіатури та визначення → HEADING_2: 4.1. Абревіатури та скорочення → HEADING_2: 4.2. Визначення → HEADING_1: 5. Результати звіту → HEADING_1:  → HEADING_1: 6. Висновки → HEADING_2: 6.1. Висновки з верифікації` — empty_heading_elements (1): HEADING_1 |
| IS_Report | `1GWoKb-Ie3WFIGlwtoWeRLDYUWiTyqOeUQuGjw1BTRGs` | `nonstandard` | 5. Research / Report Body | `HEADING_1: 1. Document Overview and Scope → HEADING_2: 1.1 Document Overview → HEADING_2: 1.2 Document Goals and Objectives → HEADING_1: 2. Project Overview → HEADING_2: 2.1 Project Description → HEADING_1: 3. Abbreviations, Acronyms and Definitions → HEADING_2: 3.1 Abbreviations and Acronyms → HEADING_2: 3.2 Definitions → HEADING_1: 4. Reference Documents → HEADING_2: 4.1 External → HEADING_2: 4.2 Internal → HEADING_1: 5. Research / Report Body → HEADING_2: 5.1 Research Header → HEADING_1: 6. Summary → HEADING_1: 7. Next Steps` — section_5_title_not_report_results='5. Research / Report Body' |
| IS_Report_(Vert) | `1HA5vRdwJCJg1gEec9V8cOenx3F0I-6NNP4gIt36swyA` | `nonstandard` | 5. Research / Report Body | `HEADING_1: 1. Document Overview and Scope → HEADING_2: 1.1 Document Overview → HEADING_2: 1.2 Document Goals and Objectives → HEADING_1: 2. Project Overview → HEADING_2: 2.1 Project Description → HEADING_1: 3. Abbreviations, Acronyms and Definitions → HEADING_2: 3.1 Abbreviations and Acronyms → HEADING_2: 3.2 Definitions → HEADING_1: 4. Reference Documents → HEADING_2: 4.1 External → HEADING_2: 4.2 Internal → HEADING_1: 5. Research / Report Body → HEADING_2: 5.1 Research Header → HEADING_1: 6. Summary → HEADING_1: 7. Next Steps` — section_5_title_not_report_results='5. Research / Report Body' |
| TF: Respire_Report_(Horiz) | `1cDk94lYwnKb5b0zFf_wPm4Ku-uZVQWZYdzGU9AtOpbU` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| TF: Respire_Report_(Vert) | `1R-ftZP7iUqU4qd3BeUWFtMTiPsoVsQdsBYJ5P9kL8e4` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| TF_Report_(Horiz) | `1A_CnG2Pj17a-hI8iM21NPr0DLxjMRKE53rS83k2R9hU` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` |
| TF_Report_(Vert) | `1ICCistf2b6FMB9oEU_vbW3GXIc4aLIwWWzJ6aGV0WHw` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| TF_SonoTherm_Report (Horiz) | `1jdczJyooWWL31BthjEXh-7b_LbRqbP1ruv0O-zlOdbY` | `nonstandard` | 5. Report results | `TITLE: Document Name → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions` |
| TF_SonoTherm_Report (Vert) | `1XtcqS1xyyI_mequR5-6Rm_ODPXVG2aQG8q_Ca2GYIPc` | `nonstandard` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1: 6. Conclusions` |
| Template GlinTech Report Vert | `1KnEODCy7-e9qOjyytffdl0sDHu19DSPfpZ5pkb-wIUA` | `nonstandard` | none | `TITLE: DocumentName<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. References → HEADING_1: 3. Report` — no_section_5_structure |
| Template TechFlex_Report | `1XQH73FNTyah4bzXh5tRbzwY1QyzzQmKBzuMbcd7m28k` | `nonstandard` | none (5th H1: '4. Conclusions') | `TITLE: Document Name<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. References → HEADING_1: 3. Report → HEADING_1: 4. Conclusions` — no_numbered_section_5; fifth_level1_heading='4. Conclusions' |
| Template ValiTech_Report Vert | `1TTsRAi0GYBTnDe9TTGX2ZOW8-lzNVzmLOKbQmZGYKCo` | `nonstandard` | none (5th H1: '4. Conclusions') | `TITLE: Document Name<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. References → HEADING_1: 3. Report → HEADING_1: 4. Conclusions` — no_numbered_section_5; fifth_level1_heading='4. Conclusions' |
| Template_Canyon_Report | `1M5NhA61xoKTIqIJWVe8BHLZf2ZC-QY49Z9UO1e2CDSE` | `nonstandard` | none (5th H1: 'Report') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Description → HEADING_1: Definitions and abbreviations → HEADING_1: References → HEADING_1: Report → HEADING_1: Conclusions` — no_numbered_section_5; fifth_level1_heading='Report' |
| VT_Report_(Horiz) | `1YHtJt1gkbg8aoukq4laeheR97ZcMRWupve-egfTVZI0` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions` — empty_heading_elements (1): HEADING_1 |
| VT_Report_(Vert) | `1QOTVeOdXrmE3UWjaaQsXSLNkoMTj8v8nUOqXCBexuUI` | `standard_report_en` | 5. Report results | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Report results → HEADING_1:  → HEADING_1: 6. Conclusions → HEADING_2: 6.1. Verification conclusions → HEADING_1: ` — empty_heading_elements (2): HEADING_1, HEADING_1 |

### `speck_design_report`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CM: SpeckDesig _Report_(Horiz) | `1919CN-iqgo_kt9pLptCX7fc_1MsWpAiqPYn1uoDmJRo` | `nonstandard` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Description → HEADING_1: 2. Definitions, Acronyms and Abbreviations → HEADING_1: 3. References → HEADING_1: 4. Test Equipment → HEADING_1: 5. Report results` — section_5_is_not_report_results='5. Report results' |
| CM: SpeckDesig _Report_(Vert) | `1-vffZAwf3zgOL8uTWCEEPtf_Dr3O9tpSTkb_WCrUffg` | `nonstandard` | 5. Report results | `TITLE: Document name → HEADING_1: 1. Description → HEADING_1: 2. Definitions, Acronyms and Abbreviations → HEADING_1: 3. References → HEADING_1: 4. Test Equipment → HEADING_1: 5. Report results` — section_5_is_not_report_results='5. Report results' |

### `tech_task`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| AL_Tech Task_(Vert) | `1BXJlQzQ4S0Sc2N5MXYfj3soGLWkHMdB5MPvc7zrrs2Q` | `nonstandard` | 5. Designation of development | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |
| CD_Tech Task_(Vert) | `1QX6nje63mTgW1xQ34Eo0V3gZZfnXbFhFF_4quoeboZ4` | `nonstandard` | 5. Designation of development | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |
| GT_Tech Task_(Vert) | `130gpE_KCjjqCWWS45kDdO82UrmFawHDr-gfjCFrVcwE` | `nonstandard` | 5. Designation of development | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |
| IA_Tech Task_(Vert) | `1JhPO7Oi4bhjgOeem6t3FqH-I5--0tvZMX8iDWAOKwpg` | `nonstandard` | 5. Designation of development | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |
| TF_Tech Task_(Vert) | `16x_K8QP8dPHSUxs5WBxzodrRQhNLDXqzB4mceHvYuOQ` | `nonstandard` | 5. Designation of development | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |
| Template GlinTech TechTask_ | `1ns6z0vh50S__cxrl1bD7m9FTkVpshtmKYhAMq2MZBJ8` | `nonstandard` | 5. References | `TITLE: Technical Task*task name*<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. Tech Task → HEADING_1: 3. Report Requirements → HEADING_1: 4. Definitions, Acronyms and Abbreviations → HEADING_1: 5. References` — section_5_is_not_report_results='5. References' |
| Template TechFlex Tech_Task | `1YKp0_fNStHah6qJkCLk86MBP3Ym8HCWg14BnhPYaqTo` | `nonstandard` | none (5th H1: '4. Report Requirements') | `TITLE: Document Name<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. References → HEADING_1: 3. Tech Task → HEADING_1: 4. Report Requirements` — no_numbered_section_5; fifth_level1_heading='4. Report Requirements' |
| Template ValiTech TechTask_ | `1--uwVsmxoj3QUkSizfw8T7_gaSkmDapcSxax-AOmEwM` | `nonstandard` | 5. References | `TITLE: Technical Task*task name*<inline_object> → HEADING_1: Document history → HEADING_1: 1. Description → HEADING_1: 2. Tech Task → HEADING_1: 3. Report Requirements → HEADING_1: 4. Definitions, Acronyms and Abbreviations → HEADING_1: 5. References` — section_5_is_not_report_results='5. References' |
| Template_Canyon_Tech Task | `1w5BDYoHIBkz3Fyp65BQ1Jrpehkvi57ftfumn4PWZSnI` | `nonstandard` | none (5th H1: 'Tech Task') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Description → HEADING_1: Definitions and Abbreviations → HEADING_1: References → HEADING_1: Tech Task → HEADING_1: Report Requirements` — no_numbered_section_5; fifth_level1_heading='Tech Task' |
| VT_Tech Task_(Vert) | `1Gy5e0I6C1qt_aHmKDKqvfkWKnPhXXZ2yIw-f-YzsDA0` | `nonstandard` | 5. Designation of development | `TITLE: Document Name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Designation of development → HEADING_1: 6. Technical Requirements` — section_5_is_not_report_results='5. Designation of development' |

### `terms_of_reference`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CD_Terms of reference <Тех. задание>_(Vert) | `1X6wvZXSyXbC8GPcE7dKnGerwFgdHr7oBXzJdApziEew` | `nonstandard` | none | `HEADING_1: Техническое задание (производство деталей /покрытие поверхности /покраска) → HEADING_2: <Деталь Наименование>` — no_section_5_structure |

### `test_plan`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CD_Test plan_(Horiz) | `140gwpOZOSTeWiK8-d-YAeMW8AeEGOLvgz2JMIaAmxBU` | `nonstandard` | 5. Equipment and/or tools used | `TITLE: Document name → TITLE:  → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Equipment and/or tools used → HEADING_1:  → HEADING_1: 6. Test plan` — empty_heading_elements (1): HEADING_1; section_5_is_not_report_results='5. Equipment and/or tools used' |
| CD_Test plan_(Vert) | `1ijTLJauLPlQ1Bzcqm6h8zOYJapCoyK02xYRYw7Yhxww` | `nonstandard` | 5. Test scope | `TITLE: <Project name> → SUBTITLE: <Document name> → HEADING_1: 1. Introduction → HEADING_1: 2. Purpose of the document → HEADING_1: 3. References → HEADING_1: 4. Abbreviations, acronyms and definitions → HEADING_2: 4.1. Abbreviations and acronyms → HEADING_2: 4.2. Definitions → HEADING_1: 5. Test scope → HEADING_1: 6. Equipment and/or tools used` — section_5_is_not_report_results='5. Test scope' |
| Template_Canyon_Test Plan | `1q3iIHfUGmYBt-zoy9MZO6daPcbzKCY7-nCpOJH3f9fk` | `nonstandard` | none (5th H1: 'Test Scope') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Purpose → HEADING_1: Definitions and Abbreviations → HEADING_1: References → HEADING_1: Test Scope → HEADING_1: Equipment and/or Tools Used` — no_numbered_section_5; fifth_level1_heading='Test Scope' |

### `test_report`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| Template_Canyon_Test Report | `1s7erfHNA4qMA-fUgQiKQ5RG0FCQpfqa1mrz8hRm_hW4` | `nonstandard` | none (5th H1: 'Test Scope') | `TITLE: <PROJECT_NAME> → HEADING_1: Document history → HEADING_1: Purpose → HEADING_1: Definitions and Abbreviations → HEADING_1: References → HEADING_1: Test Scope → HEADING_1: Test Conditions (if necessary) → HEADING_1: Equipment and/or Tools Used → HEADING_1: Test Articles / Items Tested → HEADING_1: Data / Test Results → HEADING_1: Deviations (if application) → HEADING_1: Conclusions → HEADING_1: Suggest Next Steps (if necessary)` — no_numbered_section_5; fifth_level1_heading='Test Scope' |

### `work_plan`

| Template | ID | Skeleton | Section 5 | Heading sequence and notes |
| --- | --- | --- | --- | --- |
| CD_Work plan | `1USrSjHEwGcjKVBWe5wDg8Uxon9kbRUTVcJWZ1WiMAUk` | `nonstandard` | none | `TITLE: Document name → TITLE:  → HEADING_1: Work plan → HEADING_3: Date: <dd Month abb yyyy> → HEADING_3: Date: <dd Month abb yyyy> → HEADING_3: Date: <dd Month abb yyyy> → HEADING_3: Date: <dd Month abb yyyy>` — no_section_5_structure |
| Template Canyon Work plan | `1CQOcYzqkueUogBTfmd6AUTRVuY4AajQC2inUIJ3fiiQ` | `nonstandard` | none | `TITLE: <PROJECT_NAME> → HEADING_1: Work plan → HEADING_2: Date: <mm/dd/yy> → HEADING_2: Date: <mm/dd/yy> → HEADING_2: Date: <mm/dd/yy> → HEADING_2: Date: <mm/dd/yy>` — no_section_5_structure |

## Duplicate-title handling and unresolved candidates

| Template name | Candidate ID | Selected | Why |
| --- | --- | --- | --- |
| CD_Report_(Horiz) | `1Xux3qzD4LuAlUqUfp1vyHfi3xY__SmmSdwa22uaVBhY` | yes | More recently modified of two exact-title docs (modified 2026-10-29 vs 2024-09-24); newer structure matches standard skeleton more closely. |
| CD_Report_(Horiz) | `1Uqxj0O690JDvt1XFGveqBp7W73jqxFJ2VQQ7E-08DRc` | no | More recently modified of two exact-title docs (modified 2026-10-29 vs 2024-09-24); newer structure matches standard skeleton more closely. |
| Копия CU_Blank form_(Vert)  | `1P7zk0RV_bJ8NhNEUajvA0xonB7WqwhexTFx4SO8fIBU` | no | Two exact-title docs; both are noncanonical 'Копия' copies of mapped 'CU_Blank form_(Vert) '. Excluded pending user confirmation. |
| Копия CU_Blank form_(Vert)  | `1Rucg5gXYPTxfDH-RwtsoWmWfRFDtylRkX7WjOf_Jtv0` | no | Two exact-title docs; both are noncanonical 'Копия' copies of mapped 'CU_Blank form_(Vert) '. Excluded pending user confirmation. |

## Excluded material observed during classification

- Department-specific folders and titled documents: HW, MD, QA, and Presentation templates were excluded. Archive folders and titles containing `архив` were excluded.
- Non-template root documents were excluded: HR verification requirements, Solar elements research, Alnicko Documentation Design Standard, PoC 2 Show-case scenario, template questions/survey, Insignis Syringe Driver report, and `ВЕРИФИКАЦИЯ ДОКУМЕНТОВ` instruction document.
- Example documents under `Примеры правильно оформленных и с ошибками документов` were excluded.
- Old-version documents whose titles contain `старая версия` were excluded.
- General/shared folders (`Общие`) were included where their entries are not archived, QA, or HW/MD; these are recorded with their folder path in `template-structures.json`.

## Notes for the next agent

- Do not model the suite as one fixed `5. Report results` block. Group templates by `skeleton` and `document_type` in `template-structures.json`.
- Standard English reports share the six-section skeleton but differ in harmless template artifacts: extra empty heading paragraphs, a duplicated `Report results` level-1 heading, and title/subtitle variants.
- `IA_Report_(Horiz)` and `IA_Report_(Vert)` are Ukrainian-localized standard reports: section 5 is `5. Результати звіту`, conclusions are `6. Висновки`, `6.1. Висновки з верифікації`.
- Non-report templates use different section roles: tech tasks put requirements at section 6; design input requirements put abbreviations at section 5 and requirements at section 6; test plans place scope/equipment at sections 5/6; client summaries place project progression/content at sections 4/5; IS reports place report body at section 5 (`5. Research / Report Body`) with seven sections; legacy `Template Canyon_*` and `Template GlinTech/ValiTech/TechFlex` templates use unnumbered or renumbered sections.
- Workbooks have two tabs (`Backlog`, `Workbook`) and only title/heading placeholders. Blank forms/templates have only a title or a single placeholder heading.
- Further design may need per-template-profile definitions for heading labels, numbering scheme, section roles, and whether body content should start from section 1 or another section.
