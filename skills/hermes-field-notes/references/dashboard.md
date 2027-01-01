# The pinned dashboard

One Telegram message in a chat or forum topic, pinned and edited in place — never a stream of new
messages. It is written by the agent's own bot: `hermes send` cannot edit or pin a message, so the plugin
has a command for it, `hermes field-notes publish`. It runs inside Hermes and gets the bot token from there;
the scripts only start it. With the skill alone, without the plugin, there is no pinned dashboard; nor is
there one under `plugins.isolation: host` (off by default), where Hermes skips the commands of plugins.

## Setup

In `$HERMES_HOME/field-notes.json`:

```json
"dashboard": {"enabled": true, "chat_id": "-1001234567890", "thread_id": "42", "pin": true}
```

- `chat_id` empty → the Telegram home channel of this agent (`/sethome`), topic included. An explicit
  `chat_id` never inherits the home thread; set `thread_id` for a forum topic.
- `bot_token_env`: `TELEGRAM_BOT_TOKEN` (default), or `FIELDNOTES_BOT_TOKEN` for a bot of its own. The value
  lives where Hermes keeps the secrets of this agent: its `.env` (`$HERMES_HOME/.env`) or a secret source set up
  in Hermes. It is never printed; `dashboard --status` says only whether there is one.
- Only a value of this agent's own counts. A token or a home channel that is only in the environment of the
  process (your terminal, systemd `Environment=`, `docker -e`, `op run`) or in the `.env` of the Hermes checkout
  is not used: it may belong to another agent. If the gateway gets its token that way, put it into the `.env` of
  the agent for the dashboard. One exception is Hermes' own: for a name that a secret source supplies it prefers a
  value that is already in its environment, and the dashboard then gets the same one as the gateway would.
- The bot must be an admin with the right to pin messages; otherwise the message is sent and a
  one-line alert says the pin failed.
- `memory`: `true` adds a line about the agent's memory, see [below](#the-memory-line). Off by default.
- `language`: `en` or `ru`; dates use `timezone` (IANA name).

Publish by hand with `fieldnotes.py dashboard --publish` (or `hermes field-notes publish`); the hourly watch (see
`after-update.md`) refreshes it automatically. Without Telegram, `dashboard --format md` gives the
same report as text for any chat.

## What it shows and why

Written for the owner, not for the engineer: a verdict in words, plain descriptions, a legend.

```
🩺 Hermes 0.21.5 — all good ✅                      ← the pinned bar shows only this line

⚙️ Hermes core
Version 0.21.5 · build from main of 29.09.2026
Installed 30.09.2026 — 7 d ago
Newer than the latest release 0.21.5 (24.09.2026)
main has moved on by 3 293 commits since your build

🩹 My patches: 10
✅ Working — 10:
• Codex quota is not reported as a login failure #89401
• …

📒 Notes: 41 · +5 this month · unconfirmed: 1
🧠 Memory: 43 facts · new this week: 3              ← only with "memory": true

✅ works · ❌ lost after an update · ⬆️ fixed in Hermes itself · ❔ check undecided
Checked 07.10 00:31 · refreshed hourly
```

| Part | Source | Why it matters |
|---|---|---|
| Verdict line: all good / patches lost / needs a look (what exactly) / new release out | everything below | the pinned bar is all most people read |
| Version; release or build from main, and its date | release tag in git, else `install-stamp.json`; GitHub releases | what the agent actually runs on |
| Installed (date, days ago) | Hermes' bootstrap record, else first seen by the skill | tie "it broke" to an update |
| Latest release: you have it / newer / 🆕 out | GitHub API, `upstream.repo` | whether there is something to update to |
| How far main has moved since your build | GitHub compare API | how stale a main build is |
| Core files edited without a patch note; your own commits | `drift` | those edits vanish on the next update |
| "Core edits are not checked", "Commits after vX.Y.Z … cannot tell" | no `.git`, or no `origin/<branch>` in it | an unchecked core is never called unmodified |
| My patches, grouped: lost, undecided, fixed in Hermes, working | `patches check` + `patch_what` | the main signal after an update, in plain words |
| Notes: total, new this month, to re-check after the update, unconfirmed | frontmatter | which knowledge may be stale |
| Memory: facts, new this week | `hermes holographic stats`, if switched on | does the agent still remember new things |
| Legend and "checked at" | — | how to read it and how fresh it is |

The patch list stays open up to 15 working patches; longer lists fold into an expandable quote.
Lines with nothing to say (no drift, nothing stale) are left out.

## The memory line

```json
"dashboard": {"enabled": true, "chat_id": "-1001234567890", "thread_id": "42", "memory": true}
```

One line under the notes: how many facts the memory of this agent holds, and how many of them are new in seven days
(left out when none is). It works with the holographic memory plugin (`memory.provider: holographic`) 0.63.0 or later.

- **What leaves the memory**: two numbers, to everybody who can read the chat. No text of a fact: the check runs `hermes
  holographic stats` for this agent, takes the two numbers of its answer and drops the rest, error messages too.
- **Only in a chat that `chat_id` names.** With an empty `chat_id` there is no line: `/sethome` moves the home channel, and
  other people would see the numbers. If you name another chat, the line goes there with the new message; the old message
  stays in the old chat with the last numbers it had, so delete it.
- The hourly check asks, every 6 hours or so, before it publishes: after you switch the line on, it appears with the next
  check, not with `dashboard --publish`. It waits 20 s at most, and asks only when the publication keeps its own 90 s.
  With the default `watch.timeout_sec` of 180 that leaves 18 s for the check of the core and the notes; if yours takes
  longer, `doctor` says so, and a higher value helps.
- No answer: the last numbers stay for a day, then the line goes; the check tries again every hour. When there is nothing
  to count (no store yet, a store for each person or chat, a store outside the home of this agent) the line goes at once.
  Neither raises an alert; `fieldnotes.py doctor` says why under "memory line".

## Version check

Every `upstream.check_hours` (default 12) the skill asks the GitHub API, without credentials, for
the latest stable release of `upstream.repo` (default `NousResearch/hermes-agent`) and compares the
installed commit with it and with `upstream.branch` (default `main`): three requests. The answer is
cached in the state; on errors the last good answer stays and the line says so. A new release
triggers one alert. `upstream.check: false` stops the GitHub calls (the dashboard still talks to
Telegram while it is enabled); `--read-only` never calls the network.

`dashboard --refresh` asks GitHub now, whatever the cache age — for an explicit "update the
dashboard". `--force` does not: it only re-edits the message, so without `--refresh` an edited
post with a new check time can still show an old release. Never clear the state by hand for
this: the state also keeps the dashboard message id, and losing it creates a duplicate post.
A new release found by a dashboard run is printed as the same `🆕` line the tick would send —
the run moves the cached tag, so the tick would not see it as new. A failed refresh prints
`⚠️ upstream refresh failed` and the dashboard keeps the last good answer.

## Behaviour

- Sent once, then pinned; the message id is stored at once, so a later failure never causes a
  second message. A failed pin is retried on the next run without resending.
- Unchanged content → no request at all; the "checked at" line is refreshed every
  `freshness_hours` (default 6).
- Deleted message → sent and pinned again, with a one-line alert. That shows at the next edit: when something
  changes, at the latest after `dashboard.freshness_hours` (6), or at once with `dashboard --publish --force`.
  A message that somebody unpinned stays unpinned: pin it again by hand. `chat not found` is not a deleted message:
  the id is kept until the bot is back in the chat.
- Rate limits are honoured (`retry_after`). A send that got no answer (timeout, 5xx) may have
  reached the chat, so it is never repeated automatically: one alert, then the owner checks the chat
  and runs `dashboard --publish --force`. The mark is written before the request, so a run killed
  while sending does not post twice either. A message that can no longer be edited keeps its id and
  reports the error; only a deleted message is sent again.
- `dashboard --publish` exits with 1 and prints the reason when the message was not published. A failed
  pin is printed too, but the exit code stays 0: the message itself is up to date.
- Secrets: every text is masked. A patch note in which `lint` sees a secret is shown by its id and a
  warning, without its label, link and command.
- An update of the core first seen by `dashboard --publish` is still reported by the next hourly run.
- State lives in `$HERMES_HOME/cache/field-notes-state.json`, keyed by profile, bot, chat and
  thread: moving the dashboard to another chat starts a new message there.
