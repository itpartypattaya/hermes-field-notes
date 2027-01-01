"""A stand-in for the parts of Hermes the plugin touches, laid out as a checkout: `hermes_cli/main.py`,
`agent/secret_scope.py`, `gateway/config.py`, `hermes_constants.py`.

It runs as a separate process, as the real `hermes` does, loads the real plugin of this repository and
answers `hermes field-notes …`. What the agent holds is in `<home>/vault.json`; it is never in the
environment. Requests to Telegram do not leave the process: they are written to `<home>/telegram.jsonl`.
"""

from __future__ import annotations

import json
import re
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
from agent.secret_scope import Environ, held
# at its start the real one loads the agent's own values over the environment, then fills the gaps from the
# `.env` of its checkout, which all agents share
os.environ.update(held(home))
shared = Path(__file__).resolve().parents[1] / "shared.json"
if shared.is_file():
    for key, value in json.loads(shared.read_text(encoding="utf-8")).items():
        os.environ.setdefault(key, value)
os.environ.__class__ = Environ  # from here on the plugin is watched
if argv[:1] == ["holographic"]:  # the memory plugin, when it is the one in use: what it says is in memory.json
    with open(home / "memory_asked.txt", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(argv[1:]) + "\\n")
    memory = home / "memory.json"
    if not memory.is_file():
        print("hermes: 'holographic' is not a `hermes` command.", file=sys.stderr)
        sys.exit(2)
    answer = json.loads(memory.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(prog="hermes holographic")
    parser.add_argument("action", choices=["map", "stats"])
    parser.add_argument("--home")
    asked_for = parser.parse_args(argv[1:]).home
    if asked_for and os.path.realpath(asked_for) != os.path.realpath(home):
        sys.exit(3)
    print(answer.get("err", ""), file=sys.stderr)
    print(answer["out"], flush=True)
    import time
    time.sleep(answer.get("sleep", 0))
    sys.exit(answer.get("code", 0))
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

_scope, _strict = None, False


def note(how, name):
    with open(Path(os.environ["HERMES_HOME"]) / "asked.txt", "a", encoding="utf-8") as fh:
        fh.write(how + " " + name + "\\n")


class Scope(dict):
    """All the agent holds. Hermes looks names up in it; a plugin that does so goes round get_secret."""
    def get(self, name, default=None):
        note("mapping", name)
        return dict.get(self, name, default)

    def __getitem__(self, name):
        note("mapping", name)
        return dict.__getitem__(self, name)


class Environ(type(os.environ)):
    """The environment of the process, where the value of another agent may be."""
    def __getitem__(self, name):
        if "TELEGRAM" in name or name.endswith(("_TOKEN", "_KEY")):
            note("environ", name)
        return super().__getitem__(name)

    def quiet(self, name):
        try:
            return super().__getitem__(name)
        except KeyError:
            return None


def held(home):
    vault = Path(home) / "vault.json"
    return json.loads(vault.read_text(encoding="utf-8")) if vault.is_file() else {}


def build_profile_secret_scope(home):
    return Scope(held(home))


def set_multiplex_context(active):
    global _strict
    assert _scope is not None, "strict before there is a scope: every read in between would be an error"
    before, _strict = _strict, active
    return ("context", before)


def reset_multiplex_context(token):
    global _strict
    assert token[0] == "context"
    _strict = token[1]


def set_secret_scope(secrets, *, profile_home):
    global _scope
    assert profile_home == os.environ["HERMES_HOME"]
    before, _scope = _scope, secrets
    return ("scope", before)


def reset_secret_scope(token):
    global _scope
    assert token[0] == "scope" and not _strict
    _scope = token[1]


def read(name, default=None):
    """The rules of the real get_secret (0.21.6 and 1.1.2): the scope, then the environment, which a process that
    serves several agents never asks; there a read outside a scope is an error."""
    if _scope is not None and dict.get(_scope, name) is not None:
        return dict.get(_scope, name)
    if _strict:
        if _scope is None:
            raise RuntimeError("UnscopedSecretError: " + name)
        return default
    value = os.environ.quiet(name)
    return default if value is None else value


def get_secret(name, default=None):
    note("get_secret", name)
    return read(name, default)
'''

GATEWAY = '''
import enum, json, os
from pathlib import Path
from types import SimpleNamespace
from agent.secret_scope import read


class Platform(enum.Enum):
    TELEGRAM = "telegram"


class Config:
    def get_home_channel(self, platform):
        """From the secrets, for a platform that is set up; else what /sethome wrote to config.yaml."""
        chat = read("TELEGRAM_HOME_CHANNEL") if read("TELEGRAM_BOT_TOKEN") else None
        if chat:
            return SimpleNamespace(chat_id=chat, thread_id=read("TELEGRAM_HOME_CHANNEL_THREAD_ID"))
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


def remember(home, current=0, new=0, **answer):
    """What `hermes holographic stats` of this agent does from now on: *out*, *err*, *code*, *sleep*."""
    answer.setdefault("out", json.dumps({"schema_version": 1, "current": current, "new_7d": new}))
    (Path(home) / "memory.json").write_text(json.dumps(answer), encoding="utf-8")


def memory_questions(home):
    """The arguments of every `hermes holographic …` of this agent, in order."""
    path = Path(home) / "memory_asked.txt"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


def asked(home):
    """{(how, name)}: every secret the plugin looked up. `get_secret` is the way rule 11 of the catalog names."""
    path = Path(home) / "asked.txt"
    return {tuple(line.split(" ", 1)) for line in path.read_text(encoding="utf-8").splitlines()} if path.is_file() else set()


def declared():
    """The names `plugin.yaml` tells the user about."""
    manifest = (PLUGIN / "plugin.yaml").read_text(encoding="utf-8")
    return set(re.findall(r"^  - name: (\w+)", manifest.split("optional_env:")[1], re.MULTILINE))


def requests(home):
    """[(method, token, payload)] in order."""
    path = Path(home) / "telegram.jsonl"
    out = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        payload = json.loads(line)
        bot, method = payload.pop("url").rsplit("/", 2)[-2:]
        out.append((method, bot[len("bot"):], payload))
    return out
