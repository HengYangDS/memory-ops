"""Tests for the words audit: a missed, an unread and an uncovered conversation each show."""

import collections
import importlib.util
import json
import pathlib
import sqlite3
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("words_audit", HERE / "words_audit.py")
words_audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(words_audit)

SINCE, UNTIL = "2031-01-01T00:00:00+00:00", "2031-01-03T00:00:00+00:00"


def message(number, source="own", at="2031-01-02T00:00:00.000Z", index=None, agent="claude-code"):
    return {
        "agent": agent,
        "session": "s",
        "message_id": f"m{number}",
        "timestamp": at,
        "index": index,
        "source": source,
    }


class WordsAudit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def transcript(self, name, cwd="/work/in"):
        path = self.folder / f"{name}.jsonl"
        path.write_text('{"type":"summary"}\nnot json "cwd"\n' + json.dumps({"cwd": cwd}) + "\n")
        return path

    def run_audit(self, conversations, stored=(), delivered=None, agent="claude-code", served=None):
        def read(path):
            found = conversations[path]
            if isinstance(found, Exception):
                raise found
            return found

        return words_audit.audit(
            [
                (agent, path.stem, lambda p=path: words_audit.first_cwd(p), lambda p=path: read(p))
                for path in conversations
            ],
            served or (lambda _session, cwd: cwd == "/work/in"),
            collections.Counter(words_audit.key(m) for m in stored),
            {path.stem for path in conversations} if delivered is None else delivered,
            SINCE,
            UNTIL,
        )

    def test_stored_messages_are_no_problem(self):
        said = [message(1), message(2, "control", index=0)]
        problems, inside, outside, read = self.run_audit({self.transcript("a"): said}, said)
        self.assertEqual((problems, inside, dict(outside), read), ([], 2, {}, 1))

    def test_a_message_stored_under_another_session_is_found(self):
        said = [message(1), message(2)]
        stored = [message(1) | {"session": "parent"}, message(2)]
        problems, inside, *_ = self.run_audit({self.transcript("a"): said}, stored=stored)
        self.assertEqual((problems, inside), ([], 2))

    def test_a_message_with_the_same_time_but_another_id_is_still_missed(self):
        said = [message(1)]
        stored = [message(2) | {"session": "parent"}]
        problems, *_ = self.run_audit({self.transcript("a"): said}, stored=stored)
        self.assertEqual(problems, ["MISSED  claude-code a in /work/in: 1 of 1"])

    def test_one_answer_of_a_form_missing_is_reported(self):
        answers = [message(1, "control", index=0), message(1, "control", index=1)]
        problems, *_ = self.run_audit({self.transcript("abcdefghij"): answers}, answers[:1])
        self.assertEqual(problems, ["MISSED  claude-code abcdefghij in /work/in: 1 of 2"])

    def test_only_the_owners_messages_inside_the_window_count(self):
        said = [
            message(1, "relayed"),
            message(2, "pending"),
            message(3, at="2030-12-31T23:59:59.000Z"),
            message(4, at="2031-01-03T00:00:01.000Z"),
        ]
        self.assertEqual(self.run_audit({self.transcript("a"): said})[:2], ([], 0))

    def test_a_refused_conversation_is_unread_and_the_next_is_still_read(self):
        conversations = {
            self.transcript("a"): ValueError("shape"),
            self.transcript("b"): [message(1)],
        }
        problems, inside, _, read = self.run_audit(conversations, [message(1)])
        self.assertEqual((problems, inside, read), (["UNREAD  claude-code a: ValueError"], 1, 1))

    def test_messages_outside_every_record_are_counted_not_flagged(self):
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", "/work/out"): [message(1), message(2)]}
        )
        self.assertEqual((problems, inside, dict(outside)), ([], 0, {"/work/out": 2}))

    def test_a_conversation_in_a_temporary_folder_is_a_test_not_the_owners(self):
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", tempfile.gettempdir()): [message(1)]}
        )
        self.assertEqual((problems, inside, dict(outside)), ([], 0, {}))

    def test_a_temporary_folder_is_left_out_where_a_record_serves_it(self):
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", tempfile.gettempdir()): [message(1)]},
            served=lambda _session, cwd: True,
        )
        self.assertEqual((problems, inside, dict(outside)), ([], 0, {}))

    def test_a_skills_audit_run_in_a_worktree_is_a_harness_run_not_the_owners(self):
        run = (
            "/work/agent-skills-worktrees/20261231-ddwg-pin-v114/skills-audit/"
            "l2-20261231-ddwg-update/runs/data-department-work/codex/work"
        )
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", run): [message(1)]}, served=lambda _session, cwd: True
        )
        self.assertEqual((problems, inside, dict(outside)), ([], 0, {}))

    def test_a_conversation_in_another_worktree_folder_is_still_the_owners(self):
        folder = "/work/agent-skills-worktrees/20270102-some-task"
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", folder): [message(1)]}, served=lambda _session, cwd: True
        )
        self.assertEqual(
            (problems, inside),
            ([f"MISSED  claude-code a in {folder}: 1 of 1"], 1),
        )

    def test_a_codex_message_stored_under_its_completed_item_id_is_found(self):
        said = [message(1, "pending", agent="codex") | {"completed_id": "item-1"}]
        stored = [message(1, "pending", agent="codex") | {"message_id": "item-1"}]
        problems, inside, *_ = self.run_audit(
            {self.transcript("a"): said}, stored=stored, agent="codex"
        )
        self.assertEqual((problems, inside), ([], 1))

    def test_a_codex_message_whose_completed_item_is_not_stored_is_missed(self):
        said = [message(1, "pending", agent="codex") | {"completed_id": "item-2"}]
        stored = [message(1, "pending", agent="codex") | {"message_id": "item-1"}]
        problems, *_ = self.run_audit({self.transcript("a"): said}, stored=stored, agent="codex")
        self.assertEqual(problems, ["MISSED  codex a in /work/in: 1 of 1"])

    def test_a_message_of_unproved_origin_counts_where_the_client_never_proves_it(self):
        said = [message(1, "pending", agent="codex")]
        problems, inside, *_ = self.run_audit({self.transcript("a"): said}, agent="codex")
        self.assertEqual((problems, inside), (["MISSED  codex a in /work/in: 1 of 1"], 1))

    def test_a_prompt_without_any_delivery_is_reported_but_a_goal_turn_is_not(self):
        typed = message(1, "pending", agent="codex") | {"evidence": "turn_trigger=composer; x"}
        goal = message(2, "pending", agent="codex") | {"evidence": "turn_trigger=goal; x"}
        conversations = {self.transcript("a"): [typed], self.transcript("b"): [goal]}
        problems, *_ = self.run_audit(conversations, [typed, goal], set(), "codex")
        self.assertEqual(
            problems, ["UNDELIVERED  codex a in /work/in: no projection was ever sent to it"]
        )

    def test_a_lost_answer_shows_although_another_of_its_form_has_the_same_key(self):
        answers = [message(1, "control", agent="hermes")] * 2
        problems, *_ = self.run_audit({self.transcript("a"): answers}, answers[:1], agent="hermes")
        self.assertEqual(problems, ["MISSED  hermes a in /work/in: 1 of 2"])

    def test_a_conversation_two_records_claim_is_unread_and_the_next_is_still_read(self):
        def serves(session, _cwd):
            if session == "a":
                raise ValueError("two records serve it")
            return True

        said = [("claude-code", s, lambda: "/work/in", lambda: [message(1)]) for s in "ab"]
        stored = collections.Counter([words_audit.key(message(1))])
        problems, inside, *_ = words_audit.audit(said, serves, stored, {"b"}, SINCE, UNTIL)
        self.assertEqual((problems, inside), (["UNREAD  claude-code a: ValueError"], 1))

    def test_a_conversation_deleted_while_the_audit_runs_does_not_stop_it(self):
        gone = self.folder / "gone.jsonl"
        self.assertEqual(words_audit.written_since([gone], 0), [])

    def test_a_conversation_without_a_folder_is_counted_by_agent(self):
        hermes = ("hermes", "s", lambda: None, lambda: [message(1, "pending", agent="hermes")])
        found = words_audit.audit(
            [hermes], lambda _s, cwd: bool(cwd), collections.Counter(), set(), SINCE, UNTIL
        )
        self.assertEqual((found[0], dict(found[2])), ([], {"hermes without a folder": 1}))

    def test_codex_logs_are_found_with_their_folder_and_a_huge_one_is_not_read(self):
        logs = self.folder / ".codex/sessions/2031/01/02"
        logs.mkdir(parents=True)
        name = "019f4fbf-b0b7-7e22-85ea-9c546512972e"
        path = logs / f"rollout-2031-01-02T00-00-00-{name}.jsonl"
        header = {"id": name, "session_id": name, "cwd": "/work/in"}
        path.write_text(json.dumps({"type": "session_meta", "payload": header}))
        [(agent, session, folder, read)] = words_audit.codex(self.folder, 0, lambda _path: ["m"])
        self.assertEqual((agent, session, folder(), read()), ("codex", name, "/work/in", ["m"]))
        header["session_id"] = "its parent"
        path.write_text(json.dumps({"type": "session_meta", "payload": header}))
        self.assertEqual(read(), [])
        with path.open("ab") as log:
            log.truncate(words_audit.LARGEST + 1)
        self.assertRaises(words_audit.TooLarge, read)

    def test_hermes_conversations_come_from_its_store_with_the_folder_it_holds(self):
        self.assertEqual(list(words_audit.hermes(self.folder, 0, None)), [])
        (self.folder / ".hermes").mkdir()
        with sqlite3.connect(self.folder / ".hermes/state.db") as store:
            store.executescript(
                "create table sessions (id, cwd, started_at);"
                "create table messages (session_id, role, timestamp);"
                "insert into sessions values ('new', '/work/in', 1), ('old', '/work/in', 1);"
                "insert into messages values ('new', 'user', 9), ('old', 'user', 1);"
            )
        store.close()
        found = words_audit.hermes(self.folder, 5, lambda _store, name: name)
        self.assertEqual(
            [(a, s, f(), r()) for a, s, f, r in found], [("hermes", "new", "/work/in", "new")]
        )

    def test_a_private_chat_no_record_serves_is_named_without_its_id(self):
        chats = [("weixin:me", 42, True), ("wecom:me", 8, False), ("telegram:secret", 3, True)]
        records = [{"chats": ["weixin:me", "wecom:me", "signal:gone"]}, {"chats": []}]
        self.assertEqual(
            words_audit.unserved(chats, records),
            [
                "UNSERVED  a private Hermes chat on wecom: 8 messages typed, in no record",
                "UNSERVED  a private Hermes chat on telegram: 3 messages typed, in no record",
                "UNSERVED  a private Hermes chat on signal: "
                "a record names it, but it is not found in Hermes's store",
            ],
        )

    def test_only_a_new_item_in_force_without_a_path_is_named(self):
        def item(name, state="active", applies=None):
            return {"id": name, "level": "decision", "state": state, "applies": applies}

        accepted = next(iter(words_audit.EVERY_PROJECT))
        items = [item(accepted), item("D-1", "done"), item("D-2", applies=["/work"]), item("D-3")]
        self.assertEqual(words_audit.unscoped(items), ["UNSCOPED  D-3 (decision) has no path"])

    def test_an_item_whose_absolute_path_no_longer_exists_is_named(self):
        def item(name, applies):
            return {"id": name, "level": "decision", "state": "active", "applies": applies}

        gone = str(self.folder / "renamed-away")
        items = [
            item("D-1", [str(self.folder), gone + "/**"]),
            item("D-2", ["relative/**"]),
            item("D-3", [str(self.folder), gone]),
        ]
        self.assertEqual(
            words_audit.deadpaths(items),
            [
                f"DEADPATH  D-1 (decision): {gone}/** does not exist",
                f"DEADPATH  D-3 (decision): {gone} does not exist",
            ],
        )

    def test_a_transcript_without_a_folder_has_none(self):
        path = self.folder / "none.jsonl"
        path.write_text('{"type":"summary"}\n')
        self.assertIsNone(words_audit.first_cwd(path))


class SymphronApi(unittest.TestCase):
    def test_the_symphron_names_the_audit_uses_still_exist(self):
        link = pathlib.Path.home() / ".local/bin/symphron"
        python = link.resolve().parent / "python"
        if not link.exists() or not python.exists():
            self.skipTest("symphron is not installed on this host")
        code = (
            "import importlib.util\n"
            "path = " + repr(str(HERE / "words_audit.py")) + "\n"
            "spec = importlib.util.spec_from_file_location('words_audit', path)\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "assert all(map(callable, module.symphron_api()))\n"
        )
        found = subprocess.run([str(python), "-I", "-c", code], capture_output=True, text=True)
        self.assertEqual(found.returncode, 0, found.stderr)


if __name__ == "__main__":
    unittest.main()
