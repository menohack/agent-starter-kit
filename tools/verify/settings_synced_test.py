import copy
import unittest

import settings_synced

KIT = {"permissions": {"deny": ["Read(./.env)"], "ask": ["Bash(npx:*)"]},
       "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
           {"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/tools/hooks/ask_first.py"', "onFailure": "block", "timeout": 60}]}]}}


def host(**changes):
    settings = copy.deepcopy(KIT)
    settings["hooks"]["PreToolUse"][0]["hooks"][0].update(
        {"command": 'python3 "$CLAUDE_PROJECT_DIR/kit/tools/hooks/ask_first.py"', **changes})
    return settings


class Problems(unittest.TestCase):
    def test_a_copy_that_points_into_the_kit_passes(self):
        self.assertEqual([], settings_synced.problems(KIT, host(), []))

    def test_rules_of_the_hosts_own_are_fine(self):
        mine = host()
        mine["permissions"]["ask"].append("Bash(terraform apply:*)")
        self.assertEqual([], settings_synced.problems(KIT, mine, []))

    def test_empty_settings_lack_everything(self):
        self.assertEqual(3, len(settings_synced.problems(KIT, {}, [])))

    def test_a_hook_that_no_longer_blocks_when_it_breaks_is_refused(self):
        self.assertIn("differs", settings_synced.problems(KIT, host(onFailure=None), [])[0])

    def test_a_narrower_matcher_is_refused(self):
        mine = host()
        mine["hooks"]["PreToolUse"][0]["matcher"] = "PowerShell"
        self.assertEqual(1, len(settings_synced.problems(KIT, mine, [])))

    def test_a_named_exception_passes(self):
        mine = {"permissions": KIT["permissions"]}
        self.assertEqual([], settings_synced.problems(KIT, mine, ["ask_first"]))


if __name__ == "__main__":
    unittest.main()
