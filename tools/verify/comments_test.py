import unittest

import comments

PATTERNS = comments.build_patterns(["PROJ"])


def labels(path: str, line: str) -> list[str]:
    return [p.split(": ")[1] for p in comments.problems_in(path, 1, line, PATTERNS)]


class Refuses(unittest.TestCase):
    def test_shapes(self):
        cases = [
            ("a.py", "x = 1  # see PROJ-12", "issue reference"),
            ("a.cpp", "// https://linear.app/team/issue/ABC-1", "tracker link"),
            ("a.cs", "// phase 2 of the rollout", "plan reference"),
            ("a.py", "# step 2/6: wire the client", "plan reference"),
            ("a.py", "# we now cache the handle", "history"),
            ("a.ts", "// added in this PR", "history"),
            ("a.go", "// as of 2026 the API pages results", "history"),
            ("a.sh", "# 2026-08-03: retry once", "history"),
            ("a.cpp", "// fixes the crash on level load", "history"),
            ("a.py", "# Previously, this read the whole file", "history"),
            ("a.py", "# as requested, return early", "note to a reviewer"),
            ("a.cs", "// Updated by Claude to use the pool", "note to a reviewer"),
            ("a.py", "# ==========", "banner"),
            ("a.cpp", "// ---- Helpers ----", "banner"),
            ("a.cpp", "    // Spawn(Actor, Location);", "commented-out code"),
            ("a.cs", "// if (ready) {", "commented-out code"),
            ("a.py", "# import os", "commented-out code"),
            ("a.py", "# def old_handler(event):", "commented-out code"),
            ("a.lua", "-- see PROJ-7", "issue reference"),
            ("a.cpp", " * Tracked in PROJ-99.", "issue reference"),
        ]
        for path, line, expected in cases:
            with self.subTest(line=line):
                self.assertIn(expected, labels(path, line))


class Passes(unittest.TestCase):
    def test_shapes(self):
        cases = [
            ("a.py", "# Retry once: the vendor API drops the first request after idle."),
            ("a.cpp", "// Must not block: called on the audio thread."),
            ("a.py", "encoding = 'UTF-8'  # what the server expects"),
            ("a.py", "# step 1: hash the key"),
            ("a.py", "url = 'https://example.com/path'"),
            ("a.py", "#!/usr/bin/env python3"),
            ("a.cpp", "#include <vector>"),
            ("a.cpp", "// See the setup section (README)"),
            ("a.cpp", "    * Returns the slot index; -1 when full."),
            ("a.cpp", "*ptr = 5;"),
            ("a.cs", "agent.MoveTo(cover); // the agent walks to cover"),
            ("a.yml", "color: '#fff'"),
            ("a.py", "# -*- coding: utf-8 -*-"),
            ("a.py", "# Returns the handle that used to be cached by the loader."),
            ("a.md", "# PROJ-1 in a heading is not a code comment"),
            ("a.py", "# from the start of the match"),
            ("a.sh", 'count=${#items[@]}'),
        ]
        for path, line in cases:
            with self.subTest(line=line):
                self.assertEqual([], labels(path, line))

    def test_no_issue_pattern_without_prefixes(self):
        self.assertEqual([], comments.problems_in("a.py", 1, "# PROJ-12", comments.build_patterns([])))


if __name__ == "__main__":
    unittest.main()
