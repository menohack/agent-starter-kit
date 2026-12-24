import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _repo

CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "KIT_HOST"}


class Merge(unittest.TestCase):
    def test_overrides_win_at_any_depth_and_lists_replace(self):
        defaults = {"a": [1, 2], "tests": {"base_ref": "main", "coverage": {"min": 80, "exclude": ["x"]}}}
        overrides = {"a": [3], "tests": {"coverage": {"exclude": []}}}
        self.assertEqual({"a": [3], "tests": {"base_ref": "main", "coverage": {"min": 80, "exclude": []}}},
                         _repo.merge(defaults, overrides))


class InsideAHost(unittest.TestCase):
    """The kit's working files, committed to a scratch repo and added to a host as a submodule."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(tempfile.mkdtemp(prefix="kit-host-test-")).resolve()
        cls.origin, cls.host = cls.scratch / "origin", cls.scratch / "host"
        shutil.copytree(_repo.KIT / "tools", cls.origin / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(_repo.KIT / "Taskfile.yml", cls.origin)
        shutil.copy(_repo.KIT / ".gitignore", cls.origin)
        (cls.origin / ".claude").mkdir()
        shutil.copy(_repo.KIT / ".claude/settings.json", cls.origin / ".claude")
        cls.commit(cls.origin)
        cls.host.mkdir()
        cls.git(cls.host, "init", "-q")
        cls.git(cls.host, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(cls.origin), "kit")
        cls.write("Taskfile.yml", "version: '3'\nincludes:\n  kit:\n    taskfile: kit/Taskfile.yml\n    dir: kit\n"
                                  "    flatten: true\ntasks:\n  hello:\n    cmds:\n      - task: lint\n")
        cls.write("tools/verify/gates.json", json.dumps({"issue_prefixes": ["HOST"]}))
        settings = (_repo.KIT / ".claude/settings.json").read_text(encoding="utf-8")
        cls.write(".claude/settings.json", settings.replace("/tools/hooks/", "/kit/tools/hooks/"))
        cls.commit(cls.host)

    @classmethod
    def tearDownClass(cls):
        for path in cls.scratch.rglob("*"):
            if path.is_file():
                path.chmod(0o600)
        shutil.rmtree(cls.scratch)

    def tearDown(self):
        self.git(self.host, "reset", "-q", "--hard")
        self.git(self.host, "clean", "-qfd")

    @classmethod
    def git(cls, cwd, *args):
        return subprocess.run(["git", "-c", "user.email=test@example.com", "-c", "user.name=test",
                               "-c", "commit.gpgsign=false", *args],
                              cwd=cwd, env=CLEAN_ENV, capture_output=True, text=True, check=True).stdout

    @classmethod
    def commit(cls, repo):
        if not (repo / ".git").exists():
            cls.git(repo, "init", "-q")
        cls.git(repo, "add", "-A")
        cls.git(repo, "commit", "-q", "-m", "Start")

    @classmethod
    def write(cls, name, text):
        path = cls.host / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def tool(self, *args, **env):
        proc = subprocess.run([sys.executable, *args], cwd=self.host, env={**CLEAN_ENV, **env},
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return proc.returncode, proc.stdout + proc.stderr

    def root_seen(self, kit, **env):
        code = "import sys; sys.path.insert(0, sys.argv[1]); import _repo; print(_repo.ROOT)"
        _, output = self.tool("-c", code, str(kit / "tools"), **env)
        return Path(output.strip())

    def test_root_is_the_host(self):
        self.assertEqual(self.host, self.root_seen(self.host / "kit"))

    def test_root_is_the_host_inside_a_git_hook(self):
        self.assertEqual(self.host, self.root_seen(self.host / "kit", GIT_DIR=str(self.host / ".git"),
                                                   GIT_INDEX_FILE=str(self.host / ".git" / "index")))

    def test_root_is_the_kit_itself_when_it_stands_alone(self):
        self.assertEqual(self.origin, self.root_seen(self.origin))

    def test_kit_host_overrides_the_search(self):
        self.assertEqual(self.host / "kit", self.root_seen(self.host / "kit", KIT_HOST=str(self.host / "kit")))

    def test_a_clean_host_passes_every_gate(self):
        code, output = self.tool("kit/tools/lint.py")
        self.assertEqual(0, code, output)
        self.assertIn("PASS kit/tools/verify/comments.py", output)

    def test_checks_host_files_with_the_host_config(self):
        self.write("src/a.py", "x = 1  # see HOST-12\n")
        code, output = self.tool("kit/tools/lint.py", "--gate", "comments")
        self.assertEqual(1, code, output)
        self.assertIn("src/a.py:1: issue reference", output)

    def test_runs_the_hosts_own_gates_and_tests(self):
        self.write("tools/verify/local_rule.py",
                   "import sys\nimport _repo\nsys.exit(_repo.report('local-rule', ['bad'], 'fix it'))\n")
        self.write("tools/verify/local_rule_test.py", "import _repo\n")
        code, output = self.tool("kit/tools/lint.py")
        self.assertEqual(1, code, output)
        self.assertIn("FAIL tools/verify/local_rule.py", output)
        self.assertIn("PASS tools/verify/local_rule_test.py", output)

    def test_docs_may_name_host_and_kit_tasks_only(self):
        self.write("README.md", "`task hello`, `task lint`, `task verify:comments`, `task nope`\n")
        _, output = self.tool("kit/tools/lint.py", "--gate", "doc-links")
        self.assertIn("1 problem(s)", output)
        self.assertIn("no task named nope", output)

    def test_an_unset_step_is_refused_and_a_set_one_runs_in_the_host(self):
        code, output = self.tool("kit/tools/game.py", "test")
        self.assertEqual(1, code)
        self.assertIn('"test" is empty', output)
        self.write("tools/game.json", json.dumps({"test": "git rev-parse --show-toplevel"}))
        code, output = self.tool("kit/tools/game.py", "test")
        self.assertEqual((0, self.host), (code, Path(output.strip())))

    def test_regression_proof_runs_the_tests_of_the_worktree(self):
        run = f'"{sys.executable}" -m unittest discover -p "*_test.py"'
        self.write("tools/game.json", json.dumps({"test": run}))
        self.write("calc.py", "def add(a, b):\n    return a - b\n")
        self.commit(self.host)
        self.write("calc.py", "def add(a, b):\n    return a + b\n")
        self.write("calc_test.py", "import unittest\nimport calc\n\n\nclass Add(unittest.TestCase):\n"
                                   "    def test_adds(self):\n        self.assertEqual(4, calc.add(2, 2))\n")
        self.git(self.host, "add", "-A")
        self.git(self.host, "commit", "-q", "-m", "Fix add\n\nFixes: HOST-1")
        code, output = self.tool("kit/tools/lint.py", "--gate", "regression-proof", VERIFY_BASE="HEAD~1")
        self.git(self.host, "reset", "-q", "--hard", "HEAD~2")
        self.assertEqual(0, code, output)

    def test_the_installed_hook_refuses_a_partial_commit(self):
        self.assertEqual(0, self.tool("kit/tools/setup_hooks.py")[0])
        self.write("src/a.txt", "a")
        self.write("src/b.txt", "b")
        self.git(self.host, "add", "src/a.txt")
        with self.assertRaises(subprocess.CalledProcessError) as refused:
            self.git(self.host, "commit", "-m", "Half")
        self.assertIn("src/b.txt: new file, never added", refused.exception.stdout + refused.exception.stderr)


if __name__ == "__main__":
    unittest.main()
