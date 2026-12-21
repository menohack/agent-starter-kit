import unittest

import diff_coverage

COBERTURA = """<?xml version="1.0" ?>
<coverage><packages><package><classes>
  <class filename="game/combat.py"><lines>
    <line number="1" hits="4"/><line number="2" hits="0"/><line number="3" hits="1"/>
  </lines></class>
  <class filename="Source\\Game\\Inventory.cpp"><lines>
    <line number="10" hits="0"/><line number="11" hits="0"/><line number="12" hits="2"/>
  </lines></class>
</classes></package></packages></coverage>"""

LCOV = """TN:
SF:/home/ci/repo/game/combat.py
DA:1,4
DA:2,0
DA:3,1
end_of_record
"""


class Parse(unittest.TestCase):
    def test_cobertura(self):
        report = diff_coverage.parse(COBERTURA)
        self.assertEqual({1: 4, 2: 0, 3: 1}, report["game/combat.py"])
        self.assertIn("Source/Game/Inventory.cpp", report)

    def test_lcov(self):
        self.assertEqual({1: 4, 2: 0, 3: 1}, diff_coverage.parse(LCOV)["/home/ci/repo/game/combat.py"])

    def test_paths_match_by_suffix_either_way(self):
        report = diff_coverage.parse(LCOV)
        self.assertIsNotNone(diff_coverage.find(report, "game/combat.py"))
        self.assertIsNone(diff_coverage.find(report, "ame/combat.py"))
        self.assertIsNotNone(diff_coverage.find({"Game/Inventory.cpp": {}}, "Source/Game/Inventory.cpp"))


class Evaluate(unittest.TestCase):
    report = diff_coverage.parse(COBERTURA)

    def test_passes_at_threshold(self):
        problems, covered, measurable = diff_coverage.evaluate({"game/combat.py": {1, 3}}, self.report, 80)
        self.assertEqual(([], 2, 2), (problems, covered, measurable))

    def test_lines_the_report_does_not_list_are_not_measurable(self):
        problems, _, measurable = diff_coverage.evaluate({"game/combat.py": {1, 50, 51}}, self.report, 80)
        self.assertEqual(([], 1), (problems, measurable))

    def test_refuses_below_threshold_and_names_the_lines(self):
        added = {"game/combat.py": {1, 2}, "Source/Game/Inventory.cpp": {10, 11, 12}}
        problems, covered, measurable = diff_coverage.evaluate(added, self.report, 80)
        self.assertEqual((2, 5), (covered, measurable))
        self.assertIn("2 of 5 changed lines covered (40%), minimum 80%", problems)
        self.assertIn("Source/Game/Inventory.cpp: uncovered lines 10-11", problems)

    def test_refuses_a_changed_file_with_no_coverage_data(self):
        problems, _, _ = diff_coverage.evaluate({"game/new_system.py": {1}}, self.report, 0)
        self.assertEqual(1, len(problems))
        self.assertIn("no data", problems[0])

    def test_ranges(self):
        self.assertEqual("1-3, 7, 9-10", diff_coverage.ranges([9, 1, 2, 3, 7, 10]))


if __name__ == "__main__":
    unittest.main()
