import json
import os
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestManage(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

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
        with open(os.path.join(self.env["TA_RUNTIME_DIR"], "config.json")) as f:
            cfg = json.load(f)
        self.assertEqual(cfg["detail_level"], "full")

    def test_invalid_mode_exit_nonzero(self):
        self.assertNotEqual(self._run("mode", "banana").returncode, 0)

    def test_status_reports_daemon_state(self):
        pid_file = os.path.join(self.env["TA_RUNTIME_DIR"], "daemon.pid")
        with open(pid_file, "w") as f:
            f.write(str(os.getpid()))
        self.assertIn("running", self._run("status").stdout)
        with open(pid_file, "w") as f:
            f.write(str(2 ** 31 - 1))  # a pid that (almost certainly) isn't alive
        self.assertIn("stopped", self._run("status").stdout)


if __name__ == "__main__":
    unittest.main()
