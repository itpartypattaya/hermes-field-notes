"""`hermes field-notes`: the part that needs the bot token, so it runs inside Hermes.

Hermes gives cron scripts no bot token, on purpose. The scripts of the skill therefore never ask for it:
they check the core and the notes, and start this command to post the result. The token comes from
`agent.secret_scope` under a name that `plugin.yaml` declares, goes into requests to api.telegram.org and
nowhere else.
"""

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
    for action in (publish, status):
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


def target(fn, ctx):
    """(token, chat, thread, where the chat comes from). A missing part is "".

    `get_secret` would do for a value this agent has. For one it lacks, it answers with the environment, and
    that may hold another agent's: from the terminal, or from the `.env` of the checkout all agents share. A
    dashboard sent by a foreign bot or to a foreign chat is worse than none, so only the agent's own secrets count."""
    from agent.secret_scope import build_profile_secret_scope

    own = build_profile_secret_scope(ctx.home)
    dashboard = ctx.cfg.get("dashboard") or {}
    name = fn.token_name(ctx)
    token = (own.get(name) or "").strip()
    if token and not fn.TOKEN_SHAPE.fullmatch(token):
        raise fn.FieldNotesError(f"{name} does not hold a Telegram bot token; nothing was sent")
    chat = str(dashboard.get("chat_id") or "").strip()
    if chat:
        return token, chat, str(dashboard.get("thread_id") or "").strip(), "chat_id"
    chat = (own.get("TELEGRAM_HOME_CHANNEL") or "").strip()
    if chat:
        return token, chat, (own.get("TELEGRAM_HOME_CHANNEL_THREAD_ID") or "").strip(), "home channel"
    from gateway.config import Platform, load_gateway_config

    for foreign in [key for key in os.environ if key.startswith("TELEGRAM_") and key not in own]:
        del os.environ[foreign]  # this process ends with the command; what is left is /sethome in config.yaml
    home = load_gateway_config().get_home_channel(Platform.TELEGRAM)
    if home is None or not home.chat_id:
        return token, "", "", ""
    return token, str(home.chat_id), str(home.thread_id or ""), "home channel"


def _run(fn, args):
    from hermes_constants import get_hermes_home

    home = Path(get_hermes_home())
    if args.home and os.path.realpath(args.home) != os.path.realpath(home):
        raise fn.FieldNotesError(f"Hermes runs for {home}, not for {args.home}")
    args.hermes_home, args.read_only = str(home), False
    ctx = fn.Context(args)
    token, chat, thread, source = target(fn, ctx)
    if args.action == "status":
        print(json.dumps({"token": bool(token), "token_env": fn.token_name(ctx), "chat": source}))
        return fn.EXIT_OK
    if not token:
        raise fn.FieldNotesError(f"no {fn.token_name(ctx)} for this agent (see references/dashboard.md)")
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
