"""`hermes field-notes`: the part that needs the bot token, so it runs inside Hermes; and a number for other plugins.

Hermes gives cron scripts no bot token, on purpose. The scripts of the skill therefore never ask for it:
they check the core and the notes, and start this command to post the result. The token comes from
`agent.secret_scope.get_secret` under a name that `plugin.yaml` declares, goes into requests to
api.telegram.org and nowhere else.
"""

import contextlib
import importlib.util
import json
import os
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "skills" / "hermes-field-notes" / "scripts" / "fieldnotes.py"


def setup(parser):
    actions = parser.add_subparsers(dest="action", required=True)
    publish = actions.add_parser("publish", help="post, edit or pin the dashboard message")
    publish.add_argument("--force", action="store_true", help="edit the message even if nothing changed")
    publish.add_argument("--refresh", action="store_true", help="ask GitHub for the latest release now")
    publish.add_argument("--queue", action="store_true", help="leave alerts to the next hourly check (used by it)")
    status = actions.add_parser("status", help="is there a bot token and a chat, as JSON; no values")
    candidates = actions.add_parser("candidates", help="how many marked pitfalls wait for a decision, as JSON; no text")
    for action in (publish, status, candidates):
        action.add_argument("--home", help="refuse to work for another Hermes home than this one")
        action.add_argument("--config", help="config file (default: <home>/field-notes.json)")
        action.add_argument("--root", help="notes store (default: <home>/field-notes)")
        action.add_argument("--hermes-root", help="hermes-agent checkout the patches are checked against")
        action.add_argument("--core-version", help="release of a checkout without .git or install stamp")


def _fieldnotes():
    spec = importlib.util.spec_from_file_location("hermes_field_notes_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def _secrets_of(home):
    """Inside, `get_secret` answers with what this agent holds, and with nothing for a name it lacks.

    A command starts without a secret scope, and there `get_secret` takes a missing name from the environment. That
    may hold another agent's: from the terminal, or from the `.env` of the checkout all agents share. A dashboard
    sent by a foreign bot or to a foreign chat is worse than none. So the command reads in the scope of its agent,
    bound as Hermes does it in cron for the job of an agent other than its own (`cron/scheduler.py`)."""
    from agent import secret_scope

    scope = secret_scope.set_secret_scope(secret_scope.build_profile_secret_scope(home), profile_home=str(home))
    strict = secret_scope.set_multiplex_context(True)  # without it a miss still falls back to the environment
    try:
        yield
    finally:
        secret_scope.reset_multiplex_context(strict)
        secret_scope.reset_secret_scope(scope)


def _home_channel():
    """(chat, thread) of the Telegram home channel, "" for a missing part."""
    from agent.secret_scope import get_secret

    chat = (get_secret("TELEGRAM_HOME_CHANNEL") or "").strip()
    if chat:
        return chat, (get_secret("TELEGRAM_HOME_CHANNEL_THREAD_ID") or "").strip()
    from gateway.config import Platform, load_gateway_config

    home = load_gateway_config().get_home_channel(Platform.TELEGRAM)  # /sethome writes to config.yaml
    chat = str(home.chat_id or "").strip() if home else ""
    return (chat, str(home.thread_id or "").strip()) if chat else ("", "")


def target(fn, ctx):
    """(token, chat, thread, where the chat comes from). A missing part is ""."""
    from agent.secret_scope import get_secret

    name = fn.token_name(ctx)
    dashboard = ctx.cfg.get("dashboard") or {}
    chat, thread = (str(dashboard.get(key) or "").strip() for key in ("chat_id", "thread_id"))
    source = "chat_id"
    with _secrets_of(ctx.home):
        token = (get_secret(name) or "").strip()
        if not chat:
            (chat, thread), source = _home_channel(), "home channel"
    if token and not fn.TOKEN_SHAPE.fullmatch(token):
        raise fn.FieldNotesError(f"{name} does not hold a Telegram bot token; nothing was sent")
    if thread and not thread.isdecimal():  # thread_id of the config is checked when the config is read
        raise fn.FieldNotesError("the topic of the Telegram home channel must be a number; nothing was sent")
    return token, chat, thread, source if chat else ""


def _run(fn, args):
    from hermes_constants import get_hermes_home

    home = Path(get_hermes_home())
    if args.home and os.path.realpath(args.home) != os.path.realpath(home):
        raise fn.FieldNotesError(f"Hermes runs for {home}, not for {args.home}")
    args.hermes_home, args.read_only = str(home), False
    ctx = fn.Context(args)
    if args.action == "candidates":
        print(json.dumps(fn.count_candidates(ctx)))
        return fn.EXIT_OK
    token, chat, thread, source = target(fn, ctx)
    if args.action == "status":
        print(json.dumps({"token": bool(token), "token_env": fn.token_name(ctx), "chat": source}))
        return fn.EXIT_OK
    if not token:
        raise fn.FieldNotesError(f"no {fn.token_name(ctx)} among the secrets of this agent; one that is only in the "
                                 "environment does not count (see references/dashboard.md)")
    if not chat:
        raise fn.FieldNotesError("no chat: set dashboard.chat_id or a Telegram home channel (/sethome)")
    return fn.publish_dashboard(ctx, fn.Target(token, chat, thread), force=args.force, refresh=args.refresh,
                                queue=args.queue)


def run(args):
    for stream in (sys.stdout, sys.stderr):  # the report carries emoji; a Windows pipe would crash on them
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    fn = _fieldnotes()
    try:
        code = _run(fn, args)
    except fn.FieldNotesError as exc:
        print(f"fieldnotes: {exc}", file=sys.stderr)
        code = exc.code
    raise SystemExit(code)  # Hermes drops what a handler returns
