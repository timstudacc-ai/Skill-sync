---
name: vscode-profile-builder
description: Reads the installed VS Code extension inventory from .vscode/extensions/extensions.json, classifies extensions for a target development domain, and provisions a dedicated profile with domain-essential and environment-agnostic tools. Use this skill whenever the user wants to create, curate, split, clean up, install, or provision VS Code profiles for a stack such as ROS 2, embedded firmware, Python, or web development, even if they only ask which extensions to keep or request an extension installation script.
---

# VS Code Profile Builder

Read the local VS Code extension inventory, build a focused profile for the requested development domain, and install the selected extensions into that profile when setup is requested. Keep a complete audit so unrelated extensions remain available for other profiles instead of being discarded without explanation.

## Workflow

### 1. Read the installed extension inventory

Read `~/.vscode/extensions/extensions.json` directly with the available file tools. This is the default source of truth. Do not ask the user to paste extension JSON or provide extension IDs manually.

If the user explicitly uses another VS Code installation or provides another inventory path, read that file instead. If the default file does not exist, report the missing path and locate the appropriate extensions directory only when the environment and user request permit it.

Parse the JSON array and normalize it as follows:

1. Extract the extension ID from each entry's `identifier.id` field. Accept an `identifier` string or an `id` field only when that is the representation used by the file.
2. Trim surrounding quotes and whitespace from each `publisher.extension` ID.
3. Compare IDs case-insensitively for deduplication while preserving the first observed spelling for display.
4. Ignore versions, installation paths, UUIDs, and machine-specific metadata unless the user explicitly requests them.
5. Record the number of unique installed extensions and the number of duplicate entries removed.

Do not reproduce local installation paths, credentials, or personal metadata in the report.

### 2. Establish the target profile

Identify these decisions from the request:

- Target development domain or workflow.
- Profile name. Default to the target domain name if none is supplied.
- Profile scope. Default to a full profile containing both domain-essential and environment-agnostic development tools.
- Installation command: `code` by default, or another CLI such as `code-insiders` when requested.

Only use a minimal profile containing domain-essential extensions when the user explicitly requests a minimal or domain-only setup. Otherwise, both selected buckets must be included in the profile and installation.

Infer decisions that are explicit or strongly implied, and state those assumptions. Ask one concise question only when the target domain or profile name is too ambiguous to proceed reliably.

### 3. Determine what each extension does

Use the extension ID, supplied metadata, and reliable extension documentation when available. Research unfamiliar extensions through the VS Code Marketplace or the publisher's documentation when tools permit it.

Do not infer functionality from a publisher name or a similar-looking extension name. If the purpose remains uncertain, mark the extension as needing review and leave it out of the automatic installation rather than guessing.

Respect explicit user instructions to keep or remove an extension, even when the recommendation differs. Briefly note any important consequence of that choice.

### 4. Classify into three buckets

Assign each unique input ID to exactly one audit bucket.

#### Domain-essential extensions

Include extensions directly required by the target workflow, such as:

- Language servers and language runtime support.
- Build system and workspace integration used by the target stack.
- Debuggers required for the target runtime or hardware.
- Framework, interface, configuration, and robot model file support.
- Formatters and linters that are part of the target stack's normal workflow.

Select tools for the actual build and launch workflow. For example, a workspace build system may make a standalone single-file runner unnecessary. Describe that as redundant unless a concrete conflict is known.

#### Environment-agnostic development tools

Include cross-domain productivity tools that remain useful for the target workflow, such as:

- Remote development, SSH, and container integration.
- Git history and repository helpers.
- AI coding assistants requested or already used by the user.
- General document and data viewers, including Markdown, PDF, DOCX, and CSV tools.
- General code quality or documentation helpers that remain useful for the target workflow.

Language-specific tools belong in the domain-essential bucket when that language is central to the target stack, not here merely because they can be useful elsewhere.

#### Excluded or reassigned extensions

Place unrelated, redundant, conflicting, or unknown extensions here. Give a specific reason and, where clear, name a suitable alternative profile.

Distinguish these cases accurately:

- Unrelated: belongs to a different language, framework, hardware platform, or workflow.
- Redundant: overlaps a selected tool but does not necessarily break it.
- Potentially conflicting: has a known mechanism for competing with a selected debugger, formatter, language server, build task, or runtime. Explain the mechanism instead of asserting a conflict.
- Needs review: its purpose could not be established reliably.

### 5. Assemble and reconcile the profile

For the default full profile, combine domain-essential extensions with selected environment-agnostic tools. For an explicitly requested minimal profile, use only domain-essential extensions.

Deduplicate the final list case-insensitively. Keep each extension in only one role and one audit bucket. Reconcile the report so that:

- Every unique input ID appears exactly once across the three audit buckets.
- The final profile contains every selected ID and no excluded ID.
- The final profile contains no duplicates.
- The displayed counts match the actual lists.
- Unknown extensions are not silently installed.

### 6. Provision the target profile

The target profile must exist before installation. If it does not exist, instruct the user to create an empty profile through **Settings -> Profiles -> Create Profile**, using the exact target profile name. Do not claim that the installation loop creates the profile itself.

Generate a provisioning script containing exactly the final deduplicated IDs. Use the following Bash structure, replacing the placeholders with the actual profile name and IDs:

```bash
set -euo pipefail

profile_name="<Profile Name>"
extensions=(
    "<publisher.extension>"
)

for extension in "${extensions[@]}"; do
    code --profile "$profile_name" --install-extension "$extension"
done
```

When the user requests PowerShell or is on Windows, use this structure instead:

```powershell
$ErrorActionPreference = "Stop"

$profileName = "<Profile Name>"
$extensions = @(
    "<publisher.extension>"
)

foreach ($extension in $extensions) {
    & code --profile $profileName --install-extension $extension
}
```

When the user asks to create, set up, or provision the profile, run the installation commands with the available command tool after the profile exists. Do not stop at presenting a script. Install both domain-essential and environment-agnostic extensions unless the user explicitly requested a minimal profile.

When the user asks only for an audit or a reusable script, present the commands without executing them. Never uninstall excluded extensions as part of this workflow.

Capture command failures and report which extensions installed successfully and which require attention. A failed installation must not be reported as a successful profile setup.

### 7. Present the audit and results

Use this report structure unless the user requests a different format:

# VS Code Profile: `<Profile Name>`

## Assumptions

State the inventory path, target workflow, profile scope, and CLI choice.

## Audit summary

| Metric | Count |
| --- | ---: |
| Unique installed extensions | `<count>` |
| Duplicate entries removed | `<count>` |
| Domain-essential | `<count>` |
| Environment-agnostic | `<count>` |
| Excluded or reassigned | `<count>` |
| Final profile total | `<count>` |

## Domain-essential extensions

Group entries by role, then use a table with `Extension ID` and `Reason` columns.

## Environment-agnostic development tools

Group entries by role, then use a table with `Extension ID` and `Reason` columns. For minimal scope, state that this bucket is omitted from the final profile.

## Excluded or reassigned extensions

Use a table with `Extension ID`, `Classification`, `Reason`, and `Suggested destination` columns.

## Final deduplicated profile list

Group the selected IDs by role and place one `publisher.extension` ID per line in fenced text blocks. These IDs must exactly match the provisioning script.

## Provisioning script

Provide the generated Bash or PowerShell script for reuse, whether or not it was executed.

## Installation results

When installation was requested, summarize successful installations and failures. When only an audit was requested, state that no installation was run.

## Quality checks

Before delivering the result, confirm that:

- The inventory came from `.vscode/extensions/extensions.json` or an explicitly authorized alternative path.
- No extension was dropped during parsing, deduplication, or classification.
- All counts are derived from the current inventory rather than copied from an example.
- Domain assumptions and unknowns are visible to the user.
- Redundancy is not mislabeled as a conflict.
- Full profiles include both selected buckets without duplication.
- Minimal profiles omit environment-agnostic tools only when explicitly requested.
- The final ID list and CLI array contain exactly the same extensions.
- Installation results distinguish successes from failures.
- No local installation paths, credentials, or personal metadata are reproduced.
