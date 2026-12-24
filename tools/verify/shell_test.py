import unittest

import shell


class IsShell(unittest.TestCase):
    def test_refuses_shell_by_extension(self):
        self.assertTrue(shell.is_shell("a.sh", "echo hi\n"))
        self.assertTrue(shell.is_shell("b/c.bash", ""))

    def test_refuses_a_shell_shebang_without_an_extension(self):
        for shebang in ("#!/bin/sh", "#!/bin/bash -e", "#!/usr/bin/env bash", "#! /bin/zsh"):
            self.assertTrue(shell.is_shell("tools/git-hooks/pre-commit", shebang + "\nexec true\n"), shebang)

    def test_passes_a_python_hook(self):
        self.assertFalse(shell.is_shell("tools/git-hooks/pre-commit", "#!/usr/bin/env python3\nimport runpy\n"))

    def test_passes_files_that_only_mention_shell(self):
        self.assertFalse(shell.is_shell("e.shader", ""))
        self.assertFalse(shell.is_shell("README.md", "Never write `#!/bin/sh`.\n"))


if __name__ == "__main__":
    unittest.main()
