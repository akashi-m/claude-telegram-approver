import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestShims(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()  # mode defaults to off
        self.env["TA_NO_DAEMON"] = "1"

    def _run(self, script, payload):
        return subprocess.run(
            [sys.executable, os.path.join(REPO, "hooks", script)],
            input=json.dumps(payload),
            capture_output=True, text=True, env=self.env, timeout=15)

    def test_pretooluse_off_emits_nothing(self):
        # mode off ⇒ true passthrough: the shim must emit no output at all.
        proc = self._run("pretooluse.py",
                         {"tool_name": "Write", "tool_input": {"file_path": "/x"}})
        self.assertEqual(proc.stdout.strip(), "")

    def test_pretooluse_crash_fails_safe_to_ask(self):
        # A malformed payload (non-dict tool_input) makes run_pretooluse raise;
        # the shim MUST catch it and emit "ask" — never fail open.
        rt = tempfile.mkdtemp()
        with open(os.path.join(rt, "mode"), "w") as f:
            f.write("on")
        with open(os.path.join(rt, "config.json"), "w") as f:
            json.dump({"bot_token": "T", "owner_chat_id": 1}, f)
        self.env["TA_RUNTIME_DIR"] = rt
        proc = self._run("pretooluse.py", {"tool_name": "Bash", "tool_input": "not-a-dict"})
        out = json.loads(proc.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_stop_off_no_output(self):
        proc = self._run("stop.py", {"stop_hook_active": True})
        self.assertEqual(proc.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
