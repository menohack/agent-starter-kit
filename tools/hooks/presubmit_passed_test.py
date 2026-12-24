import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import presubmit_passed

TOOLS = Path(presubmit_passed.__file__).resolve().parents[1]
ZEROS = "0" * 40


class Pushed(unittest.TestCase):
    def test_leaves_out_a_deleted_ref(self):
        text = f"refs/heads/a {'1' * 40} refs/heads/a {ZEROS}\n(delete) {ZEROS} refs/heads/b {'2' * 40}\n"
        self.assertEqual([("refs/heads/a", "1" * 40)], presubmit_passed.pushed(text))


class Push(unittest.TestCase):
    """The real hook and recorder against a scratch repository."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "ALLOW_"))}
        self.env["KIT_HOST"] = str(self.root)
        self.git("init", "-q", "-b", "main")
        self.commit("one")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.root, env=self.env,
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text):
        (self.root / "f.txt").write_text(text)
        self.git("add", ".")
        self.git("commit", "-q", "-m", text)

    def record(self, step):
        subprocess.run([sys.executable, str(TOOLS / "presubmit_record.py"), step], env=self.env, check=True, capture_output=True)

    def push(self, **env):
        line = f"refs/heads/main {self.git('rev-parse', 'HEAD')} refs/heads/main {ZEROS}\n"
        return subprocess.run([sys.executable, str(TOOLS / "hooks/presubmit_passed.py")], input=line, env={**self.env, **env},
                              capture_output=True, text=True).returncode

    def test_content_that_never_passed_is_refused(self):
        self.assertEqual(1, self.push())

    def test_content_that_passed_is_pushed_even_after_its_message_changes(self):
        self.record("begin")
        self.record("pass")
        self.git("commit", "-q", "--amend", "-m", "better words")
        self.assertEqual(0, self.push())

    def test_a_later_commit_is_refused(self):
        self.record("begin")
        self.record("pass")
        self.commit("two")
        self.assertEqual(1, self.push())

    def test_a_run_over_uncommitted_changes_does_not_count(self):
        (self.root / "f.txt").write_text("edited")
        self.record("begin")
        self.record("pass")
        self.assertEqual(1, self.push())

    def test_a_commit_made_during_the_run_does_not_count(self):
        self.record("begin")
        self.commit("two")
        self.record("pass")
        self.assertEqual(1, self.push())

    def test_a_person_can_allow_it(self):
        self.assertEqual(0, self.push(ALLOW_UNCHECKED_PUSH="1"))


if __name__ == "__main__":
    unittest.main()
