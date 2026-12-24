"""Split a Bash or PowerShell command line into the commands it runs, for hooks that judge a command before it runs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_ASSIGN = re.compile(r"([A-Za-z_]\w*)=(.*)", re.S)
_VARIABLE = re.compile(r"\$(?:env:)?(\w+)|\$\{(\w+)\}")
_HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([\w.]+))")


class ParseError(Exception):
    pass


@dataclass
class Command:
    argv: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    reads: list[str] = field(default_factory=list)
    stdin: str | None = None
    nested: list["Command"] = field(default_factory=list)
    pipe: "Command | None" = None


class _Parser:
    def __init__(self, text: str, powershell: bool, variables: dict[str, str]):
        self.text, self.powershell, self.variables = text.replace("\r\n", "\n"), powershell, variables
        self.escape = "`" if powershell else "\\"
        self.at = 0
        self.done: list[Command] = []
        self.command = Command()
        self.word: str | None = None
        self.redirect: str | None = None
        self.heredocs: list[tuple[Command, str, bool]] = []
        self.piped_from: Command | None = None

    def add(self, text: str) -> None:
        self.word = (self.word or "") + text

    def end_word(self) -> None:
        if self.word is None:
            return
        word, self.word = self.word, None
        kind, self.redirect = self.redirect, None
        if kind == ">":
            self.command.writes.append(word)
        elif kind == "<":
            self.command.reads.append(word)
        elif kind == "<<<":
            self.command.stdin = word
        else:
            self.command.argv.append(word)

    def end_command(self, pipe: bool = False) -> None:
        self.end_word()
        self.redirect = None
        command = self.command
        if command.argv or command.writes or command.nested:
            self.done.append(command)
            if self.piped_from is not None:
                self.piped_from.pipe = command
            words = command.argv[1:] if command.argv[:1] == ["export"] else command.argv
            assigned = [_ASSIGN.fullmatch(w) for w in words]
            if words and all(assigned):
                self.variables.update({m.group(1): m.group(2) for m in assigned if m})
            self.piped_from = command if pipe else None
            self.command = Command()

    def nest(self, inner: str) -> None:
        self.command.nested += parse(inner, self.powershell, self.variables)

    def closing(self, start: int) -> int:
        """The index of the ')' that closes a group whose content starts at start."""
        depth, i, quote = 1, start, ""
        while i < len(self.text):
            c = self.text[i]
            if c == self.escape and quote != "'":
                i += 2
                continue
            if quote:
                quote = "" if c == quote else quote
            elif c in "'\"":
                quote = c
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        raise ParseError("unclosed parenthesis")

    def substitution(self) -> bool:
        """Consume $(...), `...` or a variable at the cursor."""
        text, i = self.text, self.at
        if text.startswith("$(", i):
            end = self.closing(i + 2)
            self.nest(text[i + 2:end])
            self.add(text[i:end + 1])
            self.at = end + 1
            return True
        if text[i] == "`" and not self.powershell:
            end = text.find("`", i + 1)
            if end < 0:
                raise ParseError("unclosed backtick")
            self.nest(text[i + 1:end])
            self.add(f"$({text[i + 1:end]})")
            self.at = end + 1
            return True
        match = _VARIABLE.match(text, i)
        if match:
            self.add(self.variables.get(match.group(1) or match.group(2), match.group(0)))
            self.at = match.end()
            return True
        if text.startswith("${", i):
            end = text.find("}", i)
            if end < 0:
                raise ParseError("unclosed ${")
            self.add(text[i:end + 1])
            self.at = end + 1
            return True
        return False

    def single_quoted(self) -> None:
        end = self.text.find("'", self.at + 1)
        while self.powershell and end > 0 and self.text[end:end + 2] == "''":
            end = self.text.find("'", end + 2)
        if end < 0:
            raise ParseError("unclosed '")
        self.add(self.text[self.at + 1:end])
        self.at = end + 1

    def double_quoted(self) -> None:
        self.add("")
        self.at += 1
        while self.at < len(self.text):
            c = self.text[self.at]
            if c == '"':
                self.at += 1
                return
            if c == self.escape and self.at + 1 < len(self.text):
                following = self.text[self.at + 1]
                if following != "\n":
                    self.add(following if self.powershell or following in '$`"\\' else c + following)
                self.at += 2
            elif not (c in "$`" and self.substitution()):
                self.add(c)
                self.at += 1
        raise ParseError('unclosed "')

    def newline(self) -> None:
        self.end_command()
        self.at += 1
        pending, self.heredocs = self.heredocs, []
        for command, mark, tabs in pending:
            body = []
            while self.at < len(self.text):
                end = self.text.find("\n", self.at)
                end = len(self.text) if end < 0 else end
                line = self.text[self.at:end]
                self.at = end + 1
                if (line.lstrip("\t") if tabs else line) == mark:
                    break
                body.append(line)
            command.stdin = "\n".join(body) + "\n"

    def redirection(self) -> bool:
        text, i = self.text, self.at
        if not self.powershell and text.startswith("<<", i) and not text.startswith("<<<", i):
            match = _HEREDOC.match(text, i)
            if match:
                self.end_word()
                self.heredocs.append((self.command, match.group(2) or match.group(3) or match.group(4), bool(match.group(1))))
                self.at = match.end()
                return True
        match = re.compile(r"&>>?|[<>]\(|<<<|>>|>\||[<>]").match(text, i)
        if not match:
            return False
        if match.group().endswith("("):
            end = self.closing(match.end())
            self.nest(text[match.end():end])
            self.add(text[i:end + 1])
            self.at = end + 1
            return True
        if self.word is not None and (self.word.isdigit() or self.word == "*"):
            self.word = None
        self.end_word()
        self.at = match.end()
        duplicate = re.compile(r"&[\d-]+").match(text, self.at)
        if duplicate:
            self.at = duplicate.end()
        else:
            self.redirect = "<<<" if match.group() == "<<<" else "<" if match.group() == "<" else ">"
        return True

    def here_string(self) -> bool:
        match = re.compile(r"@(['\"])[ \t]*\n(.*?)\n\1@", re.S).match(self.text, self.at) if self.powershell else None
        if match:
            self.add(match.group(2))
            self.at = match.end()
        return match is not None

    def run(self) -> list[Command]:
        text = self.text
        while self.at < len(text):
            c = text[self.at]
            if c == self.escape and self.at + 1 < len(text):
                if text[self.at + 1] != "\n":
                    self.add(text[self.at + 1])
                self.at += 2
            elif c == "@" and self.word is None and self.here_string():
                continue
            elif c == "'":
                self.single_quoted()
            elif c == '"':
                self.double_quoted()
            elif c in "$`" and self.substitution():
                continue
            elif c == "\n":
                self.newline()
            elif c in " \t":
                self.end_word()
                self.at += 1
            elif c == "#" and self.word is None:
                end = text.find("\n", self.at)
                self.at = len(text) if end < 0 else end
            elif (c in "<>" or text.startswith("&>", self.at)) and self.redirection():
                continue
            elif c in ";&()|" or (self.powershell and c in "{}"):
                pipe = c == "|" and not text.startswith("||", self.at)
                self.end_command(pipe)
                self.at += 2 if text[self.at:self.at + 2] in ("&&", "||", "|&", ";;") else 1
            else:
                self.add(c)
                self.at += 1
        self.end_command()
        return self.done


def parse(text: str, powershell: bool = False, variables: dict[str, str] | None = None) -> list[Command]:
    """Every simple command in the text, in order. Variables assigned in it are filled in; others stay as written."""
    return _Parser(text, powershell, {} if variables is None else variables).run()
