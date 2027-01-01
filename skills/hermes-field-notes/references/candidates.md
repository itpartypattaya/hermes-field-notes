# Pitfalls that are written down elsewhere

People write a pitfall down where they work: in a hand-over file, a journal, a log of changes. This step finds the marked
paragraphs there, shows them to the owner word for word, and makes notes of the ones the owner names. No model and no
network are used to find them.

## Setup

In `$HERMES_HOME/field-notes.json`:

```json
"candidates": {"files": ["HANDOFF.md"], "marks": ["🪤"]}
```

- `files`: text files of this machine. A relative path starts at the Hermes home. Empty (the default): the step is off.
- `marks`: a paragraph with one of these in it is a candidate. `["🪤"]` by default; a word like `"PITFALL:"` works too.

Then run `candidates` once. **What is marked in a file when it is first read counts as old and is not offered**; `--all`
shows it, and any of it may still become a note by its id. The same holds for a file or a mark you add later.

A file is known by its path. **Before you rename or move it, or archive a part of it, answer what waits there**: under its
new path it is read for the first time, and what waited counts as old.

If the store is in git, put `.candidates.json` (the answers) into it or into `.gitignore`, as you like: it holds the
paths of the files and hashes, no text. A damaged one is an error, which `doctor` shows too. If it is gone, everything
starts anew: what waited and what was rejected counts as old.

## What is a paragraph

A list item, a table row, or lines up to the next empty line; a code block is never cut. A marked list item keeps the
items under it, and a marked heading brings its whole section. Of a paragraph longer than 4,000 characters only the marked
sentences are taken.

Each is known by a hash of its words. Moved, wrapped or indented anew, it is the same one; with a word changed it is a new
one and is offered again, also after a refusal.

## Commands

| | |
|---|---|
| `candidates` | the new ones: number, id, place, text. `--json` for scripts |
| `candidates --all` | the old, recorded and rejected ones too |
| `candidates --count` | `{"schema_version": 1, "candidates": 3}`; also as `hermes field-notes candidates`, for other plugins |
| `candidates --reject <id…>` | never offer these again. An id that is not in the files any more: nothing is rejected |
| `new <slug> --title … --area … --from-candidate <id> [--summary …]` | the note. Its body is the paragraph as it stands in the file now; if it was changed since it was shown, the id is unknown and nothing is written |

The note has `status: needs-verification` (nobody has checked it on this core), `source` (the file) and `source_hash`.
A second `new` with the same id returns the note that is there. Delete the note, and its paragraph is offered again:
`--reject` it if that is not wanted.

A paragraph that looks like it holds a secret is named by its place only and cannot become a note until it is masked.
Names, addresses and other private things are not recognised: that is why the owner sees each text first.

With hermes-dreaming 3.19.0 or later and `"note_candidates": {"enabled": true}` in its `dreaming.json`, the nightly report
says how many wait.
