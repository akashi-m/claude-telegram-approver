import os
import unittest


class TestPaths(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = "/tmp/ta-test-paths"

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_config_path_under_override(self):
        from ta import paths
        self.assertEqual(str(paths.config_path()), "/tmp/ta-test-paths/config.json")
        self.assertEqual(str(paths.requests_dir()), "/tmp/ta-test-paths/requests")

    def test_ensure_dirs_creates_subdirs(self):
        from ta import paths
        paths.ensure_dirs()
        self.assertTrue(paths.requests_dir().is_dir())
        self.assertTrue(paths.responses_dir().is_dir())
        self.assertTrue(paths.inbox_dir().is_dir())

    def test_default_runtime_dir_without_override(self):
        from ta import paths
        saved = os.environ.pop("TA_RUNTIME_DIR", None)
        try:
            self.assertTrue(str(paths.runtime_dir()).endswith("/.claude/telegram-approver"))
        finally:
            if saved is not None:
                os.environ["TA_RUNTIME_DIR"] = saved


if __name__ == "__main__":
    unittest.main()
