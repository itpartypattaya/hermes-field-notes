# hermes-field-notes

[![Hermes Agent: Plugin](https://img.shields.io/badge/Hermes%20Agent-Plugin-purple)](https://github.com/NousResearch/hermes-agent)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue)](LICENSE)
[![Hermes: v0.21.6+](https://img.shields.io/badge/Hermes-v0.21.6%2B-green)](#install)
[![Tests](https://github.com/itpartypattaya/hermes-field-notes/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/itpartypattaya/hermes-field-notes/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/itpartypattaya/hermes-field-notes)](https://github.com/itpartypattaya/hermes-field-notes/releases/latest)

![hermes-field-notes — pitfalls and core patches for Hermes Agent](docs/banner.png)

**Field notes for a Hermes Agent installation:** pitfalls with their root cause, local patches of
the Hermes core checked after every `hermes update`, and an optional pinned Telegram dashboard.

[Русская версия](README.ru.md)

Every long-running Hermes install accumulates two kinds of hard-won knowledge that quietly get lost:

- **pitfalls** — "the cron job was silent because the user service had no linger", "an unquoted
  colon in a skill description makes the plugin loader drop the skill without a word". They cost
  an hour the first time and the same hour again a month later, unless someone wrote them down;
- **local core patches** — small edits inside `hermes-agent` that `hermes update` wipes out. You
  find out when the bug is back.

This skill gives the agent one place for both, and makes the patch half checkable.

## What it does

![Notes: search before debugging, record after. Patches: doctor after every update. Watch: an hourly no_agent job and a pinned dashboard](docs/how-it-works.png)

- **Search before debugging.** `fieldnotes.py search <error text>` looks through your notes and a
  bundled list of verified Hermes pitfalls ([`known-pitfalls.md`](skills/hermes-field-notes/references/known-pitfalls.md)).
- **Record after debugging.** Notes are Markdown files with a small frontmatter; `INDEX.md` is
  generated, never edited by hand. `lint` catches broken fields, stale notes and things that look
  like secrets.
- **Every core edit is a patch note** with a declarative checks file: which signs must be in which
  core file, per core version, and which signs mean the core fixed it upstream.
- **After an update, `doctor`** tells you, read-only, which patches are `OK`, `MISSING`,
  `UPSTREAMED`, `N/A` or `UNKNOWN` (with the reason), which core files were changed outside the
  registry, and which notes were verified on a different core.
- **Pinned dashboard** (optional): one Telegram message, edited in place by the agent's own bot,
  plus a one-line alert only when something changes. Runs as a `no_agent` cron job — no model call,
  no tokens. With `"memory": true` it also says how many facts the agent's
  [holographic memory](https://github.com/itpartypattaya/hermes-plugin-holographic) holds.
- **Pitfalls from your own log.** Mark a pitfall with 🪤 in a hand-over file or a journal, and `candidates` offers the
  new ones word for word. You say which become notes; the rest is not offered again
  ([`candidates.md`](skills/hermes-field-notes/references/candidates.md)).
- **Upstream drafts.** `issue-draft <id>` turns a bugfix note into a masked issue draft. Posting is
  always the human's call.

- **Patch recipes.** [`patch-recipes.md`](skills/hermes-field-notes/references/patch-recipes.md): five core
  bugfixes and five customizations one production install carries, each with the place in the core, the
  edit, what to put into `checks.json` and the upstream status — a starting point, not a script that patches for you.

The skill never edits the core and never runs patch scripts: it records, verifies and reminds.

## Install

As a plugin (installed disabled, so enable it). It brings the skill and the `hermes field-notes` command
that publishes the pinned dashboard:

```bash
hermes plugins install itpartypattaya/hermes-field-notes
hermes plugins enable hermes-field-notes
```

Or the skill alone, without the pinned dashboard. Notes, patch checks and alerts work the same; only say where the
alerts go, `install_cron.py --deliver telegram`, because the skill alone cannot ask Hermes for the home channel:

```bash
hermes skills install itpartypattaya/hermes-field-notes/skills/hermes-field-notes
```

**From the skill (1.4 or older) to the plugin:** after enabling the plugin remove the old copy of the skill,
or the agent sees two skills of the same name, one with the old code: `hermes skills uninstall
hermes-field-notes`, or delete `~/.hermes/skills/hermes-field-notes` if you copied it by hand. Your notes,
`field-notes.json` and the pinned message are kept elsewhere and stay. Then run the plugin's `install.py` as below.

Then set up the store and config, and check the result (for the skill alone the scripts live in
`~/.hermes/skills/hermes-field-notes/scripts/` instead):

```bash
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install.py
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install.py --check
```

Optional hourly watch and dashboard — edit `~/.hermes/field-notes.json` first
(`dashboard.enabled`, `chat_id`, `thread_id`, `language`, `timezone`), then:

```bash
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install_cron.py --dry-run
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install_cron.py
```

Requirements: Hermes Agent ≥ 0.21.6 (scripts checked against 1.1.2, pitfalls against 0.22.0), Python 3.11+, standard library only.
Patch checks need the core as a directory; `drift` additionally needs it to be a git checkout, and
`origin/main` in it to tell your commits from Hermes' own on a build from `main`.

## Using it

Ask the agent in plain words: "what do we know about this error?", "write this down", "did the
patches survive the update?", "show the dashboard". Or run the script yourself:

```bash
FN=~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/fieldnotes.py
python3 $FN search "no_agent" "silent"
python3 $FN new cron-linger --area cron --title "Cron worker does not start without linger"
python3 $FN new quota-auth --type patch --area gateway --title "429 shown as an auth error"
python3 $FN index && python3 $FN lint
python3 $FN doctor
python3 $FN dashboard --format md
```

`--read-only` guarantees no writes and no network (the cron entry point `tick` refuses it).
Without `.git` the core is named by its `install-stamp.json` (Docker, Nix, desktop app); for a bare copy add
`--core-version X.Y.Z` (its `pyproject.toml` does not name the release).

### Example: `doctor` after an update

```
🩺 Hermes 1.0.8 — ❌ 1 patch(es) lost — re-apply needed

⚙️ Hermes core
Version 1.0.8
Tracked since 20.12.2026

🩹 My patches: 2
❌ Lost after an update — 1, re-apply:
• Codex quota is not reported as a login failure #89401
✅ Working — 1:
• Replies stay in the forum topic they came from

📒 Notes: 3

Checked 20.12 10:00 (UTC) · refreshed hourly

changes since the last check:
  🔄 Hermes core updated: 1.0.7 (11f008e) → 1.0.8 (152d41c)
  ❌ Patch «429 auth» is lost — re-apply it: python3 /opt/patches/quota_auth.py

doctor: 1 patch(es) MISSING — re-apply (with the owner's consent)
```

## How patches are checked

![The life of one patch: a bugfix lives until the core fixes it; a customization stays local forever](docs/patch-lifecycle.png)

A patch note `notes/<id>.md` has a sibling `notes/<id>.checks.json`:

```json
{"schema_version": 1,
 "editions": [{"when": {"min_version": "0.21.3"},
               "targets": [{"file": "gateway/run.py",
                            "contains": ["MY_PATCH_MARKER", "new_line_of_code()"],
                            "not_contains": ["old_line_of_code()"]}],
               "upstream": [{"file": "gateway/run.py", "contains": ["def upstream_fix("]}]}]}
```

`OK` means every sign is present — a static check of the tree on disk, not proof the code works.
A marker that survived while the code under it changed shows up as `UNKNOWN (partial)`, not as a
false green. Details: [`note-format.md`](skills/hermes-field-notes/references/note-format.md),
[`patch-scripts.md`](skills/hermes-field-notes/references/patch-scripts.md).

## Privacy and safety

- Notes stay on your machine (`$HERMES_HOME/field-notes/` by default); nothing is uploaded.
- `--read-only` on `doctor`, `patches`, `drift`, `lint`, `dashboard --format` guarantees no writes
  and no network; `tick` (the cron entry point) refuses it.
- Network: the Telegram Bot API, only when the dashboard is enabled and only to the chat you set
  (the plugin's `hermes field-notes` command gets the bot token from Hermes, for this agent only; the
  scripts never see it, read no `.env` and take no token from the environment); and the
  public GitHub API, without credentials, a few requests every 12 hours to compare your core with
  the latest release (`upstream.check: false` turns off only these GitHub requests).
- `dashboard.memory` (off by default) sends two numbers to that chat: how many facts the agent's memory holds and how
  many are new in a week. They come from `hermes holographic stats`; no text of a fact leaves the memory.
- What goes to Telegram is masked for obvious secrets; a patch note that holds one appears there by its
  id only, with a warning. `lint` names the note.
- Writes: the notes store, `$HERMES_HOME/cache/field-notes-state.json`, the cron script copy in
  `$HERMES_HOME/scripts/`, and the cron job if you run `install_cron.py`. The core is only read.
  Without a dashboard chat, `install_cron.py` sends the job's alerts to the Telegram home channel
  when Hermes has one for this agent, else to
  `local`, where nobody reads them.

## Contributing a pitfall

Found a Hermes pitfall that is not specific to your install? Open a PR adding it to
[`known-pitfalls.md`](skills/hermes-field-notes/references/known-pitfalls.md) in the same format:
affected setups, verbatim symptom, mechanism in the core, workaround, the version you verified it
on, and the upstream issue if there is one.

## Tests

```bash
python -m unittest discover -s tests
```

Standard library only, no network (Telegram is faked). Trigger prompts for the skill:
`tests/evals/evals.json`.

Issues and pull requests are welcome.

## Author

Anton Vaskov — Telegram [@passone](https://t.me/passone), GitHub [itpartypattaya](https://github.com/itpartypattaya).

## License

[MIT](LICENSE)
