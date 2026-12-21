import unittest

import shell

LAUNCHER = """#!/bin/sh
# Git runs hooks through sh, so this one hands off to Python.
set -eu
PY=$(command -v python3 || command -v python)
exec "$PY" "$(git rev-parse --show-toplevel)/tools/hooks/partial_commit.py"
"""


class ShellFiles(unittest.TestCase):
    def test_finds_scripts_and_extensionless_git_hooks(self):
        files = ["a.sh", "b/c.bash", "tools/git-hooks/pre-commit", "d.py", "e.shader", "tools/hooks/stop_gate.py"]
        self.assertEqual(["a.sh", "b/c.bash", "tools/git-hooks/pre-commit"], shell.shell_files(files, []))

    def test_skips_exempt_paths(self):
        self.assertEqual(["a.sh"], shell.shell_files(["a.sh", "third_party/x/build.sh"], ["third_party/*"]))

    def test_none(self):
        self.assertEqual([], shell.shell_files(["a.py", "README.md"], []))


class TooLong(unittest.TestCase):
    def test_passes_a_launcher(self):
        self.assertEqual([], shell.too_long({"tools/git-hooks/pre-commit": LAUNCHER}))

    def test_refuses_a_script_with_logic(self):
        script = "#!/bin/bash\nset -euo pipefail\n" + "".join(f"step{i}\n" for i in range(6))
        found = shell.too_long({"tools/deploy.sh": script})
        self.assertEqual(["tools/deploy.sh: 7 lines of shell; the limit is 5"], found)

    def test_does_not_count_comments_or_blank_lines(self):
        self.assertEqual(3, shell.code_lines("#!/bin/sh\n\n# why\na\nb\n  # indented\nc\n"))


if __name__ == "__main__":
    unittest.main()
