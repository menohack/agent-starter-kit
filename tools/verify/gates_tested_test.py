import unittest

import gates_tested


class Untested(unittest.TestCase):
    def test_refuses_a_gate_without_a_test(self):
        files = ["tools/verify/a.py", "tools/verify/a_test.py", "tools/verify/b.py"]
        self.assertEqual(["tools/verify/b.py: no b_test.py"], gates_tested.untested(files))

    def test_covers_the_phase_folders(self):
        files = ["tools/verify/presubmit/slow.py", "tools/verify/after-tests/cov.py",
                 "tools/verify/after-tests/cov_test.py"]
        self.assertEqual(["tools/verify/presubmit/slow.py: no slow_test.py"], gates_tested.untested(files))

    def test_ignores_helpers_config_and_other_folders(self):
        files = ["tools/verify/_helpers.py", "tools/verify/gates.json", "tools/verify/fixtures/x.py",
                 "tools/lint.py", "tools/verify/a.py", "tools/verify/a_test.py"]
        self.assertEqual([], gates_tested.untested(files))


if __name__ == "__main__":
    unittest.main()
