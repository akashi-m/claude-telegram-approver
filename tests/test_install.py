import os
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestMerge(unittest.TestCase):
    def test_adds_all_events(self):
        from ta.install import merge_hooks_into_settings
        s = merge_hooks_into_settings({}, REPO)
        for ev in ("PreToolUse", "Notification", "Stop", "SessionStart", "SessionEnd"):
            self.assertIn(ev, s["hooks"])

    def test_idempotent(self):
        from ta.install import merge_hooks_into_settings
        s1 = merge_hooks_into_settings({}, REPO)
        s2 = merge_hooks_into_settings(s1, REPO)
        self.assertEqual(len(s2["hooks"]["PreToolUse"]), 1)

    def test_preserves_existing_unrelated_hook(self):
        from ta.install import merge_hooks_into_settings
        existing = {"hooks": {"PreToolUse": [{"matcher": "Foo",
                    "hooks": [{"type": "command", "command": "/other/thing.sh"}]}]}}
        s = merge_hooks_into_settings(existing, REPO)
        cmds = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertIn("/other/thing.sh", cmds)
        self.assertTrue(any("pretooluse.py" in c for c in cmds))

    def test_unmerge_removes_ours_keeps_others(self):
        from ta.install import merge_hooks_into_settings, unmerge_hooks_from_settings
        s = merge_hooks_into_settings(
            {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "/x.sh"}]}]}}, REPO)
        s = unmerge_hooks_from_settings(s, REPO)
        cmds = [h["command"] for e in s["hooks"].get("Stop", []) for h in e["hooks"]]
        self.assertIn("/x.sh", cmds)
        self.assertFalse(any("stop.py" in c and REPO in c for c in cmds))

    def test_mixed_ownership_preserves_foreign(self):
        from ta.install import merge_hooks_into_settings, unmerge_hooks_from_settings
        ours = os.path.join(REPO, "hooks", "pretooluse.py")
        existing = {"hooks": {"PreToolUse": [{"matcher": "X", "hooks": [
            {"type": "command", "command": "/other/tool.sh"},
            {"type": "command", "command": f"python3 {ours}"},
        ]}]}}
        s = merge_hooks_into_settings(existing, REPO)
        cmds = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertIn("/other/tool.sh", cmds)
        self.assertTrue(any("pretooluse.py" in c for c in cmds))
        s = unmerge_hooks_from_settings(s, REPO)
        cmds = [h["command"] for e in s["hooks"].get("PreToolUse", []) for h in e["hooks"]]
        self.assertIn("/other/tool.sh", cmds)
        self.assertFalse(any(REPO in c and "pretooluse.py" in c for c in cmds))

    def test_non_hooks_keys_survive(self):
        from ta.install import merge_hooks_into_settings, unmerge_hooks_from_settings
        base = {"statusLine": "x", "enabledPlugins": {"p": True},
                "permissions": {"allow": ["Bash"]}}
        s = merge_hooks_into_settings(base, REPO)
        self.assertEqual(s["statusLine"], "x")
        self.assertEqual(s["enabledPlugins"], {"p": True})
        self.assertEqual(s["permissions"], {"allow": ["Bash"]})
        s = unmerge_hooks_from_settings(s, REPO)
        self.assertEqual(s["statusLine"], "x")
        self.assertEqual(s["enabledPlugins"], {"p": True})
        self.assertEqual(s["permissions"], {"allow": ["Bash"]})
        self.assertNotIn("hooks", s)  # FIX 6: empty hooks dict removed entirely


class TestReadSettings(unittest.TestCase):
    def setUp(self):
        from ta import install
        self._orig = install.settings_path
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        from ta import install
        install.settings_path = self._orig

    def test_read_settings_raises_on_unreadable(self):
        from ta import install
        bad = Path(self.tmpdir) / "settings.json"
        install.settings_path = lambda: bad
        bad.write_text("{bad json,")
        with self.assertRaises(install.SettingsUnreadable):
            install.read_settings()
        bad.write_text("[]")  # valid JSON but not an object
        with self.assertRaises(install.SettingsUnreadable):
            install.read_settings()


if __name__ == "__main__":
    unittest.main()
