import unittest

import doc_links

TASKFILE = """version: '3'
vars:
  PY: python
tasks:
  lint:
    cmds: [x]
  'docs:affected':
    cmds: [x]
  verify:*:
    cmds: [x]
  build:*:
    cmds: [x]
includes:
  other: ./other.yml
"""
NAMES = doc_links.task_names(TASKFILE)
FILES = {"AGENTS.md", "docs/guide.md", "tools/lint.py"}


def task_ok(name):
    return doc_links.task_exists(name, NAMES, lambda gate: gate in {"comments", "doc-links"})


def check(md_path, text):
    return doc_links.problems(md_path, text, FILES.__contains__, task_ok)


class TaskNames(unittest.TestCase):
    def test_reads_only_the_tasks_block(self):
        self.assertEqual({"lint", "docs:affected", "verify:*", "build:*"}, NAMES)

    def test_wildcards(self):
        self.assertTrue(task_ok("verify:comments"))
        self.assertTrue(task_ok("build:anything"))
        self.assertFalse(task_ok("verify:missing-gate"))
        self.assertFalse(task_ok("verify:"))


class Refuses(unittest.TestCase):
    def test_unknown_task_inline_and_fenced(self):
        text = "Run `task lnit`.\n```\ntask deploy -- --yes\n```\n"
        self.assertEqual(2, len(check("AGENTS.md", text)))

    def test_broken_and_escaping_links(self):
        text = "[a](docs/missing.md) [b](../../outside.md)\n"
        found = check("docs/guide.md", text)
        self.assertTrue(any("broken link" in f for f in found))
        self.assertTrue(any("outside the repo" in f for f in found))


class Passes(unittest.TestCase):
    def test_valid_references(self):
        text = ("Run `task lint` or `task verify:comments`, see [guide](docs/guide.md#top), "
                "[root](/AGENTS.md), [web](https://example.com), [here](#section).\n"
                "```\n$ task docs:affected\n[not a link](nowhere.md)\n```\n"
                "`task <name>` and `task verify:<name>` are placeholders.\n")
        self.assertEqual([], check("README.md", text))

    def test_relative_to_the_doc(self):
        self.assertEqual([], check("docs/index.md", "[g](guide.md) [l](../tools/lint.py)\n"))


if __name__ == "__main__":
    unittest.main()
