import unittest

import game


class CommandFor(unittest.TestCase):
    def test_returns_the_configured_command(self):
        self.assertEqual("ctest --output-on-failure", game.command_for("test", {"test": " ctest --output-on-failure "}))

    def test_refuses_an_empty_command_and_says_what_it_must_do(self):
        with self.assertRaises(ValueError) as ctx:
            game.command_for("e2e", {"e2e": ""})
        self.assertIn("headless match", str(ctx.exception))

    def test_refuses_an_unknown_step(self):
        with self.assertRaises(ValueError):
            game.command_for("deploy", {"deploy": "rm -rf /"})

    def test_every_step_is_in_the_shipped_config(self):
        import json
        self.assertEqual(set(game.STEPS), set(json.loads(game.CONFIG.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    unittest.main()
