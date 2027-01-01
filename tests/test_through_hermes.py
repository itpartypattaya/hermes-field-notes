"""The bot token stays inside Hermes: the scripts ask `hermes field-notes` to publish.

Every test here runs the real scripts and the real plugin; only Hermes and Telegram are stand-ins
(`fake_hermes.py`), and they live in another process, as in a real install."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

import fake_hermes
from _helpers import SCRIPTS, HomeCase, fn

TOKEN = "123456789:" + "A" * 35
OTHER = "987654321:" + "B" * 35
CHAT = {"enabled": True, "chat_id": "-1001", "thread_id": "42"}


class ThroughHermes(HomeCase):
    def setUp(self):
        super().setUp()
        self.make_core(files={"a.py": "MARK\n"})
        fake_hermes.write(self.core)
        self.write_patch("2026-01-01-a", "a.py", ["MARK"], patch_short="Patch A")
        self.config(CHAT)

    def tearDown(self):
        """Rule 11 of the plugin catalog, in every test here: the plugin reads the names it declares and no others,
        each through get_secret, never from the environment or from all the secrets of the agent."""
        try:
            allowed = {("get_secret", name) for name in fake_hermes.declared()}
            for path in self.home.rglob("asked.txt"):
                self.assertLessEqual(fake_hermes.asked(path.parent), allowed)
        finally:
            super().tearDown()

    def config(self, dashboard, **cfg):
        (self.home / "field-notes.json").write_text(json.dumps({"dashboard": dashboard, **cfg}), encoding="utf-8")

    def script(self, name, *argv):
        return subprocess.run([sys.executable, str(SCRIPTS / name), *argv], capture_output=True, text=True,
                              encoding="utf-8", timeout=120, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, PYTHONIOENCODING="utf-8"))

    def tick(self):
        proc = self.script("fieldnotes.py", "tick")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def requests(self):
        return fake_hermes.requests(self.home)

    def methods(self):
        return [method for method, _, _ in self.requests()]

    def state_text(self):
        return (self.home / "cache" / "field-notes-state.json").read_text(encoding="utf-8")


class PublishTest(ThroughHermes):
    def test_the_hourly_check_publishes_with_the_token_hermes_holds(self):
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        self.assertEqual(self.tick(), "")
        self.assertEqual(self.methods(), ["sendMessage", "pinChatMessage"])
        _, token, payload = self.requests()[0]
        self.assertEqual((token, payload["chat_id"], payload["message_thread_id"]), (TOKEN, -1001, 42))
        self.assertIn("Patch A", payload["text"])

    def test_a_change_edits_the_same_message_and_an_unchanged_state_asks_nothing(self):
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        self.tick()
        self.tick()
        self.assertEqual(len(self.requests()), 2)
        (self.core / "a.py").write_text("gone\n", encoding="utf-8")
        self.assertIn("Patch «Patch A» is lost", self.tick())
        method, _, payload = self.requests()[-1]
        self.assertEqual((method, payload["message_id"]), ("editMessageText", 101))

    def test_a_token_in_a_file_or_in_the_environment_is_not_taken(self):
        (self.home / ".env").write_text(f"TELEGRAM_BOT_TOKEN={TOKEN}\nTELEGRAM_HOME_CHANNEL=-1005\n", encoding="utf-8")
        os.environ.update(TELEGRAM_BOT_TOKEN=OTHER, TELEGRAM_HOME_CHANNEL="-1006")
        self.assertIn("no TELEGRAM_BOT_TOKEN", self.tick())
        self.assertEqual(self.requests(), [])
        self.assertEqual(json.loads((self.home / "seen_env.json").read_text()), [])

    def test_the_chat_of_another_agent_is_not_taken(self):
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        os.environ["TELEGRAM_HOME_CHANNEL"] = "-1006"
        self.assertIn("no chat", self.tick())
        self.assertEqual(self.requests(), [])

    def hermes(self, *argv):
        """The command typed in a terminal, with whatever that terminal carries."""
        return subprocess.run([sys.executable, "-m", "hermes_cli.main", "field-notes", *argv], capture_output=True,
                              text=True, encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, PYTHONPATH=str(self.core), PYTHONIOENCODING="utf-8"))

    def test_typed_in_a_terminal_of_another_agent(self):
        """The terminal and the shared `.env` of the checkout carry values this agent does not have."""
        for chat in ("-1001", ""):
            for where in ("terminal", "checkout"):
                with self.subTest(chat=chat, where=where):
                    self.config({"enabled": True, "chat_id": chat})
                    foreign = {"TELEGRAM_BOT_TOKEN": OTHER, "TELEGRAM_HOME_CHANNEL": "-1006"}
                    if where == "terminal":
                        os.environ.update(foreign)
                    else:
                        for name in foreign:
                            os.environ.pop(name, None)
                        (self.core / "shared.json").write_text(json.dumps(foreign), encoding="utf-8")
                    proc = self.hermes("publish")
                    self.assertEqual(proc.returncode, 1)
                    self.assertIn("no TELEGRAM_BOT_TOKEN", proc.stderr)
                    if not chat:
                        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
                        self.assertIn("no chat", self.hermes("publish").stderr)
                        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=None)
        self.assertEqual(self.requests(), [])

    def test_a_home_channel_that_only_the_config_holds(self):
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        (self.home / "sethome.json").write_text(json.dumps({"chat_id": "-1008", "thread_id": None}))
        self.tick()
        self.assertEqual(self.requests()[0][2]["chat_id"], -1008)

    def test_a_home_channel_written_by_hand(self):
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        (self.home / "sethome.json").write_text(json.dumps({"chat_id": "", "thread_id": "general"}))
        self.assertIn("no chat", self.tick())
        (self.home / "sethome.json").write_text(json.dumps({"chat_id": " -1008", "thread_id": "42 "}))
        proc = self.script("fieldnotes.py", "dashboard", "--publish")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = self.requests()[0][2]
        self.assertEqual((payload["chat_id"], payload["message_thread_id"]), (-1008, 42))

    def test_a_bot_of_its_own_without_the_main_one_keeps_the_home_channel(self):
        self.config({"enabled": True, "bot_token_env": "FIELDNOTES_BOT_TOKEN"})
        fake_hermes.give(self.home, FIELDNOTES_BOT_TOKEN=OTHER, TELEGRAM_HOME_CHANNEL="-1005")
        self.assertEqual(self.tick(), "")
        self.assertEqual(self.requests()[0][2]["chat_id"], -1005)

    def test_a_token_pasted_as_the_name_is_not_repeated(self):
        self.config({**CHAT, "bot_token_env": TOKEN})
        for said in (self.hermes("publish").stderr, self.tick(), self.script("install.py", "--check").stdout):
            self.assertIn("dashboard.bot_token_env must be", said)
            self.assertNotIn(TOKEN.split(":")[1], said)

    def test_the_home_channel_of_the_agent_is_the_default_chat(self):
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_HOME_CHANNEL="-1005", TELEGRAM_HOME_CHANNEL_THREAD_ID="7")
        self.tick()
        _, _, payload = self.requests()[0]
        self.assertEqual((payload["chat_id"], payload["message_thread_id"]), (-1005, 7))

    def test_every_declared_name_is_used(self):
        """What the plugin page promises is what happens; tearDown watches the other direction."""
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_HOME_CHANNEL="-1005")
        self.tick()
        self.config({"enabled": True, "bot_token_env": "FIELDNOTES_BOT_TOKEN"})
        self.tick()
        self.assertEqual({name for _, name in fake_hermes.asked(self.home)}, fake_hermes.declared())

    def test_a_home_topic_that_is_no_number(self):
        self.config({"enabled": True})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN, TELEGRAM_HOME_CHANNEL="-1005", TELEGRAM_HOME_CHANNEL_THREAD_ID="general")
        self.assertIn("topic of the Telegram home channel must be a number", self.tick())
        self.assertEqual(self.requests(), [])

    def test_the_chosen_agent_does_not_take_the_place_of_the_default_one(self):
        """`hermes profile use work` must not send the default agent's dashboard with the bot of `work`."""
        work = self.home / "profiles" / "work"
        work.mkdir(parents=True)
        (self.home / "active_profile").write_text("work")
        fake_hermes.give(work, TELEGRAM_BOT_TOKEN=OTHER)
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        self.tick()
        self.assertEqual({token for _, token, _ in self.requests()}, {TOKEN})
        self.assertEqual(fake_hermes.requests(work), [])

    def test_an_agent_of_its_own_publishes_with_its_own_bot(self):
        work = self.home / "profiles" / "work"
        (work / "field-notes" / "notes").mkdir(parents=True)
        (work / "field-notes.json").write_text(json.dumps({"dashboard": CHAT, "hermes_root": str(self.core)}), encoding="utf-8")
        fake_hermes.give(work, TELEGRAM_BOT_TOKEN=OTHER)
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        proc = self.script("fieldnotes.py", "tick", "--hermes-home", str(work))
        self.assertEqual((proc.returncode, proc.stdout), (0, ""), proc.stderr)
        self.assertEqual({token for _, token, _ in fake_hermes.requests(work)}, {OTHER})
        self.assertEqual(self.requests(), [])

    def test_a_key_of_another_service_never_leaves(self):
        key = "sk-" + "k" * 40
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=key, OPENAI_API_KEY=key)
        for name in ("TELEGRAM_BOT_TOKEN", "OPENAI_API_KEY"):
            with self.subTest(name=name):
                (self.home / "cache" / "field-notes-state.json").unlink(missing_ok=True)
                self.config({**CHAT, "bot_token_env": name})
                out = self.tick()
                self.assertIn("does not hold a Telegram bot token" if name.startswith("TELEGRAM") else "bot_token_env must be", out)
                self.assertNotIn(key, out + self.state_text())
                self.assertEqual(self.requests(), [])

    def test_a_bot_of_its_own(self):
        self.config({**CHAT, "bot_token_env": "FIELDNOTES_BOT_TOKEN"})
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN, FIELDNOTES_BOT_TOKEN=OTHER)
        self.tick()
        self.assertEqual({token for _, token, _ in self.requests()}, {OTHER})

    def test_the_token_is_not_kept(self):
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        self.tick()
        self.assertEqual(self.methods()[0], "sendMessage")
        self.assertNotIn(TOKEN.split(":")[1], self.state_text())

    def test_by_hand(self):
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        proc = self.script("fieldnotes.py", "dashboard", "--publish")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("dashboard: sent · message 101", proc.stdout)
        proc = self.script("fieldnotes.py", "dashboard", "--publish", "--force")
        self.assertEqual(self.methods(), ["sendMessage", "pinChatMessage", "editMessageText"])
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=None)
        proc = self.script("fieldnotes.py", "dashboard", "--publish")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no TELEGRAM_BOT_TOKEN", proc.stderr)

    def test_flags_reach_hermes(self):
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        other = self.tmp / "other.json"
        other.write_text(json.dumps({"dashboard": {"enabled": True, "chat_id": "-1009"}}), encoding="utf-8")
        proc = self.script("fieldnotes.py", "--config", str(other), "dashboard", "--publish")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.requests()[0][2]["chat_id"], -1009)


class HermesIsNotThereTest(ThroughHermes):
    """The check of the patches must speak above all when Hermes is broken."""

    def lose_the_patch(self, said):
        (self.core / "a.py").write_text("gone\n", encoding="utf-8")
        out = self.tick()
        self.assertIn("Patch «Patch A» is lost", out)
        self.assertIn(said, out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(self.tick(), "")                    # said once, not every hour
        os.environ["FIELDNOTES_NOW"] = "2099-01-01T00:00:00+00:00"
        self.assertIn(said, self.tick())                     # and again after repeat_hours

    def test_a_half_finished_update(self):
        fake_hermes.write(self.core, broken=True)
        self.lose_the_patch("a_module_the_update_removed")

    def test_started_by_a_python_that_has_no_hermes(self):
        """`hermes` is not on PATH and the script was typed with the Python of the system."""
        shutil.rmtree(self.core / "hermes_cli")
        proc = self.script("fieldnotes.py", "dashboard", "--publish")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("No module named 'hermes_cli'", proc.stderr)
        self.assertIn("if this is not the Python of Hermes, use that one or add `hermes` to PATH", proc.stderr)

    def test_the_plugin_is_switched_off(self):
        (self.home / "plugin_off").touch()
        self.lose_the_patch("hermes plugins enable hermes-field-notes")

    def test_hermes_hangs(self):
        """As hermes.exe does it: a launcher whose child holds the same output; it waits for the child or is gone."""
        for start in ("call", "Popen"):
            with self.subTest(launcher=start):
                shutil.rmtree(self.home / "cache", ignore_errors=True)
                (self.core / "hermes_cli" / "main.py").write_text(
                    f"import subprocess, sys; subprocess.{start}([sys.executable, '-c', 'import time; time.sleep(50)'])\n",
                    encoding="utf-8")
                self.config(CHAT, watch={"timeout_sec": 12})
                (self.core / "a.py").write_text("gone\n", encoding="utf-8")
                os.environ["FIELDNOTES_SCRIPT"] = str(SCRIPTS / "fieldnotes.py")
                started = time.monotonic()
                out = self.script("fieldnotes-watch.py").stdout          # as cron runs it, with its own limit
                self.assertLess(time.monotonic() - started, 40)
                self.assertIn("Patch «Patch A» is lost", out)
                self.assertIn("did not finish", out)

    def test_a_slow_check_leaves_hermes_only_the_rest_of_the_time(self):
        """The watch stops everything after watch.timeout_sec; alerts not printed by then wait an hour, and again."""
        self.config(CHAT, watch={"timeout_sec": 8})
        given, collect = [], fn.collect

        def slow(seconds):
            def run(*args):
                time.sleep(seconds)
                return collect(*args)
            return run

        def hermes(ctx, *argv, timeout):
            given.append(timeout)
            return 0, "", ""
        with mock.patch.object(fn, "run_hermes", hermes):
            with mock.patch.object(fn, "collect", slow(3)):
                self.assertEqual(self.run_cli("tick")[0], 0)
            self.assertLess(given.pop() + 3, 8)
            with mock.patch.object(fn, "collect", slow(7)):
                out = self.run_cli("tick")[1]
            self.assertEqual(given, [])
            self.assertIn("left no time", out)

    def test_killed_while_hermes_publishes(self):
        (self.core / "a.py").write_text("gone\n", encoding="utf-8")

        def killed(ctx, *argv, timeout):
            raise KeyboardInterrupt
        with mock.patch.object(fn, "run_hermes", killed), self.assertRaises(KeyboardInterrupt):
            self.run_cli("tick")
        self.config({"enabled": False})
        self.assertIn("Patch «Patch A» is lost", self.tick())
        self.assertEqual(self.tick(), "")


class SetupTest(ThroughHermes):
    def check(self):
        self.script("install.py")
        return self.script("install.py", "--check").stdout

    def test_check_asks_hermes(self):
        self.assertIn("no TELEGRAM_BOT_TOKEN", self.check())
        self.assertEqual(self.script("install.py", "--check").returncode, 1)
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        out = self.check()
        self.assertIn("bot token and chat are configured", out)
        self.assertNotIn(TOKEN, out)
        self.config({"enabled": True})
        self.assertIn("no chat_id", self.check())
        fake_hermes.write(self.core, broken=True)
        self.assertIn("a_module_the_update_removed", self.check())
        self.assertEqual(self.requests(), [])

    def test_cron_delivers_to_the_home_channel_of_the_agent(self):
        self.config({"enabled": False})
        self.script("install.py")
        os.environ["TELEGRAM_HOME_CHANNEL"] = "-1006"        # somebody else's
        proc = self.script("install_cron.py", "--dry-run")
        self.assertEqual(json.loads(proc.stdout)["deliver"], "local")
        fake_hermes.give(self.home, TELEGRAM_HOME_CHANNEL="-1005")
        proc = self.script("install_cron.py", "--dry-run")
        self.assertEqual(json.loads(proc.stdout)["deliver"], "telegram")

    def test_no_job_that_speaks_to_nobody(self):
        """The skill alone cannot ask for the home channel: a job with `local` would look fine and tell nobody."""
        self.config({"enabled": False})
        self.script("install.py")
        (self.home / "plugin_off").touch()
        proc = self.script("install_cron.py", "--dry-run")
        self.assertEqual((proc.returncode, proc.stdout), (1, ""))
        self.assertIn("--deliver telegram", proc.stderr)
        proc = self.script("install_cron.py", "--dry-run", "--deliver", "telegram")
        self.assertEqual(json.loads(proc.stdout)["deliver"], "telegram")

    def test_a_line_before_the_answer(self):
        main = self.core / "hermes_cli" / "main.py"
        main.write_text("print('Hermes 9.9 is available')\n" + main.read_text(encoding="utf-8"), encoding="utf-8")
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        self.assertIn("bot token and chat are configured", self.check())


class PackageTest(unittest.TestCase):
    def test_one_version_everywhere(self):
        manifest = (fake_hermes.PLUGIN / "plugin.yaml").read_text(encoding="utf-8")
        skill = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
        found = {re.search(r"^version: \"?([\d.]+)", text, re.MULTILINE).group(1) for text in (manifest, skill)}
        self.assertEqual(found, {fn.VERSION})

if __name__ == "__main__":
    unittest.main()
