"""The memory line of the dashboard: «🧠 Memory: 43 facts · new this week: 3».

Requirements, in the words of the owner:
- I switch it on and name the chat; then the pinned message says how many facts my agent holds. Not switched on, or the
  chat is the home channel, which anybody may move with /sethome: the message is what it was, and nobody is asked;
- two numbers leave the memory and nothing else. What Hermes or the memory plugin says when something breaks may quote a
  fact or a key: it does not reach the chat, the alerts of the job or the state file;
- each agent shows its own numbers;
- the dashboard matters more than the line: a memory that hangs, answers nonsense or is gone costs the line, never the
  publication, and no alert comes of it. `doctor` says why there is no line;
- a passing failure does not make the line blink, but an old number is not shown for longer than a day; "there is nothing
  to count" takes the line away at once, for the number may be of another memory.

The scripts, the plugin and the command line are real; Hermes, its memory and Telegram are stand-ins in another process
(`fake_hermes.py`)."""

from __future__ import annotations

import json
import os
import time
import unittest
from unittest import mock

import fake_hermes
from _helpers import HomeCase, fn
from test_through_hermes import CHAT, OTHER, TOKEN, ThroughHermes

ON = {**CHAT, "memory": True}
WORD = "Zanzibar"  # of a stored fact: it must come out nowhere


class MemoryLine(ThroughHermes):
    def setUp(self):
        super().setUp()
        fake_hermes.give(self.home, TELEGRAM_BOT_TOKEN=TOKEN)
        fake_hermes.remember(self.home, 43, 3)
        self.config(ON)
        self.at("2027-01-02T10:17:00+00:00")

    def at(self, moment):
        os.environ["FIELDNOTES_NOW"] = moment

    def shown(self, home=None):
        """The line about the memory in the message as it stands now, without tags, or None."""
        texts = [payload["text"] for method, _, payload in fake_hermes.requests(home or self.home) if "text" in payload]
        lines = [line for line in texts[-1].splitlines() if "🧠" in line]
        self.assertLessEqual(len(lines), 1)
        return lines[0].replace("<b>", "").replace("</b>", "") if lines else None

    def questions(self):
        return len(fake_hermes.memory_questions(self.home))

    def doctor(self):
        return self.script("fieldnotes.py", "doctor").stdout


class SwitchTest(MemoryLine):
    def test_switched_on_it_stands_after_the_notes(self):
        self.assertEqual(self.tick(), "")
        self.assertEqual(self.shown(), "🧠 Memory: 43 facts · new this week: 3")
        parts = self.requests()[0][2]["text"].split("\n\n")
        self.assertIn("📒", parts[next(i for i, part in enumerate(parts) if "🧠" in part) - 1])
        self.assertEqual(fake_hermes.memory_questions(self.home), [["stats", "--home", str(self.home)]])
        self.assertNotIn("memory line:", self.doctor())

    def test_in_russian_with_the_right_form_of_the_word(self):
        self.config(ON, language="ru")
        for current, new, line in ((1, 0, "🧠 Память: 1 факт"), (3, 3, "🧠 Память: 3 факта · новых за неделю: 3"),
                                   (43, 1, "🧠 Память: 43 факта · новых за неделю: 1"), (1211, 0, "🧠 Память: 1\u202f211 фактов")):
            with self.subTest(current=current):
                (self.home / "cache" / "field-notes-state.json").unlink(missing_ok=True)
                fake_hermes.remember(self.home, current, new)
                self.tick()
                self.assertEqual(self.shown(), line)

    def test_one_and_twenty_one_in_english(self):
        for current, line in ((1, "🧠 Memory: 1 fact"), (21, "🧠 Memory: 21 facts"), (0, "🧠 Memory: 0 facts")):
            with self.subTest(current=current):
                (self.home / "cache" / "field-notes-state.json").unlink(missing_ok=True)
                fake_hermes.remember(self.home, current)
                self.tick()
                self.assertEqual(self.shown(), line)

    def test_not_switched_on_nothing_is_asked_and_the_message_is_as_it_was(self):
        self.config(CHAT)
        self.tick()
        self.config({**CHAT, "memory": False})
        (self.home / "cache" / "field-notes-state.json").unlink()
        self.tick()
        self.config(ON)
        (self.home / "cache" / "field-notes-state.json").unlink()
        (self.home / "memory.json").unlink()                 # switched on where there is nothing to ask
        self.tick()
        texts = [payload["text"] for method, _, payload in self.requests() if method == "sendMessage"]
        self.assertEqual(len(texts), 3)
        self.assertEqual(len(set(texts)), 1)
        self.assertNotIn("🧠", texts[0])
        self.assertEqual(self.questions(), 1)

    def test_never_in_the_home_channel(self):
        fake_hermes.give(self.home, TELEGRAM_HOME_CHANNEL="-1005")
        for chat in ("", "  ", None):
            with self.subTest(chat=chat):
                (self.home / "cache" / "field-notes-state.json").unlink(missing_ok=True)
                self.config({"enabled": True, "memory": True, "chat_id": chat})
                self.tick()
                self.assertEqual(self.requests()[-1][2]["chat_id"], -1005)
                self.assertIsNone(self.shown())
                self.assertEqual(self.questions(), 0)
                self.assertIn("memory line: dashboard.chat_id is empty", self.doctor())

    def test_numbers_of_the_named_chat_do_not_follow_to_the_home_channel(self):
        self.tick()
        fake_hermes.give(self.home, TELEGRAM_HOME_CHANNEL="-1005")
        self.config({"enabled": True, "memory": True})
        self.script("fieldnotes.py", "dashboard", "--publish")  # by hand, before any hourly check
        self.assertEqual(self.requests()[-1][2]["chat_id"], -1005)
        self.assertIsNone(self.shown())

    def test_switched_off_the_line_and_the_numbers_go(self):
        self.tick()
        self.config(CHAT)
        self.tick()
        self.assertEqual(self.methods()[-1], "editMessageText")
        self.assertIsNone(self.shown())
        self.assertNotIn("memory", json.loads(self.state_text()))

    def test_a_quoted_switch_is_an_error(self):
        self.config({**CHAT, "memory": "false"})
        proc = self.script("fieldnotes.py", "doctor")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("dashboard.memory must be true or false", proc.stderr)

    def test_every_agent_shows_its_own(self):
        work = self.home / "profiles" / "work"
        (work / "field-notes" / "notes").mkdir(parents=True)
        (work / "field-notes.json").write_text(json.dumps({"dashboard": ON, "hermes_root": str(self.core)}), encoding="utf-8")
        (self.home / "active_profile").write_text("work")    # `hermes profile use work`
        fake_hermes.give(work, TELEGRAM_BOT_TOKEN=OTHER)
        fake_hermes.remember(work, 7, 0)
        self.tick()
        self.script("fieldnotes.py", "tick", "--hermes-home", str(work))
        self.assertEqual(self.shown(), "🧠 Memory: 43 facts · new this week: 3")
        self.assertEqual(self.shown(work), "🧠 Memory: 7 facts")


class AnswerTest(MemoryLine):
    def test_what_is_not_an_answer_is_not_shown(self):
        good = '{"schema_version": 1, "current": 43, "new_7d": 3}'
        cases = {"cut off": good[:30], "nothing": "", "words": WORD, "a list": "[1, 43, 3]", "a number": "43",
                 "another version": good.replace("1,", "2,", 1), "no version": '{"current": 43, "new_7d": 3}',
                 "below zero": good.replace("43", "-43"), "true": good.replace("43", "true"),
                 "a text": good.replace("43", f'"{WORD}"'), "a fraction": good.replace("43", "43.5"),
                 "more new than all": good.replace("3}", "44}"), "no new": '{"schema_version": 1, "current": 43}',
                 "nested without end": "[" * 100_000}
        for name, out in cases.items():
            with self.subTest(name):
                with mock.patch.object(fn, "_hermes", lambda *args, **kw: (0, out, "", True)):
                    self.assertEqual(fn.ask_memory(self.ctx()), {"problem": "bad_answer"})
        fake_hermes.remember(self.home, out=cases["more new than all"])  # and one of them all the way to the chat
        self.assertEqual(self.tick(), "")
        self.assertIsNone(self.shown())
        self.assertIn("gave an answer this version does not know", self.doctor())

    def test_hermes_may_speak_before_the_answer(self):
        fake_hermes.remember(self.home, out='Hermes 9.9 is available\n{"a": 1}\n'
                                            '{"schema_version": 1, "current": 43, "new_7d": 3, "more": "later"}\n')
        self.tick()
        self.assertEqual(self.shown(), "🧠 Memory: 43 facts · new this week: 3")

    def test_a_good_answer_of_a_failed_command_does_not_count(self):
        fake_hermes.remember(self.home, 43, 3, code=1)
        self.tick()
        self.assertIsNone(self.shown())

    def test_what_the_memory_says_when_it_breaks_goes_nowhere(self):
        for code in (0, 1, 2, 3):
            with self.subTest(code=code):
                out = json.dumps({"schema_version": 1, "current": 43, "new_7d": 3, "text": WORD}) if code == 0 else WORD
                fake_hermes.remember(self.home, out=out, err=f"error near '{WORD}'", code=code)
                (self.home / "cache" / "field-notes-state.json").unlink(missing_ok=True)
                said = self.tick() + self.doctor() + self.script("fieldnotes.py", "doctor", "--json").stdout
                self.assertNotIn(WORD, said + self.state_text() + json.dumps(self.requests()))


class TimeTest(MemoryLine):
    def test_asked_again_after_six_hours(self):
        self.tick()
        fake_hermes.remember(self.home, 50, 9)
        self.at("2027-01-02T15:17:00+00:00")
        self.tick()
        self.assertEqual((self.questions(), self.shown()), (1, "🧠 Memory: 43 facts · new this week: 3"))
        self.at("2027-01-02T16:17:00+00:00")
        self.tick()
        self.assertEqual((self.questions(), self.shown()), (2, "🧠 Memory: 50 facts · new this week: 9"))

    def test_a_passing_failure_keeps_the_line_for_a_day_and_is_tried_every_hour(self):
        self.tick()
        fake_hermes.remember(self.home, code=1)
        for hour, questions in (("16", 2), ("17", 3)):
            self.at(f"2027-01-02T{hour}:17:00+00:00")
            self.assertEqual(self.tick(), "")
            self.assertEqual((self.questions(), self.shown()), (questions, "🧠 Memory: 43 facts · new this week: 3"))
        self.assertIn("memory line: `hermes holographic stats` failed", self.doctor())
        self.at("2027-01-03T10:17:00+00:00")
        self.assertEqual(self.tick(), "")
        self.assertIsNone(self.shown())
        fake_hermes.remember(self.home, 44, 1)
        self.at("2027-01-03T11:17:00+00:00")
        self.tick()
        self.assertEqual(self.shown(), "🧠 Memory: 44 facts · new this week: 1")
        self.assertNotIn("memory line:", self.doctor())

    def test_nothing_to_count_takes_the_line_away_at_once(self):
        self.tick()
        fake_hermes.remember(self.home, out="", code=3)
        self.at("2027-01-02T16:17:00+00:00")
        self.assertEqual(self.tick(), "")
        self.assertIsNone(self.shown())
        self.assertIn("nothing to count", self.doctor())
        fake_hermes.remember(self.home, code=1)              # a failure after it does not bring the numbers back
        self.at("2027-01-02T17:17:00+00:00")
        self.tick()
        self.assertIsNone(self.shown())

    def test_the_clock_went_back(self):
        self.tick()
        self.at("2026-12-01T10:17:00+00:00")
        fake_hermes.remember(self.home, 44, 1)
        self.tick()
        self.assertEqual(self.shown(), "🧠 Memory: 44 facts · new this week: 1")

    def test_a_broken_record_costs_the_record(self):
        good = {"at": "2027-01-02T10:00:00Z", "current": 43, "new_7d": 3, "problem": None}
        self.tick()
        for broken in ([], "x", {**good, "current": True}, {**good, "current": "43"}, {**good, "new_7d": 44},
                       {**good, "at": 5}, {**good, "at": "yesterday"}, {"at": good["at"]}, {**good, "problem": 5}):
            with self.subTest(broken=broken):
                state = json.loads(self.state_text())
                (self.home / "cache" / "field-notes-state.json").write_text(
                    json.dumps({**state, "memory": broken}), encoding="utf-8")
                self.assertIn("broken parts (memory)", self.tick())
                self.assertEqual(self.methods().count("sendMessage"), 1)  # the message is still known
                self.assertEqual(self.shown(), "🧠 Memory: 43 facts · new this week: 3")

    def test_what_another_run_saved_while_the_memory_was_asked_is_kept(self):
        def ask(ctx):
            with fn.Lock(ctx.lock_path, wait=1):             # not held by the run that asks
                state = fn.load_state(ctx)
                state["pending"] = ["a line of the other run"]
                state["dashboard"]["other"] = {"message_id": 7}
                fn.save_state(ctx, state)
            return {"current": 5, "new_7d": 0}
        with mock.patch.object(fn, "ask_memory", ask), mock.patch.object(fn, "run_hermes", lambda *a, **kw: (0, "", "")):
            out = self.run_cli("tick")[1]
        self.assertIn("a line of the other run", out)
        state = json.loads(self.state_text())
        self.assertEqual((state["dashboard"]["other"]["message_id"], state["memory"]["current"]), (7, 5))


class PublicationFirstTest(MemoryLine):
    def test_a_memory_that_hangs(self):
        fake_hermes.remember(self.home, 43, 3, sleep=60)
        started = time.monotonic()
        with mock.patch.object(fn, "MEMORY_TIMEOUT", 4):
            self.assertEqual(self.run_cli("tick")[:2], (0, ""))
        self.assertLess(time.monotonic() - started, 40)
        self.assertIn("sendMessage", self.methods())
        self.assertIsNone(self.shown())
        self.assertIn("did not finish", self.doctor())

    def test_the_publication_keeps_its_time(self):
        """90 s of it, whatever the memory takes. With less than that to spare after the check of the core and the notes the
        memory is not asked, and `doctor` says so instead of promising the next hour."""
        given, clock, collect = [], [1000.0], fn.collect

        def check(seconds):
            def run(*args):
                clock[0] += seconds
                return collect(*args)
            return run

        def publish(ctx, *argv, timeout):
            given.append(timeout)
            return 0, "", ""

        def ask(ctx):
            clock[0] += fn.MEMORY_TIMEOUT + 7
            given.append("asked")
            return {"problem": "timeout"}
        with mock.patch.object(fn, "run_hermes", publish), mock.patch.object(fn, "ask_memory", ask), \
                mock.patch.object(fn.time, "monotonic", lambda: clock[0]):
            for limit, took, expected in ((180, 18, ["asked", 90]), (180, 19, [90]), (240, 19, ["asked", 90]),
                                          (156, 1, [90]), (60, 5, [40.0])):
                with self.subTest(limit=limit, took=took), mock.patch.object(fn, "collect", check(took)):
                    given.clear()
                    self.config(ON, watch={"timeout_sec": limit})
                    self.assertEqual(self.run_cli("tick")[:2], (0, ""))
                    self.assertEqual(given, expected)
        self.assertIn("raise watch.timeout_sec", self.doctor())

    def test_a_recent_answer_needs_no_time(self):
        self.tick()
        self.config(ON, watch={"timeout_sec": 60})
        self.at("2027-01-02T11:17:00+00:00")
        self.tick()
        self.assertEqual(self.shown(), "🧠 Memory: 43 facts · new this week: 3")
        self.assertNotIn("memory line:", self.doctor())

    def test_hermes_without_the_command(self):
        """The holographic memory is not in use, or is older than the command."""
        (self.home / "memory.json").unlink()
        self.assertEqual(self.tick(), "")
        self.assertIsNone(self.shown())
        self.assertIn("older than 0.63.0", self.doctor())

    def test_doctor_says_what_it_waits_for(self):
        self.assertIn("the next hourly check asks", self.doctor())
        self.config({**ON, "enabled": False})
        self.assertIn("only while dashboard.enabled is true", self.doctor())
        self.assertEqual(self.questions(), 0)


class LongMessageTest(HomeCase):
    def test_a_message_that_is_cut_keeps_the_line(self):
        self.make_core(files={"a.py": "MARK"})
        for i in range(200):
            self.write_patch(f"2026-02-{(i % 27) + 1:02d}-p{i}", "a.py", ["MARK"], patch_short="x" * 38 + str(i))
        (self.home / "field-notes.json").write_text(json.dumps({"dashboard": ON}), encoding="utf-8")
        ctx = self.ctx()
        state = fn.load_state(ctx)
        plain = fn.render(ctx, fn.build_report(ctx, state, *fn.collect(ctx)))[0]
        state["memory"] = {"at": fn.iso(fn.now_utc()), "current": 1234, "new_7d": 56, "problem": None}
        text, _ = fn.render(ctx, fn.build_report(ctx, state, *fn.collect(ctx)))
        self.assertNotIn("🧠", plain)
        self.assertLessEqual(len(text), 4096)
        self.assertEqual(text.count("🧠"), 1)
        self.assertIn("<b>🧠 Memory: 1\u202f234 facts</b> · new this week: 56\n", text)
        self.assertEqual(text.count("<blockquote expandable>"), text.count("</blockquote>"))


if __name__ == "__main__":
    unittest.main()
