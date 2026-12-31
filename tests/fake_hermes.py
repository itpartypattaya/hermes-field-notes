"""A stand-in for the parts of Hermes the plugin touches, laid out as a checkout: `hermes_cli/main.py`,
`agent/secret_scope.py`, `gateway/config.py`, `hermes_constants.py`.

It runs as a separate process, as the real `hermes` does, loads the real plugin of this repository and
answers `hermes field-notes …`. What the agent holds is in `<home>/vault.json`; it is never in the
environment. Requests to Telegram do not leave the process: they are written to `<home>/telegram.jsonl`.
"""

from __future__ import annotations

import json
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]

MAIN = '''
import argparse, importlib.util, io, json, os, sys, urllib.request
from pathlib import Path

argv = sys.argv[1:]
if argv[:1] == ["-p"]:
    argv = argv[2:]
else:  # as the real one: without -p the root home gives way to the agent of `hermes profile use`
    home = Path(os.environ["HERMES_HOME"])
    sticky = home / "active_profile"
    if home.parent.name != "profiles" and sticky.is_file():
        os.environ["HERMES_HOME"] = str(home / "profiles" / sticky.read_text().strip())
home = Path(os.environ["HERMES_HOME"])
argv_env = sorted(k for k in os.environ if "TELEGRAM" in k or "BOT_TOKEN" in k)
(home / "seen_env.json").write_text(json.dumps(argv_env))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.secret_scope import build_profile_secret_scope
# at its start the real one loads the agent's own values over the environment, then fills the gaps from the
# `.env` of its checkout, which all agents share
os.environ.update(build_profile_secret_scope(home))
shared = Path(__file__).resolve().parents[1] / "shared.json"
if shared.is_file():
    for key, value in json.loads(shared.read_text(encoding="utf-8")).items():
        os.environ.setdefault(key, value)
if (home / "plugin_off").exists():
    print("hermes: 'field-notes' is not a `hermes` command.\\nRun `hermes --help` to see all commands.", file=sys.stderr)
    sys.exit(2)


def urlopen(req, timeout=None):
    with open(home / "telegram.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"url": req.full_url, **json.loads(req.data)}) + "\\n")
    return io.BytesIO(json.dumps({"ok": True, "result": {"message_id": 101}}).encode())


urllib.request.urlopen = urlopen
commands = {}


class Ctx:
    def register_skill(self, name, path, *args):
        assert Path(path).is_file(), path

    def register_cli_command(self, name, help, setup_fn, handler_fn=None, description=""):
        commands[name] = (setup_fn, handler_fn)


spec = importlib.util.spec_from_file_location("hermes_plugins.fn", os.path.join(%(plugin)r, "__init__.py"),
                                              submodule_search_locations=[%(plugin)r])
module = importlib.util.module_from_spec(spec)
sys.modules["hermes_plugins"] = type(sys)("hermes_plugins")
sys.modules["hermes_plugins.fn"] = module
spec.loader.exec_module(module)
module.register(Ctx())
parser = argparse.ArgumentParser(prog="hermes")
subs = parser.add_subparsers(dest="command")
for name, (setup, handler) in commands.items():
    p = subs.add_parser(name)
    setup(p)
    p.set_defaults(func=handler)
args = parser.parse_args(argv)
args.func(args)  # the real one drops the return value too
'''

SECRETS = '''
import json, os
from pathlib import Path


def build_profile_secret_scope(home):
    vault = Path(home) / "vault.json"
    return json.loads(vault.read_text(encoding="utf-8")) if vault.is_file() else {}


def get_secret(name, default=None):
    """As the real one: the agent's own value, else the process environment."""
    return build_profile_secret_scope(os.environ["HERMES_HOME"]).get(name, os.environ.get(name, default))
'''

GATEWAY = '''
import enum, json, os
from pathlib import Path
from types import SimpleNamespace


class Platform(enum.Enum):
    TELEGRAM = "telegram"


class Config:
    def get_home_channel(self, platform):
        """From the environment, for a platform that is set up; else what /sethome wrote to config.yaml."""
        chat = os.environ.get("TELEGRAM_HOME_CHANNEL") if os.environ.get("TELEGRAM_BOT_TOKEN") else None
        if chat:
            return SimpleNamespace(chat_id=chat, thread_id=os.environ.get("TELEGRAM_HOME_CHANNEL_THREAD_ID"))
        saved = Path(os.environ["HERMES_HOME"]) / "sethome.json"
        return SimpleNamespace(**json.loads(saved.read_text())) if saved.is_file() else None


def load_gateway_config():
    return Config()
'''

CONSTANTS = '''
import os
from pathlib import Path


def get_hermes_home():
    return Path(os.environ["HERMES_HOME"])
'''


def write(core, broken=False):
    """Lay the stand-in out in *core*. *broken*: as after an update that stopped half-way."""
    files = {"hermes_cli/__init__.py": "", "agent/__init__.py": "", "gateway/__init__.py": "",
             "hermes_cli/main.py": "import a_module_the_update_removed\n" if broken else MAIN % {"plugin": str(PLUGIN)},
             "agent/secret_scope.py": SECRETS, "gateway/config.py": GATEWAY, "hermes_constants.py": CONSTANTS}
    for rel, text in files.items():
        path = Path(core) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def give(home, **secrets):
    """What this agent holds. None removes a name."""
    path = Path(home) / "vault.json"
    own = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    own.update(secrets)
    path.write_text(json.dumps({k: v for k, v in own.items() if v is not None}), encoding="utf-8")


def requests(home):
    """[(method, token, payload)] in order."""
    path = Path(home) / "telegram.jsonl"
    out = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        payload = json.loads(line)
        bot, method = payload.pop("url").rsplit("/", 2)[-2:]
        out.append((method, bot[len("bot"):], payload))
    return out
