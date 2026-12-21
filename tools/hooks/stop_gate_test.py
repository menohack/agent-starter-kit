import unittest

import stop_gate


class Decide(unittest.TestCase):
    def test_clean_tree_skips(self):
        self.assertEqual("skip", stop_gate.decide(None, {}, False))

    def test_tree_that_already_passed_skips(self):
        self.assertEqual("skip", stop_gate.decide("abc", {"passed": "abc"}, True))

    def test_changed_tree_runs(self):
        self.assertEqual("run", stop_gate.decide("new", {"passed": "old"}, False))

    def test_new_turn_runs_even_after_earlier_blocks(self):
        self.assertEqual("run", stop_gate.decide("new", {"consecutive": stop_gate.MAX_BLOCKS}, False))

    def test_gives_up_after_max_consecutive_blocks(self):
        state = {"consecutive": stop_gate.MAX_BLOCKS}
        self.assertEqual("give_up", stop_gate.decide("new", state, True))


class AfterFailure(unittest.TestCase):
    def test_counts_blocks_within_a_turn(self):
        state = {"passed": "p", "consecutive": 1}
        self.assertEqual({"passed": "p", "consecutive": 2}, stop_gate.after_failure(state, True))

    def test_new_turn_restarts_the_count(self):
        state = {"passed": "p", "consecutive": 3}
        self.assertEqual({"passed": "p", "consecutive": 1}, stop_gate.after_failure(state, False))

    def test_block_loop_ends(self):
        state, active = {}, False
        for _ in range(stop_gate.MAX_BLOCKS):
            self.assertEqual("run", stop_gate.decide("fp", state, active))
            state, active = stop_gate.after_failure(state, active), True
        self.assertEqual("give_up", stop_gate.decide("fp", state, active))


if __name__ == "__main__":
    unittest.main()
