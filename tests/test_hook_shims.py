import json
import os
import subprocess
import tempfile
import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


class TestShims(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()  # mode defaults to off
        self.env["TA_NO_DAEMON"] = "1"

    def test_pretooluse_off_emits_ask(self):
        proc = subprocess.run(
            ["python3", os.path.join(REPO, "hooks", "pretooluse.py")],
            input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": "/x"}}),
            capture_output=True, text=True, env=self.env, timeout=15)
        out = json.loads(proc.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_stop_off_no_output(self):
        proc = subprocess.run(
            ["python3", os.path.join(REPO, "hooks", "stop.py")],
            input=json.dumps({"stop_hook_active": True}),
            capture_output=True, text=True, env=self.env, timeout=15)
        self.assertEqual(proc.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
