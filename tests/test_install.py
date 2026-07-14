import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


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


if __name__ == "__main__":
    unittest.main()
