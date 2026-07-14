import json
import os
import tempfile
import threading
import unittest


class TestDecideTarget(unittest.TestCase):
    def test_matrix(self):
        from ta.hookcommon import decide_target
        self.assertEqual(decide_target("off", 999, 120), "passthrough")
        self.assertEqual(decide_target("on", 0, 120), "telegram")
        self.assertEqual(decide_target("auto", 5, 120), "terminal")   # at desk
        self.assertEqual(decide_target("auto", 300, 120), "telegram")  # away


class TestPreOutputs(unittest.TestCase):
    def test_builders(self):
        from ta.hookcommon import pre_ask, pre_allow, pre_deny
        self.assertEqual(pre_ask()["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertEqual(pre_allow("r")["hookSpecificOutput"]["permissionDecision"], "allow")
        self.assertEqual(pre_deny("r")["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_answer_reason_contains_choice(self):
        from ta.hookcommon import answer_reason
        self.assertIn("Вариант B", answer_reason("Q?", "Вариант B"))


class TestRunPretoolPassthroughWhenOff(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_mode_off_returns_none(self):
        # mode off ⇒ true no-op (emit nothing), NOT a forced "ask" prompt.
        from ta.hookcommon import run_pretooluse
        out = run_pretooluse({"tool_name": "Write", "tool_input": {"file_path": "/x"}})
        self.assertIsNone(out)


class TestRunPretoolQuestion(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_multi_question_falls_back_to_ask(self):
        # Two questions in one AskUserQuestion call is unsupported in v1 →
        # must degrade to a terminal prompt, never fabricate an answer.
        from ta.hookcommon import run_pretooluse
        tool_input = {"questions": [
            {"question": "Q1?", "options": [{"label": "A"}, {"label": "B"}]},
            {"question": "Q2?", "options": [{"label": "C"}, {"label": "D"}]},
        ]}
        out = run_pretooluse({"tool_name": "AskUserQuestion", "tool_input": tool_input})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")


class TestRunNotification(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_writes_notify_request(self):
        from ta import hookcommon, ipc
        hookcommon.run_notification({"message": "нужно внимание"})
        recs = ipc.claim_requests()
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["type"], "notify")
        self.assertIn("нужно внимание", recs[0]["payload"]["text"])


class TestRunSession(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_two_sessions_registered_then_one_removed(self):
        from ta import hookcommon
        hookcommon.run_session({"session_id": "s1", "cwd": "/a"}, "start")
        hookcommon.run_session({"session_id": "s2", "cwd": "/b"}, "start")
        st = hookcommon._load_state()
        self.assertIn("s1", st["sessions"])   # merge preserved both
        self.assertIn("s2", st["sessions"])
        hookcommon.run_session({"session_id": "s1"}, "end")
        st = hookcommon._load_state()
        self.assertNotIn("s1", st["sessions"])  # only s1 deregistered
        self.assertIn("s2", st["sessions"])


class TestLastAssistantSummary(unittest.TestCase):
    def test_skips_null_message_rows(self):
        from ta.hookcommon import _last_assistant_summary
        d = tempfile.mkdtemp()
        path = os.path.join(d, "transcript.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": None}) + "\n")
            f.write(json.dumps({"type": "user", "message": "ignored"}) + "\n")
            f.write(json.dumps({"type": "assistant", "message": {
                "content": [{"type": "text", "text": "итог готов"}]}}) + "\n")
        self.assertEqual(_last_assistant_summary(path), "итог готов")


class TestRunStop(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"  # do not spawn a real daemon in tests
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_injects_inbox_message(self):
        from ta import ipc
        from ta import hookcommon
        ipc.push_inbox("сделай X")
        out = hookcommon.run_stop({"stop_hook_active": True})
        self.assertEqual(out, {"decision": "block", "reason": "сделай X"})

    def test_no_message_no_block(self):
        from ta import hookcommon
        out = hookcommon.run_stop({"stop_hook_active": True})
        self.assertIsNone(out)


class TestRunStopDetailLevel(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"  # do not spawn a real daemon in tests
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_abstract_sends_generic_done_with_no_transcript_text(self):
        # detail_level defaults to "abstract" -> must never leak transcript text.
        from ta import hookcommon, ipc
        hookcommon.run_stop({"stop_hook_active": True})
        recs = ipc.claim_requests()
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["type"], "notify")
        self.assertEqual(recs[0]["payload"]["text"], "✅ Готово.")

    def test_full_includes_transcript_summary(self):
        from ta import config, hookcommon, ipc
        config.save_config({"bot_token": "T", "owner_chat_id": 1, "detail_level": "full"})
        d = tempfile.mkdtemp()
        path = os.path.join(d, "transcript.jsonl")
        with open(path, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {
                "content": [{"type": "text", "text": "итог готов"}]}}) + "\n")
        hookcommon.run_stop({"stop_hook_active": True, "transcript_path": path})
        recs = ipc.claim_requests()
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["type"], "notify")
        text = recs[0]["payload"]["text"]
        self.assertTrue(text.startswith("✅ Готово. "), text)
        self.assertIn("итог готов", text)


class TestRunStopContinuation(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"
        from ta import config, modes
        # Short wait window so the real wait_inbox path is exercised quickly.
        config.save_config({"bot_token": "T", "owner_chat_id": 1,
                            "continuation": {"wait_seconds": 2}})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)
        os.environ.pop("TA_NO_DAEMON", None)

    def test_waits_for_delayed_inbox_message(self):
        # No stop_hook_active → run_stop must block on wait_inbox and pick up a
        # message that arrives mid-wait (proves the real continuation path).
        from ta import hookcommon, ipc
        timer = threading.Timer(0.2, lambda: ipc.push_inbox("go"))
        timer.start()
        try:
            out = hookcommon.run_stop({})
        finally:
            timer.cancel()
        self.assertEqual(out, {"decision": "block", "reason": "go"})


if __name__ == "__main__":
    unittest.main()
