---
name: vscode-snippets
description: "Create, edit, validate, and debug VS Code snippets in .code-snippets or language .json files. Use whenever the user asks to add a snippet, change a snippet, explain or fix snippet syntax (prefix, body, tabstops, placeholders, choices, variables, transforms, escaping), or asks where VS Code stores snippets. Trigger even on casual wording like 'make a shortcut that inserts', 'my snippet will not expand', 'add this to my snippets', or when a .code-snippets file is named, even if the user never says the word snippet."
---

# VS Code Snippets

A VS Code snippet is a named template that expands from a typed prefix into reusable text.
Snippets are plain JSON-with-comments (JSONC) files, so an agent can create and fix them by
editing those files directly. This skill covers where the files live, the file schema, the
snippet grammar inside `body`, and the safe workflow for making changes.

## Where snippets are stored

VS Code loads snippets from the user data directory (global) or from a workspace's `.vscode/`
folder. The authoritative path for the current installation and profile is shown by the Command
Palette command **Preferences: Configure User Snippets**.

| Scope | Location | Notes |
| --- | --- | --- |
| Global, Linux | `~/.config/Code/User/snippets/` | Or `$XDG_CONFIG_HOME/Code/User/snippets/`. Insiders uses `Code - Insiders`; Cursor/VSCodium use their own app-name folder. |
| Global, macOS | `~/Library/Application Support/Code/User/snippets/` | |
| Global, Windows | `%APPDATA%\Code\User\snippets\` | |
| Profile-specific | `<user-data-dir>/User/profiles/<profile-id>/snippets/` | The default profile uses `User/snippets/`. If the user works in a named profile, edit that profile's folder or the snippet lands in the wrong place. |
| Workspace | `<workspace>/.vscode/<name>.code-snippets` | Loaded only in that workspace. The file extension must be `.code-snippets`. |
| Remote window (SSH/WSL/Container) | Remote user data dir, typically `~/.vscode-server/data/User/snippets/` on the remote host | In a remote window the local user snippets are not the active set. |

Two file flavors exist:

- **Global snippet file:** `*.code-snippets` (for example `prompt-prj-memory.code-snippets`).
  The snippet applies to every language unless its `scope` field restricts it.
- **Language-specific snippet file:** `<language-id>.json` (for example `python.json`, `cpp.json`)
  inside a snippets folder. The file name already restricts the snippet to that language, so
  `scope` is not needed there.

## File format

The file is a JSONC document (comments are allowed). The top-level value is an object whose keys
are snippet names; each name is what VS Code shows in the suggestion list. Each value is a snippet
object:

| Field | Type | Meaning |
| --- | --- | --- |
| `prefix` | string (or array of strings) | Text typed to trigger the snippet suggestion. Prefer one short, lowercase, unique prefix. |
| `body` | string or array of strings | The text inserted on expansion. An array has one entry per line, joined with `\n`, which keeps multi-line snippets readable and avoids escape mistakes. |
| `description` | string | Optional explanation shown beside the snippet in IntelliSense. |
| `scope` | string | Comma-separated language IDs (such as `c`, `cpp`, `python`, `javascript,typescript`, `markdown`, `json`, `yaml`) for a `.code-snippets` file. Omit it for all languages. |
| `include` | array of glob patterns | Optional file restrictions, for example `["**/*.test.ts"]`; the snippet is offered only in matching files. |
| `exclude` | array of glob patterns | Optional file exclusions, for example `["**/temp/*"]`. |
| `isFileTemplate` | boolean | Optional; marks the snippet as available when creating a new file from a template. |

Keep the file valid JSONC: comments are fine, but avoid trailing commas so the file also parses
as plain JSON and can be checked automatically.

## Snippet grammar inside `body`

VS Code interprets these constructs after JSON decoding, so the body string must survive JSON
escaping first.

- **Tabstops:** `$1`, `$2`, ... move the cursor through editable points in numeric order. `$0` is
  the final cursor position and always comes last.
- **Placeholders:** `${1:default text}` inserts editable text with a default. Placeholders can
  nest, for example `${1:outer ${2:inner}}`.
- **Linked tabstops:** repeating the same index mirrors the value. `${1:name}` used twice in the
  body updates both copies while editing; this is how you keep a name in sync across a template.
- **Choices:** `${1|one,two,three|}` offers a dropdown; the chosen value fills that tabstop.
- **Variables:** `$TM_FILENAME`, `$TM_FILENAME_BASE`, `$TM_DIRECTORY`, `$TM_FILEPATH`,
  `$RELATIVE_FILEPATH`, `$WORKSPACE_NAME`, `$WORKSPACE_FOLDER`, `$CURRENT_YEAR`,
  `$CURRENT_MONTH`, `$CURRENT_DATE`, `$CURRENT_HOUR`, `$CURRENT_MINUTE`, `$CURRENT_SECOND`,
  `$SELECTION`, `$CLIPBOARD`, `$RANDOM`, `$RANDOM_HEX`, `$UUID`, `$BLOCK_COMMENT_START`, and
  `$LINE_COMMENT`. A variable can be the default inside a placeholder:
  `${1:$TM_FILENAME_BASE}`.
- **Variable transforms:** `${VAR/regex/format/options}` transforms a variable's value with a
  regular expression and a format option, for example
  `${TM_FILENAME_BASE/(.*)/${1:/pascalcase}/}`. Format options include `/upcase`, `/downcase`,
  `/capitalize`, `/pascalcase`, `/camelcase`, `/snakecase`, and `/kebabcase`; `$1` in the
  replacement refers to a capture group; options can include `g` (all matches) and `i`
  (case-insensitive).
- **Escaping:** in the snippet grammar, `\$` produces a literal `$`, `\}` a literal `}`, and `\\`
  a literal backslash. Because the file is JSON, these are written as `"\\$"`, `"\\}"`, and
  `"\\\\"`. Use `\"` for a literal double quote and `\t` for a tab. A newline is `\n` or a
  separate element in the `body` array.

## Workflow

1. **Pick the right file.** Project-specific snippet: `<workspace>/.vscode/<name>.code-snippets`.
   User-wide snippet: a `.code-snippets` file in the user snippets folder. Single-language user
   snippet: `<language-id>.json` in that folder. Check whether the user is in a named profile
   before writing the global folder.
2. **Read the target file before editing.** It may contain existing snippets and comments. If it
   does not exist, create it containing an empty object `{}`. Keep existing entries unless the
   user asked to replace them.
3. **Check for prefix collisions.** Search the active snippets folder for the prefix before adding
   it; a duplicate prefix shows two competing suggestions. Snippet names only need to be unique
   within one file.
4. **Write the snippet.** Give it a descriptive name, one unique `prefix`, a `description`, an
   optional `scope` (only for `.code-snippets`), and a `body` array with one line per entry.
5. **Validate.** Check balanced braces and quotes. If the file has no comments, parse it with
   `python3 -m json.tool <file>`; if it has comments, validate with a JSONC-aware parser or by
   examining the Problems panel. A snippet that expands badly is usually an unmatched placeholder
   brace, a mis-escaped quote, or a missing `|}` in a choice.
6. **Confirm in VS Code.** Type the prefix in a document of an allowed language and press Tab or
   Enter to expand. If the suggestion does not appear, check the file extension, the active
   profile, the `scope` language ID, and reload the window.

## Examples

A global snippet in `~/.config/Code/User/snippets/example.code-snippets`:

```jsonc
{
  "Log to console": {
    "scope": "javascript,typescript",
    "prefix": "clog",
    "body": [
      "console.log('${1:message}');",
      "$0"
    ],
    "description": "Log a message to the console"
  }
}
```

A multi-line snippet using a linked tabstop and a variable default:

```jsonc
{
  "Insert test stub": {
    "scope": "typescript",
    "prefix": "teststub",
    "body": [
      "describe('${1:${TM_FILENAME_BASE}}', () => {",
      "\tit('${2:works}', () => {",
      "\t\t$0",
      "\t});",
      "});"
    ],
    "include": ["**/*.test.ts", "**/*.spec.ts"],
    "description": "Test file scaffold named after the current file"
  }
}
```

## Common pitfalls

- Putting a global snippet in `<language>.json` (or vice versa): use `.code-snippets` for global
  and workspace snippets; use `<language-id>.json` only for one-language user snippets.
- Using file extensions in `scope`: `scope` expects language IDs (`cpp`, not `c++`; `python`, not
  `py`). The current language ID is shown in the status bar or the Change Language Mode picker.
- Writing `$` where output should be a literal dollar sign inside a snippet string: escape it as
  `\"\\$\"` in JSON.
- Forgetting that `$0` is always the last stop: place it at the end of the body, not in the middle
  of the cursor order.
- Editing the default profile folder while VS Code is running in a named profile; the snippet will
  not be discovered until the matching profile's snippets folder is edited.
