import unittest


class TestClassifyBash(unittest.TestCase):
    def test_safe(self):
        from ta.describe import classify_bash
        for c in ["ls -la", "cat f.txt", "git status", "git log --oneline",
                  "grep x f", "pwd", "FOO=1 ls"]:
            self.assertEqual(classify_bash(c), "safe", c)

    def test_dangerous(self):
        from ta.describe import classify_bash
        for c in ["rm -rf build/", "echo x > f", "git push origin main",
                  "mv a b", "pip install requests", "curl -X POST http://x"]:
            self.assertEqual(classify_bash(c), "dangerous", c)

    def test_dangerous_bypasses_are_gated(self):
        from ta.describe import classify_bash
        for c in ["echo hi; rm -rf /", "echo hi\nrm -rf /", "true||rm -rf /",
                  "echo $(rm -rf /tmp/x)", "sudo rm -rf /", "xargs rm -rf",
                  "git checkout -- .", "cat a | sh", "echo x > f"]:
            self.assertEqual(classify_bash(c), "dangerous", c)

    def test_git_mutating_subcommands_are_dangerous(self):
        # These mutate repo/global state and must NOT be under-gated as "safe",
        # even though they don't touch the working tree directly.
        from ta.describe import classify_bash
        for c in ["git stash", "git config user.name x",
                  "git remote add o url", "git branch newbranch"]:
            self.assertEqual(classify_bash(c), "dangerous", c)

    def test_git_readonly_subcommands_stay_safe(self):
        from ta.describe import classify_bash
        for c in ["git status", "git log --oneline", "git diff", "git show HEAD"]:
            self.assertEqual(classify_bash(c), "safe", c)

    def test_write_state_flags_gated_on_safe_heads(self):
        # sort -o/--output writes a file; date -s/--set sets the system clock.
        # Both heads are otherwise in _SAFE_HEADS, so these specific forms
        # must not be under-gated as "safe".
        from ta.describe import classify_bash
        for c in ["sort -o out.txt in.txt", "date -s '2020-01-01'"]:
            self.assertEqual(classify_bash(c), "dangerous", c)
        for c in ["sort file", "sort -s file", "date", "date +%s"]:
            self.assertEqual(classify_bash(c), "safe", c)


class TestGating(unittest.TestCase):
    def test_gated(self):
        from ta.describe import is_gated
        self.assertTrue(is_gated("Write", {"file_path": "/x"}))
        self.assertTrue(is_gated("Bash", {"command": "rm -rf x"}))

    def test_not_gated(self):
        from ta.describe import is_gated
        self.assertFalse(is_gated("Read", {}))
        self.assertFalse(is_gated("Bash", {"command": "ls"}))


class TestDescribe(unittest.TestCase):
    def test_abstract_hides_details(self):
        from ta.describe import describe_action
        d = describe_action("Bash", {"command": "rm -rf /secret/build"},
                            "abstract", cwd="/Users/x/Projects/data_engineering")
        self.assertIn("🗑", d["text"])
        self.assertIn("data_engineering", d["text"])
        self.assertNotIn("/secret/build", d["text"])

    def test_full_shows_command(self):
        from ta.describe import describe_action
        d = describe_action("Bash", {"command": "rm -rf /secret/build"}, "full")
        self.assertIn("/secret/build", d["text"])

    def test_file_edit_abstract(self):
        from ta.describe import describe_action
        d = describe_action("Write", {"file_path": "/Users/x/proj/secret.py"},
                            "abstract", cwd="/Users/x/proj")
        self.assertIn("✏️", d["text"])
        self.assertNotIn("secret.py", d["text"])

    def test_medium_uses_matched_head_in_chain(self):
        from ta.describe import describe_action
        d = describe_action("Bash", {"command": "cd /tmp && rm -rf x"}, "medium")
        self.assertIn("rm", d["text"])
        self.assertNotIn("cd", d["text"])


if __name__ == "__main__":
    unittest.main()
