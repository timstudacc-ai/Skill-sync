# Artifact cleanup

Deletion is the only staleness mechanism in the artifact layer. There is no status field and no
automatic expiry: an artifact stays until someone decides it should go.

## When cleanup runs

- Only on an explicit user request ("clean up old artifacts", "prune the store").
- A quarterly sweep may be proposed to the user, but never executed unless they agree.
- Never as a side effect of saving, retrieving, or finishing a task.

## Two lists, different authority

| List | Computed from | Deletable |
| --- | --- | --- |
| **Selected** | Explicit filters only: `--older-than` (against the filename date, inclusive), `--type`, `--match` (name substring or keyword overlap) | Yes, with `--apply --yes` |
| **Likely replaced** | Heuristic: same type, at least one shared keyword, older than a newer sibling | **Never**; reported for a human decision |

The heuristic exists to surface candidates, not to act. A file that shares keywords with a newer
file may still be the only evidence of an old failure; only the user can decide.

`--older-than` accepts `90d`, `6m`, `1y`. A file is selected when its date is on or before
`today − N`; the boundary is inclusive.

## Mandatory dry run

Run without `--apply` first:

```bash
python3 scripts/prj_memory_cleanup.py --memory-folder /path/to/Artifacts --older-than 180d
```

Show the user both lists: the files that would be deleted with their dates and names, and the
"likely replaced" pairs. State plainly that the second list is informational and will not be
touched.

`--apply` without `--yes` is also a dry run: it prints the same selection and deletes nothing.

## Approval protocol

1. Present the selected list and the likely-replaced list to the user.
2. Ask for explicit confirmation of the **selected** files. Silence, task completion, or a generic
   "looks fine" about something else is not approval.
3. If the user removes any file from the selection, re-run with narrower filters instead of editing
   the list by hand.
4. Only then run:

   ```bash
   python3 scripts/prj_memory_cleanup.py --memory-folder /path/to/Artifacts \
     --older-than 180d --apply --yes
   ```

5. Report how many files were deleted and confirm `INDEX.md` was regenerated.

`--apply` requires at least one explicit selector (`--older-than`, `--type`, or `--match`). A bare
`--apply` is refused with `rc=1`, so a mistyped command cannot wipe the store.

## What is never deleted

- Anything on the "likely replaced" list, automatically. It needs a separate explicit decision.
- Anything matched only by a heuristic, a name similarity, or a date that "looks old".
- Drafts in `.staging/` are not artifacts and are not managed here; leave them to the user.
- The last artifact of a type, when the user's intent is ambiguous. Ask first.

## Reindex only

`--reindex` regenerates `INDEX.md` and deletes nothing. Use it after manual inspection or after a
file was removed outside the script.

## Script reference

```
prj_memory_cleanup.py --memory-folder PATH [--older-than 180d] [--type TYPE]
                      [--match "TEXT"] [--apply [--yes]] [--reindex]
```

Exit codes: `0` success (including dry runs), `1` usage error or refused apply.

Output: `selected for deletion:` followed by one line per file, then
`likely replaced (never deleted automatically):` with `old -> newer` pairs. After `--apply --yes`,
the script deletes the selected files, warns about any failure, and regenerates `INDEX.md`.
