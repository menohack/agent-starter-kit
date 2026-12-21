import unittest

import doc_budget

BUDGETS = [["AGENTS.md", 150], ["*/AGENTS.md", 200], [".claude/rules/*.md", 60], ["*.md", 400]]


class Budget(unittest.TestCase):
    def test_first_match_wins(self):
        self.assertEqual(150, doc_budget.budget_for("AGENTS.md", BUDGETS))
        self.assertEqual(200, doc_budget.budget_for("game/AGENTS.md", BUDGETS))
        self.assertEqual(200, doc_budget.budget_for("game/net/AGENTS.md", BUDGETS))
        self.assertEqual(60, doc_budget.budget_for(".claude/rules/tests.md", BUDGETS))
        self.assertEqual(400, doc_budget.budget_for("docs/deep/page.md", BUDGETS))

    def test_unmatched_file_has_no_budget(self):
        self.assertIsNone(doc_budget.budget_for("notes.txt", BUDGETS))

    def test_refuses_over_budget(self):
        problems = doc_budget.over_budget({"AGENTS.md": 151, "game/AGENTS.md": 151}, BUDGETS)
        self.assertEqual(["AGENTS.md: 151 lines, budget 150"], problems)

    def test_passes_at_budget(self):
        self.assertEqual([], doc_budget.over_budget({"AGENTS.md": 150, "README.md": 400}, BUDGETS))


if __name__ == "__main__":
    unittest.main()
