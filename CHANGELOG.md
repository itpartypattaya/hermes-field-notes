# Changelog

## 1.8.0 — 2027-01-02

- **Pitfalls from a log you keep anyway become notes.** Name the files in `candidates.files` and mark a pitfall with 🪤
  there. `candidates` shows the new marked paragraphs word for word; `new … --from-candidate <id>` makes a note of the one
  you agree to, and `candidates --reject <id…>` puts the others away for good. What stood in the files before is not
  offered. If the text was changed after you saw it, nothing is written and you are asked again. A paragraph with a secret
  is named by its place only. Off until you name a file: `references/candidates.md`.
- `hermes field-notes candidates` tells another plugin how many wait, without a word of their text.

## 1.7.0 — 2027-01-02

- **A calmer dashboard, for a phone.** When every patch works, the heading says so and the list is folded; what is lost,
  undecided or fixed in Hermes stays open. The notes list what is there to do on lines of their own. The installed version
  and its age share a line, a new release is a short line, and the legend is gone: every icon has its words next to it.
- A word like `/new` in the description of a patch is no longer a command that a tap sends to the chat.
- "4 days ago" instead of "4 d ago", in Russian with the right form of the word. "+0 this month" is left out.

## 1.6.0 — 2027-01-02

- **A line about the agent's memory on the pinned dashboard**: «🧠 Memory: 43 facts · new this week: 3». Off by default;
  switch it on with `"memory": true` in `dashboard`, next to an explicit `chat_id` (the line never goes to the home
  channel). It needs the [holographic memory plugin](https://github.com/itpartypattaya/hermes-plugin-holographic) 0.63.0
  or later as the memory of the agent. Every 6 hours or so the hourly check runs `hermes holographic stats`, and two
  numbers go to the chat of the dashboard; no text of a fact leaves the memory. Without an answer there is no line and no
  alert: `doctor` says why.
- The English dashboard says "21 commits", not "21 commit".

## 1.5.1 — 2027-01-01

- **A new Hermes release is told again.** Hermes publishes a canary build almost every day, and after about ten of
  them the last full release fell out of the page this plugin read: the dashboard lost the line about it, and the
  next release came without an alert. Now GitHub is asked for the latest full release itself. An answer
  without one (no release, or a mistyped `upstream.repo`) is shown as a failed check and no longer wipes the last
  good one.
- **Secrets are read the way rule 11 of the plugin catalog asks**: one name at a time, through
  `agent.secret_scope.get_secret`. The manifest now names all four: the two bot tokens, `TELEGRAM_HOME_CHANNEL` and
  `TELEGRAM_HOME_CHANNEL_THREAD_ID`. As before, only what this agent holds counts, never a value from the terminal
  or of another agent (`dashboard.md` names one exception, for secret sources).
- **A token that only the environment of the process holds** (systemd `Environment=`, `docker -e`, `op run`) has
  not been used since 1.5.0. `dashboard.md` and the error now say so: put it into the `.env` of the agent.
- An answer of Telegram that was cut off, or the page of a proxy in its place, counts as "no answer" instead of
  ending the publication with a Python error.
- One hostile `checks.json` (a NUL in a path, endless nesting, a number of thousands of digits) is `UNKNOWN` by
  itself; it used to stop the check of all patches.
- A home channel topic that is not a number is named as the reason; a script started by a Python without Hermes
  says what to do.
- README: moving from the skill to the plugin. `dashboard.md`: when a deleted message is noticed, and that an
  unpinned one stays so.

## 1.5.0 — 2026-12-31

**The bot token stays inside Hermes** (rule 11 of the Hermes plugin catalog).

- **The package is a native plugin now** (`plugin.yaml` instead of `plugin.json`) with one command,
  `hermes field-notes publish`. It posts, edits and pins the dashboard with the token Hermes hands it. The
  scripts read no `.env` and take no Telegram value from the environment; setup checks ask
  `hermes field-notes status`, which prints no values.
- **What to do:** the pinned dashboard needs the plugin enabled. If you installed the skill alone, install the
  plugin; everything else works without it. The message, its id and `field-notes.json` stay as they are.
- **`dashboard.bot_token_env`** is `TELEGRAM_BOT_TOKEN` or `FIELDNOTES_BOT_TOKEN`. Another name is refused, and so
  is a value that is not a bot token: before, the key of another service named there by mistake went to Telegram.
- **The chat of another agent is never taken.** Hermes answers for the agent whose home is checked, also after
  `hermes profile use`. The home channel from `config.yaml` works too.
- **A broken or hanging Hermes costs the dashboard, not the alerts.** What the check found is saved first, and
  Hermes gets only the time that is left before `watch.timeout_sec`.
- **`install_cron.py` makes no job that tells nobody.** When it cannot ask Hermes for the home channel, it wants
  `--deliver`. With the skill alone that is always so, unless `dashboard.chat_id` is set.
- A new release found by a publication that was killed is told by the next check.
- Hermes 0.21.6 or newer.

## 1.4.0 — 2026-12-24

Fixes from a full review of 1.3.1. The core version was checked on the release tags 0.21.6–1.0.8.

**Core and patches**

- **The core version** comes from the release tag. Since Hermes 1.0.7 `pyproject.toml` says a frozen `1.0.6`, so
  1.0.8 was shown as 1.0.6, a patch for 1.0.7+ became a silent `N/A`, and one for older releases a false `MISSING`.
  On a build from `main` the version is the newest release merged into it, not the nearest candidate tag. A
  checkout without tags reads `install-stamp.json` of the same commit. A bare copy is `UNKNOWN (version_unknown)`:
  name it with `--core-version`.
- **A build from `main`** no longer lists Hermes' own commits and files as local edits: `drift` compares with the
  common ancestor with `origin/<upstream.branch>`. Without that branch in the checkout it says that the commits
  after the release cannot be told apart. `drift --json` has the new field `local_commits`.
- **"No patches — the core is unmodified"** is said only when that was checked.
- **A patch note with a broken `status` or `type`** is `UNKNOWN (bad_note)` instead of leaving the check.
- **File names with non-Latin letters** are matched with their patch notes.

**What leaves the machine**

- A patch note that holds a secret appears on the dashboard and in alerts by its id and a warning only; all other
  texts there are masked. New kinds in the mask and in `lint`: a bot token inside a Bot API URL, `password=…`,
  `Authorization: Basic …`, `npm_…`. A user name in a path no longer takes the following words with it. A
  function call (`password=getpass()`) is not a password; a string passed to one (`password=SecretStr("…")`) is.
- **Config types are checked.** `"enabled": "false"` (a string) used to switch publishing on; now it is an error
  that names the setting, before any request. The same for `pin`, `upstream.check`, numbers and lists.
- The re-apply command in an alert quotes the path, and is not printed for a name with shell characters.
  `lint` does not check links to absolute and network paths.

**Dashboard and state**

- `dashboard --publish` exits with 1 and prints the reason when the message was not published.
- A run killed while sending does not post a second message. `chat not found` no longer drops the message id.
- An update of the core first seen by `dashboard --publish` is still reported by the next hourly run.
- A state file with a broken part no longer stops every run: that part starts anew, a copy is kept.
- The cached release belongs to its `upstream.repo` and `branch`.
- `dashboard.max_patches` is gone from the defaults and the example: it never did anything. A config that has it
  still loads.

**Notes and setup**

- **`search` takes an error text as it is:** quotes and common words are ignored, exact matches come first, and
  notes with only part of the words are shown as partial matches.
- `index` and `migrate` keep a hand-written `INDEX.md` as `INDEX.old.md` before replacing it. A repeated
  `migrate` copies a missing `.checks.json`; a different one is a conflict.
- `new --title` keeps backslashes and quotes; an apostrophe in plain text is not an open quote; `tags: a, b` works.
- `install.py` explains a core that was not found and errors in notes instead of printing a piece of JSON.
  `install_cron.py` names a paused job and the command that resumes it, exit code 1.
- The hourly watch and the installers start their child processes with an empty stdin.
- The tests delete their temporary folders on Windows too.

## 1.3.1 — 2026-12-04

- **`dashboard --refresh`** asks GitHub for the latest release now, ignoring `upstream.check_hours`.
  Before, "update the dashboard with the current release" had no honest path: `--force` only
  re-edits the message, and an agent cleared `upstream.fetched_at` in the state file by hand —
  one wrong edit there loses the dashboard message id and duplicates the post.
- **A new release found by `dashboard` is reported**, not dropped. The run moves the cached tag,
  so the next tick saw nothing new and the `🆕` alert never came. A failed `--refresh` says so.

## 1.3.0 — 2026-11-24

Checked against Hermes v0.23.3: the scripts, `patches check`, `drift`, `doctor`, `lint` and the plugin install
scan (moved to `hermes_cli/plugins_install_scan.py`, same `plugin-guard-v15`) work unchanged. The check found one
real trap: a core without `.git`.

- **A core without `.git`** (Docker, Nix, the desktop app, a `git archive` copy) says `0.0.0` in
  `pyproject.toml`. The skill then picked a patch's edition without bounds — the fallback for older
  releases — and checked the wrong files: on 0.23.3 two real patches showed a false `MISSING`.
  - The version and commit now come from `install-stamp.json`, which Hermes itself reads in that case.
    A placeholder stamp (all-zero commit), a broken or empty one is ignored.
  - With no version at all, a bounded edition first means `UNKNOWN (version_unknown)`, not a blind pick.
    An edition without bounds still wins when it comes first.
  - New common option `--core-version X.Y.Z` names the release for a bare copy.
  - The release check compares the stamp's commit with GitHub, and no longer calls a `0.0.0` core "older".
- **Pitfalls and recipes:** two core paths moved in 0.23.2 (`tools/cronjob_job_args.py` →
  `cron/job_args.py`, `tools/send_message_senders.py` → `gateway/outbound/senders.py`). The pitfalls
  themselves are still verified against 0.22.0.

## 1.2.6 — 2026-10-15

Fixes from a full review of 1.2.5 in the Antigravity CLI. 10 of its 12 findings were confirmed against
the code and fixed. One was not a bug: `core_returned` on a git checkout. Moving forward to a revision seen
before is an update, and the tests pin that. The review also led to one more fix: the documented cron
setup command used a stale interpreter.

- **`doctor` and `patches check`:** a `MISSING` patch now wins over an `UNKNOWN` neighbour (exit 2, not 3).
  The verdict line names every status that needs a look: `MISSING`, `UNKNOWN` and `UPSTREAMED`.
  It no longer says "signs in place" when a patch looks fixed upstream or none applies (`N/A`).
- **Multi-target patch:** one target is gone, another still carries the local edit, and the upstream
  signs are present. This is now `UNKNOWN (conflict)`, not `UPSTREAMED`.
- **Release check with a local commit:** GitHub does not know a commit that was never pushed, so it
  answered 404, and the dashboard showed an error for 12 hours. The check now falls back to the version
  number.
- **`dashboard` without `--publish`** keeps the GitHub answer it fetched, so repeated views do not call
  the API each time.
- **Usage errors** exit with 1. Exit code 2 still means "a patch is MISSING".
- **`fieldnotes-watch.py`:**
  - it writes UTF-8 whatever the locale, so a latin-1 locale or a Windows pipe no longer crashes it on an emoji;
  - each kind of failure is throttled apart, so an hourly timeout no longer hides a broken install for 24 hours.
- **`install.py --check`** reads `.env` the way `fieldnotes.py` does: `export NAME=…`, spaces around `=`,
  quotes.
- **`install_cron.py`:**
  - it re-runs itself with the interpreter Hermes runs on: the active package-manager environment from
    `installs/<key>/facts.json`, else the legacy `<hermes-agent>/venv`. Since 0.22 the documented
    `hermes-agent/venv/bin/python` can be a stale environment left behind. The docs now say `python3`;
  - without `--deliver` and without a dashboard `chat_id`, alerts go to the Telegram home channel when
    `TELEGRAM_HOME_CHANNEL` is set, not to `local`.
- Tests: 95 → 109.

## 1.2.5 — 2026-10-14

Checked against Hermes 0.22.0 (`e06df9c`, Python 3.14):
- `hermes plugins install`, `plugins validate` and the skills scanner all pass and report safe;
- the plugin skill loads (`skill_view`, `skills_list`);
- `install.py`, `doctor` (the new SemVer release tags are read correctly), `lint` and `drift` work, and `--read-only` is accepted in both positions;
- the unit tests pass on 3.14;
- the no_agent job runs through the 0.22.0 scheduler, on both the silent and the alert path.

The catalog rules of 0.22.0 (rule 9, "no runtime overrides of Hermes core") do not touch this skill: its scripts only read the core. No code change was needed; the content was updated.

- **Known pitfalls** re-verified against 0.22.0 (42 entries):
  - Moved to "fixed upstream":
    - `hermes update` following `main` — since 0.21.7 it follows tagged releases;
    - the holographic fact store — it left core in 0.22.0 for a catalog plugin.
  - Partly fixed: skills added mid-chat now reach existing conversations, but changed descriptions, persona and memory edits still do not.
  - Updated:
    - package-manager environment generations instead of `<hermes-agent>/venv`;
    - cron re-runs after an unreachable model;
    - new runtime keys in `jobs.json`;
    - the `session_reset` startup notice;
    - the autostash left after a killed update.
- **Patch recipes:** anchors unchanged in 0.22.0; the four bugfixes are still needed (upstream issues open).
- Version only, no code change; 95 tests.

## 1.2.4 — 2026-10-11

- **Common options before the command.** `fieldnotes.py --read-only doctor` failed with
  "unrecognized arguments: --read-only" (exit 2): `--read-only`, `--json`, `--root`, `--hermes-home`,
  `--hermes-root` and `--config` were accepted only after the subcommand, while agents naturally put
  them first. Both positions work now. The subcommand copies use `argparse.SUPPRESS`, so a flag given
  first is not reset by the subcommand's default. `tick` still refuses `--read-only` in either position.
  Found by the agent itself on Hermes 0.21.6.
- Tests: 94 → 95.

## 1.2.3 — 2026-10-08

Checked against Hermes 0.21.6 (`818c13b`):
- the plugin installs with `hermes plugins install`, and `plugins validate` and the skills scanner both say safe;
- the plugin skill loads;
- `install.py`, `doctor`, `lint`, `drift` and `install_cron.py` work;
- the no_agent job runs through the 0.21.6 scheduler, on both the silent and the alert path.

No code change was needed; the content was updated.

- **Known pitfalls** re-verified against 0.21.6 (42 entries).
  - Moved to "fixed upstream":
    - reasoning delivered as the answer — promotion is now gated by route;
    - a temporary `HERMES_HOME` rewriting the launcher;
    - duplicate YAML keys.
  - Updated:
    - plugin skills reach the index with their full description;
    - `session_reset` notice;
    - cron `last_failure`;
    - `hermes update --channel stable`;
    - gateways paused before the checkout;
    - background processes on gateway shutdown.
  - New: `hermes update` parks local core edits in `git stash` when it cannot restore them.
- **Patch recipes:** the reasoning recipe is marked fixed in 0.21.6, with the upstream sign for its
  checks. The other four bugfixes are still needed.
- **After an update:** for `MISSING`, look at `git stash list` first.
- Tests cover the 0.21.6 tag scheme (`v0.21.6`, `rc.N-v…`, `abandoned-rc.N-v…`, `+canary`): 93 → 94.

## 1.2.2 — 2026-10-09

Fixes ported from [field-notes 2.0.1](https://github.com/itpartypattaya/field-notes/releases/tag/v2.0.1),
found by a Codex CLI review of the sibling skill that shares this code.

- **Locks** (the store lock and the cron/doctor state lock) are OS file locks (`fcntl.flock` /
  `msvcrt.locking`): the OS releases them when the owner exits, and a live owner's lock is never broken
  by age. A long `tick` (slow Telegram calls) can no longer be overtaken by a second run.
- **`migrate`** reads the legacy `**Date:** · **Area:** · **Status:**` line only right after the first
  `# Title`; the same line in a code block is no longer taken as the note's metadata. A file whose first
  line is `---` followed by spaces is treated as frontmatter and, if damaged, skipped.
- **Frontmatter parser** reports unclosed quotes and lists instead of accepting them; a backslash before
  a closing quote is handled (`"C:\\" # comment`).
- **Masking** in `issue-draft`: user names with spaces, Git Bash `/c/Users/…` paths, `C:/Users/…` with
  forward slashes and Claude project slugs (`C--Users-<name>-…`).
- **Secret patterns** (shared by `issue-draft` and `lint`): Telegram bot tokens ending in `-`, all
  `gh*_` tokens, GitLab `glpat-` and friends, lower-case `bearer`, Google API keys, Stripe keys, JWTs.
- **`lint`**: dates must be exactly `YYYY-MM-DD` (Python 3.11+ also parses `20260101` and week dates);
  an unsupported `schema_version` is an error.
- **`search`**: short and technical terms (`r`, `go`, `C++`, `C#`) are matched as whole words, so `go`
  no longer matches `google` and `r` no longer matches everything.
- **`root --json`** prints JSON.
- Tests: 84 → 93.

## 1.2.1 — 2026-10-07

Fixes from a Codex CLI review: secret masking of whole PEM blocks, `tick` refuses `--read-only`, no false
OK/UPSTREAMED, pending alerts survive an interrupted run, no automatic resend after an uncertain send,
lock ownership, a store lock, drift counts untracked files and local commits, rollback by ancestry,
prerelease ordering, migration status mapping.

## 1.2.0 — 2026-10-07

Patch recipes: five core bugfixes and five customization ideas with checks and upstream status.

## 1.1.0 — 2026-10-06

Readable dashboard, core vs the latest release and `main`, banners.

## 1.0.0 — 2026-10-06

First release: pitfalls with root cause, a registry of local core patches checked after every
`hermes update`, an optional pinned Telegram dashboard.
