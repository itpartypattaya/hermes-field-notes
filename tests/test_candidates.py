"""Pitfalls that are written down elsewhere become notes when the owner says so.

Requirements, in the words of the owner:
- I mark a pitfall with 🪤 in my hand-over file, as I do anyway; the agent finds the new ones and shows me each word for
  word. What stood there before I switched it on is not poured out on me;
- I answer «1 and 3, not the rest»: two notes appear with exactly the text I saw, the rest is never offered again, also
  when somebody edits the lines around it or moves it;
- I agreed to a text. If it was changed since, that is not what I agreed to: nothing is written, and I am asked again;
- asked twice, or by two agents with one store, it is still one note;
- a secret in such a paragraph is not shown and does not get into a note, and I am told where it stands;
- a file that is gone, or a record of my answers that is damaged, is said aloud: silence would look like «nothing new»;
- another plugin may ask how many wait, and gets a number without a word of the text."""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

import fake_hermes
from _helpers import SCRIPTS, HomeCase, fn, hermes_field_notes, inside_hermes
from test_through_hermes import ThroughHermes

OLD = "- 🪤 Old: the updater restarts the gateway by itself.\n"
NEW = "- 🪤 `hermes update` switches plugins on: it rewrites `plugins.disabled`,\n  and the comments in it are gone.\n"
WORD = "Zanzibar"


class Candidates(HomeCase):
    def setUp(self):
        super().setUp()
        self.log = self.home / "HANDOFF.md"
        self.write("# Log\n\n## 2027-01-01\n\n- nothing special\n" + OLD)
        self.settings(files=["HANDOFF.md"])
        self.cli("candidates")                               # the day it is switched on

    def settings(self, **candidates):
        (self.home / "field-notes.json").write_text(json.dumps({"candidates": candidates}), encoding="utf-8")

    def write(self, text):
        self.log.write_text(text, encoding="utf-8")

    def add(self, text, after="- nothing special\n"):
        self.write(self.log.read_text(encoding="utf-8").replace(after, after + text, 1))

    def cli(self, *argv, code=0):
        got, out, err = self.run_cli(*argv)
        self.assertEqual(got, code, err)
        return out if code == 0 else err

    def found(self, *flags):
        return json.loads(self.cli("candidates", "--json", *flags))["candidates"]

    def texts(self):
        return [item["text"] for item in self.found()]

    def count(self):
        return json.loads(self.cli("candidates", "--count"))["candidates"]

    def make(self, item, slug="update-switches-plugins-on", code=0, *more):
        return self.cli("new", slug, "--title", "An update switches plugins on", "--area", "update", "--from-candidate",
                        item["id"], *more, code=code)

    def notes(self):
        return sorted((self.store / "notes").glob("*.md"))


class FindTest(Candidates):
    def test_what_was_there_before_is_not_offered_and_what_is_added_is(self):
        self.assertEqual(self.texts(), [])
        self.add(NEW)                                        # into a section that is older than the switch
        self.assertEqual(self.texts(), [NEW.strip()])
        self.assertEqual(self.count(), 1)
        out = self.cli("candidates")
        self.assertIn("1 paragraph(s) wait", out)
        self.assertRegex(out, r"(?m)^1\. [0-9a-f]{12} · HANDOFF\.md:6\n- 🪤 `hermes update`")
        states = {item["text"]: item["state"] for item in self.found("--all")}
        self.assertEqual(states, {OLD.strip(): "old", NEW.strip(): "new"})

    def test_a_paragraph_ends_where_a_reader_would_end_it(self):
        cases = {
            "a list item without its neighbours": ("- before\n- 🪤 one\n  two\n- after\n", ["- 🪤 one\n  two"]),
            "the mark in the middle": ("- It works. 🪤 But not on\n  Sundays.\n", ["- It works. 🪤 But not on\n  Sundays."]),
            "a nested item": ("- a\n  - 🪤 b\n    c\n  - d\n", ["- 🪤 b\n  c"]),
            "a numbered one": ("1. a\n2. 🪤 b\n3. c\n", ["2. 🪤 b"]),
            "plain text": ("a\n\nb 🪤\nc\n\nd\n", ["b 🪤\nc"]),
            "a row of a table": ("| a | b |\n|---|---|\n| 🪤 c | d |\n| e | f |\n", ["| 🪤 c | d |"]),
            "a quote": ("> a\n>\n> - b\n> - 🪤 c\n> d\n>\n> e\n", ["> - 🪤 c\n> d"]),
            "a marked heading has its section": ("## A\n\n### 🪤 B\n\nc\n\n- d 🪤\n#### e\nf\n### G\nh\n", ["### 🪤 B\n\nc\n\n- d 🪤\n#### e\nf"]),
            "an item with its own list": ("- 🪤 b:\n  - cause\n    c\n  - fix\n- d\n", ["- 🪤 b:\n  - cause\n    c\n  - fix"]),
            "the same in a quote": ("> 1. 🪤 b:\n>    - cause\n> 2. c\n", ["> 1. 🪤 b:\n>    - cause"]),
            "code with an empty line in it": ("🪤 It fails:\n```sh\nfoo\n\n# once more\n- bar\n```\nc\n\nd\n",
                                              ["🪤 It fails:\n```sh\nfoo\n\n# once more\n- bar\n```\nc"]),
            "a comment in code is no heading": ("```sh\n# 🪤 a\nfoo\n```\n\nb\n\n- 🪤 c\n", ["```sh\n# 🪤 a\nfoo\n```", "- 🪤 c"]),
            "code in a marked section": ("## 🪤 B\n~~~~\n# x\n~~~\n~~~~\nc\n# D\ne\n", ["## 🪤 B\n~~~~\n# x\n~~~\n~~~~\nc"]),
            "three backticks in a line are no code block": ("🪤 a\n```b``` c\n\nd\n", ["🪤 a\n```b``` c"]),
            "two in a row": ("- 🪤 a\n- 🪤 b\n", ["- 🪤 a", "- 🪤 b"]),
            "at the very end, no line break": ("x\n\n🪤 a", ["🪤 a"]),
            "nothing": ("a\n\n- b\n", []),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name):
                found = fn.marked_paragraphs(text, ["🪤"])
                self.assertEqual([part for _, part in found], expected)
                for line, part in found:
                    self.assertIn(part.splitlines()[0], text.splitlines()[line - 1])

    def test_a_running_summary_gives_its_marked_sentences_only(self):
        """The head of a real log is one quote of 35,000 characters, edited every week: taken whole, it would be new
        each time, and no note."""
        filler = "> version 1.2 is out, nineteen patches are in place;\n" * 100
        text = filler + "> and then: 🪤 the updater restarts\n> the gateway; stop it first.\n" + filler + "> 🪤 last\n"
        expected = ["> and then: 🪤 the updater restarts\n> the gateway; stop it first.", "> 🪤 last"]
        self.assertEqual([part for _, part in fn.marked_paragraphs(text, ["🪤"])], expected)
        self.assertEqual([part for _, part in fn.marked_paragraphs(filler + text, ["🪤"])], expected)

    def test_other_marks_and_files(self):
        other = self.tmp / "journal.md"
        other.write_text("", encoding="utf-8")
        self.settings(files=["HANDOFF.md", str(other), "~nobody/none.md"], marks=["PITFALL:", "⚠"])
        self.cli("candidates")
        other.write_text("\ufeffPITFALL: a\r\n\r\nb ⚠\r\nc\r\n\r\n🪤 d\r\n", encoding="utf-8", newline="")
        self.assertEqual(self.texts(), ["PITFALL: a", "b ⚠\nc"])
        self.assertEqual({item["file"] for item in self.found()}, {"journal.md"})  # no path of the machine

    def test_a_file_that_is_gone_is_told_and_the_others_are_read(self):
        self.settings(files=["gone.md", "HANDOFF.md"])
        self.add(NEW)
        code, out, err = self.run_cli("candidates")
        self.assertEqual(code, 0)
        self.assertIn("`hermes update` switches", out)
        self.assertIn("gone.md: cannot be read", err)
        self.assertIn("candidates: gone.md is not there", self.run_cli("doctor")[1])

    def test_a_file_named_later_starts_with_what_is_in_it(self):
        later = self.home / "later.md"
        later.write_text("🪤 a\n\n🪤 b\n", encoding="utf-8")
        self.settings(files=["HANDOFF.md", "later.md"])
        code, out, err = self.run_cli("candidates")
        self.assertIn("later.md: read for the first time. The 2 marked paragraph(s) in it count as old", err)
        self.assertIn("0 paragraph(s) wait", out)
        later.write_text("🪤 a\n\n🪤 b\n\n🪤 c\n", encoding="utf-8")
        self.assertEqual(self.texts(), ["🪤 c"])

    def test_a_mark_named_later_starts_with_what_stands_there(self):
        """⚠ has been in the log for years: fifty old lines at once would bury the one that waits."""
        self.add("- ⚠ old warning\n" + NEW)
        self.settings(files=["HANDOFF.md"], marks=["🪤", "⚠"])
        self.assertEqual(json.loads(self.cli("candidates", "--count", "--read-only"))["candidates"], 1)
        code, out, err = self.run_cli("candidates")
        self.assertIn("HANDOFF.md: read for the first time with the mark ⚠. The 1 marked paragraph(s)", err)
        self.assertEqual(self.texts(), [NEW.strip()])        # what waited still waits
        self.add("- ⚠ new warning\n")
        self.assertEqual(self.texts(), ["- ⚠ new warning", NEW.strip()])

    def test_the_same_file_by_another_path_is_the_same_file(self):
        """An agent types the home by hand: read as a new file, it would turn what waits into old ones, for good."""
        self.add(NEW)
        if os.name == "nt":
            other = str(self.home).swapcase()
        else:
            other = self.tmp / "link"
            other.symlink_to(self.home, target_is_directory=True)
        for argv in (("--hermes-home", str(other)), ()):
            with self.subTest(argv):
                self.assertEqual(json.loads(self.cli("candidates", "--count", *argv))["candidates"], 1)

    def test_read_only_writes_nothing_and_says_what_it_cannot_know(self):
        (self.store / ".candidates.json").unlink()
        before = self.files_snapshot()
        code, out, err = self.run_cli("candidates", "--read-only")
        self.assertEqual((code, self.files_snapshot()), (0, before))
        self.assertIn("not read before", err)
        self.assertEqual(json.loads(self.cli("candidates", "--count", "--read-only"))["candidates"], 0)
        self.assertIn("--read-only", self.cli("candidates", "--read-only", "--reject", "0" * 12, code=1))

    def test_nothing_to_look_in(self):
        self.settings(files=[])
        self.assertIn("candidates.files", self.cli("candidates", code=1))
        self.assertEqual(self.count(), 0)                    # who only counts is not bothered
        for wrong in ({"files": "HANDOFF.md"}, {"files": [""]}, {"files": [], "marks": [" "]}, {"files": [5]}):
            with self.subTest(wrong):
                self.settings(**wrong)
                self.assertIn("must be a list of strings", self.cli("candidates", code=1))

    def test_a_damaged_record_of_the_answers_is_an_error(self):
        """Started anew in silence, it would take for old what waits for the owner."""
        self.add(NEW)
        for broken in ("{", "[]", '{"files": {}}', '{"files": [], "known": [], "rejected": []}'):
            with self.subTest(broken):
                (self.store / ".candidates.json").write_text(broken, encoding="utf-8")
                self.assertIn("is damaged", self.cli("candidates", code=1))
                self.assertEqual((self.store / ".candidates.json").read_text(encoding="utf-8"), broken)
                code, out, err = self.run_cli("doctor")      # the nightly count has nobody to tell
                self.assertRegex(out, r"candidates: .*is damaged")
                self.assertIn("doctor:", out)                # and the rest is checked all the same


class SecretTest(Candidates):
    def test_a_secret_is_told_by_its_place_and_nothing_else(self):
        token = "ghp_" + "a1B2" * 9
        self.add(f"- 🪤 the token {token} does not work, {WORD}\n")
        code, out, err = self.run_cli("candidates")
        self.assertIn("HANDOFF.md:6: looks like it holds a secret", err)
        everything = self.cli("candidates", "--all") + self.cli("candidates", "--json") + self.cli("candidates", "--all", "--json")
        for text in (out, err, everything):
            self.assertNotIn(token, text)
            self.assertNotIn(WORD, text)
        self.assertEqual(self.count(), 0)
        item = next(item for item in self.found("--all") if item["state"] == "secret")
        self.assertIn("holds a secret", self.make(item, code=1))
        self.assertEqual(self.notes(), [])


class AnswerTest(Candidates):
    def setUp(self):
        super().setUp()
        self.add(NEW + "- 🪤 second\n- 🪤 third\n")
        self.offered = self.found()

    def test_one_and_three_not_the_rest(self):
        self.assertEqual(len(self.offered), 3)
        first, second, third = self.offered
        self.make(first)
        self.make(third, "third", 0, "--force")
        self.cli("candidates", "--reject", second["id"])
        self.assertEqual((self.texts(), self.count()), ([], 0))
        bodies = {fn.Note(path).body.split("\n\n", 1)[1].strip("\n") for path in self.notes()}
        self.assertEqual(bodies, {NEW.strip(), "- 🪤 third"})   # word for word
        self.cli("index")
        self.assertIn("0 errors · 0 warnings", self.cli("lint"))
        self.assertIn("An update switches plugins on", (self.store / "INDEX.md").read_text(encoding="utf-8"))

    def test_what_a_note_says_of_itself(self):
        self.make(self.offered[0], "a-slug", 0, "--summary", 'It "rewrites" the list: comments go')
        note = fn.Note(self.notes()[0])
        self.assertEqual(note.errors, [])
        self.assertEqual((note.status, note.type, note.get("area"), note.get("source"), note.get("source_hash")),
                         ("needs-verification", "pitfall", "update", "HANDOFF.md", self.offered[0]["id"]))
        self.assertEqual(note.get("summary"), 'It "rewrites" the list: comments go')
        self.assertEqual(note.get("verified_identity"), "")  # nobody has checked it on this core
        self.assertIn("needs its checks", self.make(self.offered[1], "a-patch", 1, "--type", "patch"))

    def test_rejected_stays_rejected_wherever_it_stands(self):
        self.cli("candidates", "--reject", *(item["id"] for item in self.offered[1:]))
        text = self.log.read_text(encoding="utf-8").replace("- 🪤 second\n", "")
        self.write("# New head\n\nnews\n\n- other\n  - 🪤   second\n- other 2\n" + text.replace("- nothing", "- something"))
        self.assertEqual(self.texts(), [NEW.strip()])

    def test_a_text_changed_after_it_was_shown_is_asked_about_again(self):
        self.write(self.log.read_text(encoding="utf-8").replace("switches plugins on", "deletes plugins"))
        self.assertIn("changed or removed", self.make(self.offered[0], code=1))
        self.assertIn("Nothing was rejected", self.cli(
            "candidates", "--reject", self.offered[1]["id"], self.offered[0]["id"], code=1))
        self.assertEqual(self.notes(), [])
        self.assertEqual(len(self.texts()), 3)
        self.assertIn("deletes plugins", self.texts()[0])

    def test_asked_twice_it_is_one_note(self):
        path = self.make(self.offered[0]).strip()
        self.assertEqual(self.make(self.offered[0], "another-slug").strip(), path)
        self.assertEqual(len(self.notes()), 1)

    def test_two_agents_at_once_make_one_note(self):
        def agent(n):
            return subprocess.run([sys.executable, str(SCRIPTS / "fieldnotes.py"), "new", f"slug-{n}", "--title", f"{n}",
                                   "--from-candidate", self.offered[0]["id"]], capture_output=True, text=True,
                                  encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            runs = list(pool.map(agent, range(2)))
        self.assertEqual([run.returncode for run in runs], [0, 0], [run.stderr for run in runs])
        self.assertEqual(len(self.notes()), 1)
        self.assertEqual({run.stdout.strip() for run in runs}, {str(self.notes()[0])})

    def test_stopped_between_the_note_and_the_index(self):
        self.make(self.offered[0])
        self.assertIn("out of date", self.cli("lint"))
        self.cli("index")
        self.assertNotIn("out of date", self.cli("lint"))

    def test_a_similar_note_is_named_first(self):
        self.write_note("2026-01-01-plugins", title="An update switches plugins on again")
        self.make(self.offered[0], code=3)
        self.assertEqual(len(self.notes()), 1)
        self.assertEqual(len(self.found()), 3)               # still waits
        self.make(self.offered[0], "update-switches-plugins-on", 0, "--force")

    def test_an_old_one_may_become_a_note_when_the_owner_asks(self):
        old = next(item for item in self.found("--all") if item["state"] == "old")
        self.make(old)
        self.assertEqual(len(self.notes()), 1)

    def test_the_summary_is_for_a_ready_text_only(self):
        self.assertIn("--from-candidate", self.cli("new", "x-y", "--title", "t", "--summary", "s", code=1))


class CommandTest(Candidates):
    def test_another_plugin_gets_a_number(self):
        self.add(NEW + f"- 🪤 {WORD}\n")
        with inside_hermes(self.home, ""):                   # no token, no chat: none is needed
            code, out, err = hermes_field_notes("candidates", "--home", str(self.home))
            self.assertEqual((code, json.loads(out), err), (0, {"schema_version": 1, "candidates": 2}, ""))
            self.assertEqual(len(out.splitlines()), 1)
            code, out, err = hermes_field_notes("candidates", "--home", str(self.tmp))
            self.assertEqual((code, out), (1, ""))


class ThroughHermesTest(ThroughHermes):
    def test_the_command_asks_for_no_secret(self):
        self.config({"enabled": False}, candidates={"files": ["HANDOFF.md"]})
        log = self.home / "HANDOFF.md"
        log.write_text("", encoding="utf-8")
        for expected in (0, 1):
            with mock.patch.object(fn.shutil, "which", lambda name: None):
                code, out, err, _ = fn._hermes(self.ctx(), "field-notes", "candidates", timeout=60)
            self.assertEqual((code, json.loads(out)["candidates"]), (0, expected), err)
            log.write_text(f"🪤 {WORD}\n", encoding="utf-8")
        self.assertEqual(fake_hermes.asked(self.home), set())


class SkillTest(unittest.TestCase):
    def test_the_commands_of_the_skill_exist(self):
        skill = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
        for flag in ("--from-candidate", "--reject"):
            self.assertRegex(skill, re.escape(flag))


if __name__ == "__main__":
    unittest.main()
