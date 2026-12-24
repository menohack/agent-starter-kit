import tempfile
import unittest
from pathlib import Path

import rules_loaded


class Imports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        (self.root / "kit").mkdir()
        (self.root / "CLAUDE.md").write_text("@kit/CLAUDE.md\n\nMail me@example.com\n")

    def test_an_empty_submodule_is_reported(self):
        self.assertEqual(["kit/CLAUDE.md"], rules_loaded.missing_imports(self.root))

    def test_an_import_inside_an_import_is_followed(self):
        (self.root / "kit/CLAUDE.md").write_text("@AGENTS.md\n")
        self.assertEqual(["kit/AGENTS.md"], rules_loaded.missing_imports(self.root))
        (self.root / "kit/AGENTS.md").write_text("rules\n")
        self.assertEqual([], rules_loaded.missing_imports(self.root))


class Worktrees(unittest.TestCase):
    LISTING = ("worktree /r\nHEAD aaa\nbranch refs/heads/main\n\nworktree /r/merged\nHEAD bbb\nbranch refs/heads/m\n\n"
               "worktree /r/new\nHEAD aaa\nbranch refs/heads/n\n\nworktree /r/open\nHEAD ccc\nbranch refs/heads/o\n")

    def test_only_a_merged_branch_is_reported(self):
        found = rules_loaded.merged_worktrees(self.LISTING, {"aaa"}, lambda sha: sha in {"aaa", "bbb"})
        self.assertEqual(["/r/merged"], found)


    def test_a_rebased_copy_counts_as_merged(self):
        self.assertTrue(rules_loaded.is_merged("- 111\n- 222"))
        self.assertTrue(rules_loaded.is_merged(""))
        self.assertFalse(rules_loaded.is_merged("- 111\n+ 222"))
        self.assertFalse(rules_loaded.is_merged(None))


class Submodules(unittest.TestCase):
    def test_reads_the_paths(self):
        self.assertEqual(["kit"], rules_loaded.submodule_paths('[submodule "kit"]\n\tpath = kit\n\turl = https://x\n'))


if __name__ == "__main__":
    unittest.main()
