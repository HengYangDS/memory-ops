"""Tests for the words audit: a missed, an unread and an uncovered conversation each show."""

import importlib.util
import json
import pathlib
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("words_audit", HERE / "words_audit.py")
words_audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(words_audit)

SINCE, UNTIL = "2031-01-01T00:00:00+00:00", "2031-01-03T00:00:00+00:00"


def message(number, source="own", at="2031-01-02T00:00:00.000Z", index=None):
    return {
        "agent": "claude-code",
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

    def run_audit(self, conversations, stored=()):
        def extract(path):
            found = conversations[path]
            if isinstance(found, Exception):
                raise found
            return found

        return words_audit.audit(
            conversations,
            extract,
            lambda _session, cwd: cwd == "/work/in",
            {words_audit.key(m) for m in stored},
            SINCE,
            UNTIL,
        )

    def test_stored_messages_are_no_problem(self):
        said = [message(1), message(2, "control", index=0)]
        problems, inside, outside, read = self.run_audit({self.transcript("a"): said}, said)
        self.assertEqual((problems, inside, dict(outside), read), ([], 2, {}, 1))

    def test_one_answer_of_a_form_missing_is_reported(self):
        answers = [message(1, "control", index=0), message(1, "control", index=1)]
        problems, *_ = self.run_audit({self.transcript("abcdefghij"): answers}, answers[:1])
        self.assertEqual(problems, ["MISSED  abcdefgh in /work/in: 1 of 2"])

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
        self.assertEqual((problems, inside, read), (["UNREAD  a: ValueError"], 1, 1))

    def test_messages_outside_every_record_are_counted_not_flagged(self):
        problems, inside, outside, _ = self.run_audit(
            {self.transcript("a", "/work/out"): [message(1), message(2)]}
        )
        self.assertEqual((problems, inside, dict(outside)), ([], 0, {"/work/out": 2}))

    def test_only_a_new_item_in_force_without_a_path_is_named(self):
        def item(name, state="active", applies=None):
            return {"id": name, "level": "decision", "state": state, "applies": applies}

        accepted = next(iter(words_audit.EVERY_PROJECT))
        items = [item(accepted), item("D-1", "done"), item("D-2", applies=["/work"]), item("D-3")]
        self.assertEqual(words_audit.unscoped(items), ["UNSCOPED  D-3 (decision) has no path"])

    def test_a_transcript_without_a_folder_has_none(self):
        path = self.folder / "none.jsonl"
        path.write_text('{"type":"summary"}\n')
        self.assertIsNone(words_audit.first_cwd(path))


if __name__ == "__main__":
    unittest.main()
