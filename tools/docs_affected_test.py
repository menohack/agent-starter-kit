import unittest

import docs_affected


class Affected(unittest.TestCase):
    def test_matches_full_paths_and_distinctive_names(self):
        docs = {
            "docs/net.md": "The session lives in `game/net/session.cpp`.",
            "docs/tools.md": "`detach.py` runs long commands.",
            "docs/other.md": "Nothing relevant.",
            "AGENTS.md": "See the README.md next to the code.",
        }
        changed = ["game/net/session.cpp", "tools/detach.py", "game/ui/README.md"]
        self.assertEqual({"docs/net.md": ["game/net/session.cpp"], "docs/tools.md": ["tools/detach.py"]},
                         docs_affected.affected(changed, docs))

    def test_a_changed_doc_does_not_list_itself(self):
        self.assertEqual({}, docs_affected.affected(["docs/a.md"], {"docs/a.md": "docs/a.md"}))


if __name__ == "__main__":
    unittest.main()
