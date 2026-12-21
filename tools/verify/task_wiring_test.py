import unittest

import task_wiring

FILES = [
    "tools/lint.py", "tools/detach.py", "tools/_repo.py", "tools/detach_test.py",
    "tools/verify/comments.py", "tools/hooks/stop_gate.py", "tools/old/oneoff.sh",
    "tools/build/package.ps1", "tools/verify/gates.json", "src/main.py",
]


class Scripts(unittest.TestCase):
    def test_selects_runnable_scripts_only(self):
        self.assertEqual(
            ["tools/build/package.ps1", "tools/detach.py", "tools/hooks/stop_gate.py", "tools/lint.py",
             "tools/old/oneoff.sh"],
            task_wiring.scripts(FILES))


class Unwired(unittest.TestCase):
    def test_refuses_a_loose_script(self):
        refs = "tools/lint.py tools/detach.py tools/hooks/stop_gate.py tools/build/package.ps1"
        self.assertEqual(["tools/old/oneoff.sh: not run by any task, Claude hook or git hook"],
                         task_wiring.unwired(task_wiring.scripts(FILES), refs))

    def test_passes_when_everything_is_wired(self):
        refs = "tools/lint.py tools/detach.py tools/hooks/stop_gate.py tools/build/package.ps1 tools/old/oneoff.sh"
        self.assertEqual([], task_wiring.unwired(task_wiring.scripts(FILES), refs))


if __name__ == "__main__":
    unittest.main()
