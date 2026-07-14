import os
import tempfile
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

    def test_mode_off_returns_ask(self):
        from ta.hookcommon import run_pretooluse
        out = run_pretooluse({"tool_name": "Write", "tool_input": {"file_path": "/x"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")


class TestRunStop(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"  # do not spawn a real daemon in tests
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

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


if __name__ == "__main__":
    unittest.main()
