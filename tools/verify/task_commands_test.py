import unittest

import task_commands

FILES = {"tools/lint.py", "tools/game.py"}


def taskfile(*cmds: str) -> str:
    return "version: '3'\ntasks:\n  t:\n    desc: x\n    cmds:\n" + "".join(f"      {c}\n" for c in cmds)


class Problems(unittest.TestCase):
    def test_passes_python_scripts_and_tasks(self):
        text = taskfile("- '{{.PY}} tools/lint.py --phase presubmit'", "- task: lint",
                        "- task: build", "  vars: {X: 1}", "- task --list")
        self.assertEqual([], task_commands.problems(text, FILES))

    def test_refuses_shell_one_liners(self):
        text = taskfile("- git config core.hooksPath tools/git-hooks", "- 'echo hi >&2; exit 1'")
        self.assertEqual(2, len(task_commands.problems(text, FILES)))

    def test_refuses_a_multi_line_script(self):
        text = taskfile("- |", "  set -e", "  make all")
        found = task_commands.problems(text, FILES)
        self.assertIn("multi-line shell script", found[0])
        self.assertEqual(3, len(found))

    def test_refuses_a_script_that_does_not_exist(self):
        found = task_commands.problems(taskfile("- '{{.PY}} tools/gone.py'"), FILES)
        self.assertIn("tools/gone.py does not exist", found[0])

    def test_refuses_python_outside_tools(self):
        self.assertEqual(1, len(task_commands.problems(taskfile("- '{{.PY}} -c \"import os\"'"), FILES)))

    def test_refuses_a_flow_list(self):
        self.assertEqual(1, len(task_commands.problems("tasks:\n  t:\n    cmds: [make]\n", FILES)))

    def test_ignores_keys_after_the_block(self):
        text = taskfile("- task: lint") + "    silent: true\n  u:\n    desc: y\n"
        self.assertEqual([], task_commands.problems(text, FILES))


if __name__ == "__main__":
    unittest.main()
