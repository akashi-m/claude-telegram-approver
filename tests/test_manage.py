import json
import os
import subprocess
import tempfile
import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


class TestManage(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

        self.env["TA_NO_DAEMON"] = "1"

    def _run(self, *args):
        return subprocess.run(["python3", os.path.join(REPO, "manage.py"), *args],
                              capture_output=True, text=True, env=self.env, timeout=15)

    def test_mode_set_and_status(self):
        self._run("mode", "auto")
        with open(os.path.join(self.env["TA_RUNTIME_DIR"], "mode")) as f:
            self.assertEqual(f.read().strip(), "auto")

    def test_detail_set(self):
        # seed a config so save works
        self._run("mode", "off")
        self._run("detail", "full")
        cfg = json.load(open(os.path.join(self.env["TA_RUNTIME_DIR"], "config.json")))
        self.assertEqual(cfg["detail_level"], "full")

    def test_invalid_mode_exit_nonzero(self):
        self.assertNotEqual(self._run("mode", "banana").returncode, 0)


if __name__ == "__main__":
    unittest.main()
