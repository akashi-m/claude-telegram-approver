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
        from ta import config, paths
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        mode = oct(os.stat(paths.config_path()).st_mode & 0o777)
        self.assertEqual(mode, "0o600")

    def test_load_does_not_leak_defaults(self):
        from ta import config
        # User overrides only credentials; nested dicts come from DEFAULTS.
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        cfg = config.load_config()
        cfg["notifications"]["on_stop"] = False  # must not corrupt module DEFAULTS
        # Fresh runtime dir with no config file -> pure defaults.
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        fresh = config.load_config()
        self.assertIs(fresh["notifications"]["on_stop"], True)

    def test_non_dict_json_falls_back_to_defaults(self):
        from ta import config, paths
        paths.config_path().write_text("null")
        cfg = config.load_config()
        self.assertEqual(cfg["detail_level"], "abstract")
        self.assertFalse(config.is_ready(cfg))


if __name__ == "__main__":
    unittest.main()
