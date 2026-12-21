import unittest

import partial_commit


class Strays(unittest.TestCase):
    def test_refuses_siblings_left_behind(self):
        found = partial_commit.strays(
            staged=["game/net/session.cpp", "Taskfile.yml"],
            unstaged=["game/net/session.h", "Taskfile.yml"],
            untracked=["game/net/session_test.cpp", "tools/new.py"],
        )
        self.assertEqual([
            "Taskfile.yml: edited again after staging",
            "game/net/session.h: modified but not staged",
            "game/net/session_test.cpp: new file, never added",
        ], found)

    def test_ignores_other_directories_and_subdirectories(self):
        found = partial_commit.strays(
            staged=["game/net/session.cpp"],
            unstaged=["game/ui/menu.cpp", "game/net/sub/x.cpp"],
            untracked=["scratch.txt", "game/net/sub/new.cpp"],
        )
        self.assertEqual([], found)

    def test_passes_a_complete_change(self):
        self.assertEqual([], partial_commit.strays(["a/b.py", "a/c.py"], [], []))


if __name__ == "__main__":
    unittest.main()
