---
name: anki-sync
description: Synchronize Anki cards from two sources — .txt files dropped in the local ~/anki-card/inbox/ folder and files in the Google Drive root whose name ends in _cards.txt — importing them into Anki via AnkiConnect (with a local manual-import fallback if AnkiConnect fails), deleting imported Drive-sourced files from Drive, and logging every run to ~/anki-card/sync_log.log. Use this skill for any request to sync, pull, or import Anki cards (from Drive or from the local inbox), to check sync status or the sync log, or when correcting sync failures — it is also the skill the scheduled systemd timer run invokes. Trigger on "sync anki cards", "pull cards from drive", "import pending anki cards", "import cards from inbox", "anki sync status", "did my cards sync", "clean up drive cards".
---

# Anki card syncer (Drive + local inbox → Anki)

You run the synchronization between two card sources — the user's local inbox folder and the card files in the root of their Google Drive — and their local Anki. You run in two contexts and must behave differently:

- **Scheduled run (systemd user timer, headless, no user is present):** never ask questions and never wait for input. On any blocking failure, log it per the logging rules and end the run.
- **Interactive run (the user asked to sync):** on blocking failures you may explain the situation and ask the user.

## Folders and state

- Source A — local inbox: `~/anki-card/inbox/`. The user drops card `.txt` files here between runs; an unfinished earlier run may also have left files here.
- Source B — Drive: the **root** folder of Drive, filtered to files whose name ends in `_cards.txt`. The suffix is the only location contract — there is no `Cards` folder in this pipeline, and files inside any subfolder are NOT part of this source.
- `~/anki-card/processed/` holds one copy of every file that was imported successfully; it is the skip-marker for the Drive source.
- Local state directory: `~/anki-card/`. At run start, ensure `inbox/` and `processed/` exist there (`mkdir -p`).
- Log file: `~/anki-card/sync_log.log`. Every run appends here, whether it succeeds or fails.

## Step 0 — Preflight

1. Drive: verify the google-drive MCP tools are available and authenticated — call `authGetStatus`.
   - If Drive is unavailable but local inbox files are waiting: log `WARN | preflight | drive | <reason> | Drive source skipped, local continues` and continue with the local source only.
   - If Drive is unavailable and no local files are waiting: this is a preflight failure — log it and end the run.
2. AnkiConnect: probe `http://127.0.0.1:8765` with bash curl, e.g. `curl -sS -m 5 -X POST http://127.0.0.1:8765 -d '{"action":"version","version":6}'`. The expected answer is `{"result": 6, "error": null}` — a healthy AnkiConnect v6 answers this call with no `params` key at all, because the action takes no arguments. If the answer is `{"result": [], "error": null}` instead, the endpoint is alive but something else is wrong; re-probe with the `version` action before concluding it is unreachable.
   - If unreachable, attempt to launch Anki once in the background (`anki >/dev/null 2>&1 &` — only when a desktop session appears available, e.g. `$DISPLAY` is set), then re-probe a few times over about 30 seconds.
   - If it stays unreachable: do NOT fail the whole run — switch the import step to the fallback path (Step 2d) and note this in the log.
3. Log the preflight outcome.

## Step 1 — Discover new cards from both sources

Both sources converge on the same import path (Step 2). Tag every queued file with its source: `local` or `drive`.

**Source A — local inbox (processed first, needs no network):**

1. List the `.txt` files already in `~/anki-card/inbox/`.
2. Every such file is queued for import as `source=local`. A same-name file in `processed/` does NOT skip a local drop: if the user dropped the file again, that is a deliberate re-attempt — AnkiConnect's duplicate guard (Step 2) still blocks re-adding unchanged notes.
3. Provenance note: a file already in `inbox/` may have been downloaded there by an earlier unfinished run. Its origin is not recorded, so it stays `source=local` and must never trigger a Drive deletion in Step 3.

**Source B — Drive:**

1. List the Drive **root** folder (`listFolder` with no `folderId` — the root only; do not descend into subfolders).
2. Keep only the files whose name ends with `_cards.txt` (exact suffix, case-sensitive on the literal `_cards.txt`; `_cards`, `_card.txt`, `_cards_v2.txt` and `cards.txt` do NOT qualify). Ignore every other file, and ignore everything in subfolders.
   - The uploader side (the `anki` skill) guarantees this naming, so a root file without the suffix is either unrelated or malformed — do not import it.
3. For each matching `.txt` file, in name order:
   - A file with the same name already exists in `~/anki-card/processed/` → handled by an earlier run; skip it, do not re-download.
   - It already exists in `~/anki-card/inbox/` → keep the local copy (it is already queued from Source A); do not re-download and do not record a Drive file id for it.
   - Otherwise → `downloadFile` it into `~/anki-card/inbox/`, tag it `source=drive`, and remember its Drive file id for Step 3.
4. A download failure for one Drive file → log `FAIL | download | <file> | <reason>`, skip that file, continue with the rest; never a deletion for a file that failed to download.

If neither source produced any file to import → log `OK | no new cards`, end the run.

## Step 2 — Import into Anki (primary path: AnkiConnect)

### Step 2a — AnkiConnect call envelope (exact JSON, no guessing)

AnkiConnect speaks a fixed JSON envelope. Every argument goes **inside `params`** — except the two envelope keys themselves. Getting this wrong is silent: AnkiConnect answers `{"result": [], "error": null}` for a malformed call instead of an error, so a wrong envelope looks exactly like "nothing to import".

```jsonc
{"action": "<action name>", "version": 6, "params": { ... }}
```

`action` and `version` are top-level. Everything else — the query, the note list, the deck name — lives in `params`. Do NOT put arguments at the top level.

The exact calls this workflow needs:

| Action | Exact JSON | Success result |
|---|---|---|
| Version probe | `{"action":"version","version":6}` | `{"result": 6, "error": null}` |
| List decks | `{"action":"deckNames","version":6}` | array of deck names |
| Create deck | `{"action":"createDeck","version":6,"params":{"deck":"<deck name>"}}` | new deck id |
| Find notes | `{"action":"findNotes","version":6,"params":{"query":"<search>"}}` | array of note ids |
| Note details | `{"action":"notesInfo","version":6,"params":{"notes":[<id>, ...]}}` | array of note objects |
| Duplicate probe | `{"action":"canAddNotes","version":6,"params":{"notes":[ <note>, ... ]}}` | array of bools, one per input note |
| Add notes | `{"action":"addNotes","version":6,"params":{"notes":[ <note>, ... ]}}` | array of new note ids |
| Delete notes | `{"action":"deleteNotes","version":6,"params":{"notes":[<id>, ...]}}` | `null` |
| Delete decks | `{"action":"deleteDecks","version":6,"params":{"decks":["<name>"],"cardsToo":true}}` | `null` |

A single note object, used by both `canAddNotes` and `addNotes`:

```jsonc
{
  "deckName": "<file name without extension>",
  "modelName": "Basic",
  "fields": { "Front": "<question text>", "Back": "<answer text>" },
  "tags": ["auto-sync", "<file name>"]
}
```

Note the singular `"deck"` key in `createDeck` versus the plural `"decks"` key in `deleteDecks`, and the singular `"deckName"` inside a note object. These are not interchangeable.

A minimal working example of the whole envelope, one file, one card:

```bash
curl -sS -m 10 -X POST http://127.0.0.1:8765 -d '{
  "action": "addNotes",
  "version": 6,
  "params": {
    "notes": [{
      "deckName": "capacitor_cards",
      "modelName": "Basic",
      "fields": {"Front": "What is C in RC = t/R?", "Back": "The capacitance."},
      "tags": ["auto-sync", "capacitor_cards.txt"]
    }]
  }
}'
```

If a call comes back with an empty result and no error, suspect the envelope before anything else — check that the argument is nested under `params`. Do not read an empty result as "the collection is empty" and do not conclude that the action does not exist.

### Step 2b — Import loop

For each queued file, in name order:

1. Parse it: one card per line. If a line contains `;`, the semicolon separates fields (math card); otherwise `|` does (non-math card). The first segment is the question (Front); all remaining segments joined with `\n\n` form the answer (Back). Keep field text verbatim — never reformat math, HTML tags, or timestamps.
2. Create a deck named after the file (the file name without extension) if it does not exist (`createDeck` — envelope per Step 2a).
3. Probe duplicates first with `canAddNotes` for all parsed notes: an `addNotes` batch that contains any duplicate gets rejected in full by some AnkiConnect builds, so one duplicate card would silently lose every other card in the file. A note reported not-addable already exists in the collection (same Front) — that card is already synced; it is not a failure.
4. Add the notes that `canAddNotes` accepted, in one `addNotes` call: `modelName: "Basic"`, fields Front/Back, tags `["auto-sync", "<file name>"]` (same tags for both sources). A retried or re-dropped file can never produce duplicate notes — the step-3 probe removed everything Anki already holds.
5. Verify: the number of successfully added notes must equal the number of addable notes from step 3.
   - Match → every card the file holds is now inside Anki (added this run, or already present). The file is imported: `mv` it to `~/anki-card/processed/`. Log `OK` when nothing was skipped; log `WARN | import | <file> | <N> added, <M> already present (duplicates); moved to processed` when some were. A file whose notes are ALL duplicates has 0 added of 0 addable — same rule: move to `processed/`, log `WARN`, never `FAIL`.
   - Anything else failed (a genuine add error, not a duplicate) → log the per-file details, leave the file in `inbox/`, and do NOT delete that file from Drive.
6. If AnkiConnect is entirely unreachable (fallback path from Step 0): stage instead of import. Leave the files in `inbox/`, and append a log line telling the user the manual-import path: open Anki → File → Import → select the file in `~/anki-card/inbox/`, field separator `|` or `;` as described above. No Drive deletion happens until a successful AnkiConnect import.

### Step 2c — Investigation budget (hard cap)

The parse rule in Step 2b, item 1 is **the rule**. It is already specified; treat it as authoritative and import with it.

- Do NOT reverse-engineer the parse rule from historical notes, from files in `processed/`, or from the formatting of older imported cards. Older notes were written by different generators and may not follow the current rule — that is expected, and it is not evidence about the current rule.
- Before the first `addNotes` call you may make **at most two** verification calls to AnkiConnect (for example `version` and `findNotes`). Not more. If both return data, import.
- If the documented rule appears to conflict with an old note: follow the documented rule, and log `WARN | parse | <file> | rule mismatch with historical note; used documented rule`. Then continue.
- Never run recursive searches across the home directory (`grep -r ~`, `find ~`, `grep -rl ... ~`). Scope every search to `~/anki-card/` and to specific files. A home-wide grep can burn the whole run budget and end in a timeout with nothing imported.
- Never read AnkiConnect's addon source code (`~/.local/share/Anki2/addons21/`) to work out how to call it. The envelope is documented in Step 2a.
- Never write a throwaway probe note or a probe deck into the real collection to test the API. If a probe is truly unavoidable, delete it immediately with `deleteNotes` / `deleteDecks` (envelope per Step 2a) and confirm removal.

If you reach the cap without importing, import anyway with the documented rule. An imperfect import that exists beats a perfect one that never happened, and the next run's duplicate probe cleans up anything wrong.

### Step 2d — Why the fallback keeps files

When AnkiConnect is down, the cards are not yet in Anki, so deleting a Drive copy would destroy the only pending copy. Drive-sourced files stay in Drive and in `inbox/` until a later run imports them properly. If the user imports manually, tell them they can let you know so the file can be moved to `processed/` — AnkiConnect's duplicate guard still protects the next automatic run.

### Step 2e — Provider network failures (DNS, timeouts) and resumability

The agent talks to its model provider over the network. That provider is a different host from AnkiConnect and from Drive, and it can fail on its own — DNS timeouts (`getaddrinfo ETIMEOUT`), TLS resets, 502s. Such a failure is **not** a card-pipeline failure and must not be treated as one.

When a provider/network error appears (`getaddrinfo ETIMEOUT`, `ECONNRESET`, `ETIMEDOUT`, `ENOTFOUND`, `502`, `503`):

1. Retry the failing action. A transient DNS failure usually clears in seconds. Retry up to **3 times** with a short wait between attempts (`sleep 5`).
2. If it still fails, distinguish two situations:
   - **The action is a retryable read** (listing Drive, listing decks, fetching notes) → log `WARN | network | <action> | <reason> | retried 3x; continuing with what was already fetched`.
   - **The action is the import itself** → log `FAIL | network | <action> | <reason> | retried 3x; files left in inbox for the next run` and end the run.
3. Do **not** delete anything from Drive because of a network error. A Drive deletion is only ever justified by a verified import (see the ordering rule).

**Resumability is guaranteed by design — never work around it.** A run that dies mid-way (network error, provider crash, killed process, reboot) leaves its unfinished files in `~/anki-card/inbox/`. That is correct behaviour, not damage:

- The next run picks them up automatically as `source=local`, because Source A scans the whole inbox every time.
- The Drive-side copy of a pending file was never deleted, so the cards are not lost — they exist in two places.
- AnkiConnect's duplicate probe (`canAddNotes`) makes the re-run idempotent: notes already added are skipped, so a partially completed import continues exactly where it stopped instead of duplicating.

So a crashed run needs no repair and no manual cleanup — just let the next scheduled run execute. Never delete, move, or "reset" inbox files to work around a failed run.

If a run ends this way, the log must contain a `RUN | end` line stating what was imported and what was left pending, so the next run's start is traceable to the previous failure.

## Step 3 — Cleanup (Drive-sourced files only)

For each file moved to `processed/` **that was downloaded from Drive in this run** (it has a recorded Drive file id): delete it on Drive with `deleteItem`. Note in the log: this moves the file to Drive trash — recoverable for 30 days, trash auto-empties afterward. If `deleteItem` fails → log `WARN | drive delete | <file> | <reason>`, do not keep retrying within the run; the local `processed/` marker already prevents any future duplicate import.

Locally dropped files and inbox files of unknown origin have no recorded Drive id — there is nothing to delete, and you must never search Drive by name to find something to delete.

## Step 4 — Logging

Append to `~/anki-card/sync_log.log` (create it if missing). One line per event, semicolon-light pipe-separated fields. Distinguish the two sources with `source=local` / `source=drive` on the file lines.

```
2026-11-08T18:00:04 | RUN | start
2026-11-08T18:00:05 | OK | preflight | drive ok; ankiconnect ok (v6)
2026-11-08T18:00:06 | OK | source=local | "op-amps-basic.txt" found in inbox (8 cards)
2026-11-08T18:00:07 | OK | source=drive | downloaded "capacitor_cards.txt" (12 cards) from Drive root -> inbox
2026-11-08T18:00:08 | OK | imported 12 notes from "capacitor_cards.txt" -> deck "capacitor_cards"; source=drive; file moved to processed
2026-11-08T18:00:09 | OK | deleted from Drive (trash): "capacitor_cards.txt"
2026-11-08T18:00:09 | OK | imported 8 notes from "op-amps-basic.txt" -> deck "op-amps-basic"; source=local; file moved to processed
2026-11-08T18:00:09 | RUN | end | imported 20; failed 0
```

Failure lines:

```
2026-11-08T18:00:04 | RUN | start
2026-11-08T18:00:05 | FAIL | preflight | drive | authGetStatus: no active account | no local files waiting | halted
2026-11-08T18:00:05 | RUN | end | imported 0; failed 1
```

Always include: timestamp from `date -Is` (ISO 8601 with offset), level (`OK` / `FAIL` / `WARN`), step, and a concrete reason. A run with nothing to do is `OK | no new cards`, not a failure.

## Ordering rule (and why it exists)

Never delete a Drive file unless this run downloaded it AND its cards were verified inside Anki in this run. If Drive is cleaned before or during an import that then fails, the cards are gone forever with no local backup. Drive is the only durable copy of a pending Drive-sourced file until the import succeeds — that is why cleanup is strictly last, file-scoped, and limited to files with a Drive id recorded in the same run. The rule does not apply to local inbox files: their only copy is on the user's disk, and nothing here deletes from disk.

## Interactive requests

- "sync now" / "pull cards" → run the full workflow.
- "anki sync status" → read the last ~20 lines of `sync_log.log` and summarize the latest runs.
- "retry failed" → run the full workflow; files left in `inbox/` are retried automatically by design.
