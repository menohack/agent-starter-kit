import unittest

from _shell import ParseError, parse


def argvs(text, powershell=False):
    return [c.argv for c in parse(text, powershell)]


class Bash(unittest.TestCase):
    def test_operators_split_commands_and_quotes_do_not(self):
        self.assertEqual([["a", "1"], ["b"], ["c"], ["d", "x; y && z"]], argvs("a 1 && b | c; d 'x; y && z'"))

    def test_a_double_quoted_script_keeps_its_escapes_for_the_inner_shell(self):
        self.assertEqual([["sh", "-c", 'echo "hi" $X']], argvs(r'sh -c "echo \"hi\" \$X"'))

    def test_known_variables_are_filled_in_and_others_stay(self):
        self.assertEqual([["G=golang:1"], ["docker", "pull", "golang:1", "$OTHER"]],
                         argvs('G=golang:1\ndocker pull "$G" $OTHER'))

    def test_a_substitution_is_a_command_of_its_own(self):
        found = parse('echo "$(date -u | cut -c1)" `id`')[0]
        self.assertEqual([["date", "-u"], ["cut", "-c1"], ["id"]], [c.argv for c in found.nested])

    def test_a_heredoc_is_input_and_not_commands(self):
        found = parse("cat > p.sh <<'EOF'\napt install x\nEOF\necho done")
        self.assertEqual([["cat"], ["echo", "done"]], [c.argv for c in found])
        self.assertEqual((["p.sh"], "apt install x\n"), (found[0].writes, found[0].stdin))

    def test_redirections_are_not_arguments(self):
        found = parse("curl -s x 2>/dev/null >out.txt 2>&1")[0]
        self.assertEqual((["curl", "-s", "x"], ["/dev/null", "out.txt"]), (found.argv, found.writes))

    def test_a_pipe_links_both_ends(self):
        found = parse("a x | tar x")
        self.assertIs(found[1], found[0].pipe)

    def test_comments_and_line_continuations(self):
        self.assertEqual([["a", "b"], ["c"]], argvs("a \\\n b # x; y\nc"))

    def test_an_unclosed_quote_is_refused(self):
        with self.assertRaises(ParseError):
            parse("echo 'x")


class PowerShell(unittest.TestCase):
    def test_a_backslash_is_an_ordinary_character(self):
        self.assertEqual([["C:\\x\\a.exe", "b"], ["c"]], argvs('"C:\\x\\a.exe" b; c', True))

    def test_blocks_hold_commands(self):
        self.assertEqual([["if"], ["$?"], ["winget", "install", "x"]], argvs("if ($?) { winget install x }", True))

    def test_a_here_string_is_one_word(self):
        self.assertEqual([["git", "commit", "-m", "pip install x"]], argvs("git commit -m @'\npip install x\n'@", True))


if __name__ == "__main__":
    unittest.main()
