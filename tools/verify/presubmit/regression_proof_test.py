import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import regression_proof

CFG = {
    "source_globs": ["*.py"],
    "test_globs": ["*_test.py"],
}
COMMAND = [sys.executable, "-m", "unittest", "discover", "-p", "*_test.py"]


class FixCommits(unittest.TestCase):
    def test_selects_fixes_without_an_exception(self):
        entries = [
            ("a" * 40, "Fix add\n\nFixes: PROJ-1"),
            ("b" * 40, "Tidy names"),
            ("c" * 40, "Fix typo\n\nFixes: PROJ-2\nTest-Exception: log message wording only"),
            ("d" * 40, "Mention Fixes: inline only"),
        ]
        self.assertEqual(["a" * 40], regression_proof.fix_commits(entries))


class AgainstARealRepo(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="regression-proof-test-"))
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "test")
        self.git("config", "commit.gpgsign", "false")
        self.write("calc.py", "def add(a, b):\n    return a - b\n")
        self.commit("Add calc")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, name, text):
        (self.root / name).write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def entries(self):
        return [(sha, self.git("log", "-1", "--format=%B", sha)) for sha in
                self.git("rev-list", "--reverse", "HEAD~1..HEAD").split()]

    def test_a_test_that_reproduces_the_bug_passes_the_gate(self):
        self.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.write("calc_test.py", "import unittest\nimport calc\n\n"
                                   "class Add(unittest.TestCase):\n"
                                   "    def test_adds(self):\n        self.assertEqual(4, calc.add(2, 2))\n")
        self.commit("Fix add\n\nFixes: PROJ-1")
        self.assertEqual([], regression_proof.check(self.root, self.entries(), CFG, COMMAND))

    def test_a_test_that_passes_without_the_fix_is_refused(self):
        self.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.write("calc_test.py", "import unittest\nimport calc\n\n"
                                   "class Add(unittest.TestCase):\n"
                                   "    def test_zero(self):\n        self.assertEqual(0, calc.add(0, 0))\n")
        self.commit("Fix add\n\nFixes: PROJ-1")
        problems = regression_proof.check(self.root, self.entries(), CFG, COMMAND)
        self.assertEqual(1, len(problems))
        self.assertIn("pass without the fix", problems[0])

    def test_a_fix_with_no_test_is_refused(self):
        self.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.commit("Fix add\n\nFixes: PROJ-1")
        problems = regression_proof.check(self.root, self.entries(), CFG, COMMAND)
        self.assertEqual(1, len(problems))
        self.assertIn("no test", problems[0])

    def test_a_broken_command_proves_nothing(self):
        self.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.write("calc_test.py", "import unittest\n")
        self.commit("Fix add\n\nFixes: PROJ-1")
        problems = regression_proof.check(self.root, self.entries(), CFG,
                                          ["definitely-not-a-command-xyz"])
        self.assertEqual(1, len(problems))
        self.assertIn("command is broken", problems[0])

    def test_leaves_no_worktree_behind(self):
        self.write("calc_test.py", "import unittest\n")
        self.commit("Fix\n\nFixes: PROJ-1")
        regression_proof.check(self.root, self.entries(), CFG, COMMAND)
        self.assertEqual(1, len(self.git("worktree", "list").splitlines()))


if __name__ == "__main__":
    unittest.main()
