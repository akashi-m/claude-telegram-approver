import os
import tempfile
import unittest


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["TA_RUNTIME_DIR"] = self.tmp

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_defaults_when_no_file(self):
        from ta import config
        cfg = config.load_config()
        self.assertEqual(cfg["detail_level"], "abstract")
        self.assertEqual(cfg["approval"]["timeout_seconds"], 1800)
        self.assertFalse(config.is_ready(cfg))

    def test_deep_merge_keeps_defaults(self):
        from ta import config
        config.save_config({"bot_token": "T", "owner_chat_id": 42,
                            "approval": {"timeout_seconds": 60}})
        cfg = config.load_config()
        self.assertEqual(cfg["approval"]["timeout_seconds"], 60)
        self.assertEqual(cfg["approval"]["on_timeout"], "ask")  # default preserved
        self.assertTrue(config.is_ready(cfg))

    def test_save_is_chmod_600(self):
        from ta import config
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        mode = oct(os.stat(config.paths.config_path()).st_mode & 0o777)
        self.assertEqual(mode, "0o600")


if __name__ == "__main__":
    unittest.main()
