"""Claude Code PreToolUse hook: make a person approve a command that brings in software this repository's authors did not
write, whatever the tool, or that switches off a check. Every such download is a way in for a supply chain attack.

It reads the command the way the shell would, through wsl.exe, sh -c, docker run and scripts the command names, so text
that only mentions an install (a commit message, a grep) passes. Building or starting containers passes while the files
that decide what gets downloaded are the ones already merged; once this branch changes one, it asks. A program it
does not know asks when it is given a URL or a word such as install, add or pull.

What it cannot see: a download made inside a program or a script in another language, or by an unknown program that is
given neither.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _shell import Command, ParseError, parse  # noqa: E402

RECIPES = ["Dockerfile*", "*.Dockerfile", "Containerfile*", "docker-compose*.y*ml", "compose*.y*ml", "docker-bake.*",
           "go.mod", "go.sum", "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
           "requirements*.txt", "pyproject.toml", "uv.lock", "Gemfile*", "*.csproj", "packages.lock.json", "vcpkg.json"]
BASES = ["origin/HEAD", "origin/master", "origin/main"]
MAX_DEPTH = 8

# Program -> the first arguments that install or download. An empty set means every use does.
INSTALLS: dict[str, set[str]] = {
    **{p: {"install", "add", "upgrade", "update", "download", "source", "build-dep", "dist-upgrade", "full-upgrade",
           "reinstall", "tap", "bundle"}
       for p in ("apt", "apt-get", "apk", "dnf", "yum", "brew", "winget", "choco", "scoop", "snap", "zypper", "gem", "conda")},
    "pip": {"install", "download", "wheel"}, "pip3": {"install", "download", "wheel"},
    "pipx": {"install", "run", "inject", "upgrade"}, "uv": {"add", "sync", "pip", "tool", "python", "lock"},
    "npm": {"install", "i", "add", "ci", "update", "exec", "create", "init"},
    "pnpm": {"install", "i", "add", "update", "dlx", "create"}, "yarn": {"install", "add", "dlx", "create", "up"},
    "bun": {"install", "i", "add", "x", "create"}, "npx": set(), "uvx": set(), "bunx": set(),
    "cargo": {"add", "install", "fetch", "update", "vendor", "binstall"}, "go": {"get", "install"},
    "rustup": {"install", "update", "component", "target", "toolchain"},
    "vcpkg": {"install"}, "playwright": {"install"}, "install-module": set(), "install-package": set(), "install-script": set(),
    "bundle": {"install", "update", "add"}, "start-bitstransfer": set(), "aria2c": set(),
}
# These download only what the lock files name, so they follow the same rule as a container build.
# What an unknown program is probably fetching with, and the programs that use these words or URLs for something else.
FETCH_WORDS = {"install", "add", "get", "pull", "download", "fetch", "clone", "upgrade", "sync", "restore", "update", "i"}
HARMLESS = {"git", "gh", "echo", "printf", "test", "[", "[[", "for", "case", "task", "make", "cmake", "ls", "mkdir", "rm", "cp", "mv",
            "touch", "chmod", "ln", "find", "diff", "ps", "kill", "ping", "psql", "redis-cli", "mongosh", "systemctl", "service",
            "write-output", "write-host", "npm", "pnpm", "yarn", "bun", "docker", "dotnet", "go", "cargo", "node", "sleep", "tee"}
_INLINE_FETCH = re.compile(r"urlretrieve|DownloadFile|['\"]pip3?['\"],\s*['\"]install|['\"]docker['\"],\s*['\"]pull")
LOCKED_BUILDS = {"cargo": {"build", "run", "test", "check", "clippy", "doc", "bench"},
                 "go": {"build", "run", "test", "vet", "generate"}, "dotnet": {"build", "run", "test", "restore", "publish"}}
SHELLS = {"sh", "bash", "zsh", "dash", "ash", "ksh"}
POWERSHELLS = {"powershell", "pwsh"}
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "time", "command", "exec", "nohup", "builtin", "&"}
READERS = {"grep", "egrep", "rg", "sed", "awk", "head", "tail", "cut", "sort", "uniq", "wc", "tr", "cat", "less", "jq", "python",
           "python3", "column", "sha256sum", "select-string", "convertfrom-json", "select-object", "findstr"}
VALUED = {
    "docker": {"-c", "--context", "-H", "--host", "-l", "--log-level", "--config"},
    "compose": {"-f", "--file", "-p", "--project-name", "--profile", "--env-file", "--project-directory", "--parallel",
                "--ansi", "--progress"},
    "exec": {"-e", "--env", "--env-file", "-u", "--user", "-w", "--workdir", "--detach-keys", "--index"},
    "compose run": {"-e", "--env", "-u", "--user", "-w", "--workdir", "--name", "--entrypoint", "-l", "--label", "-p", "--publish",
                    "-v", "--volume", "--pull", "--cap-add", "--cap-drop"},
    "build": {"-t", "--tag", "-f", "--file", "--build-arg", "--target", "--platform", "-o", "--output", "--cache-from", "--cache-to",
              "--secret", "--ssh", "--progress", "--network", "--label", "--iidfile", "--metadata-file", "--builder",
              "--build-context", "--shm-size", "--add-host", "-m", "--memory"},
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "xargs": {"-n", "-P", "-I", "-L", "-d", "-a", "-s", "-E"},
    "env": {"-u", "-C", "-S"}, "sudo": {"-u", "-g", "-h", "-p", "-C"}, "nice": {"-n"}, "stdbuf": {"-i", "-o", "-e"},
    "ssh": {"-p", "-i", "-l", "-o", "-F", "-J", "-L", "-R", "-D"},
}
RUN_SWITCHES = {"-d", "-i", "-t", "-it", "-ti", "-dit", "-P", "--rm", "--init", "--detach", "--interactive", "--tty", "--privileged",
                "--read-only", "--publish-all", "--quiet", "-q", "--no-healthcheck", "--oom-kill-disable", "--sig-proxy", "--help"}
_LOCAL_URL = re.compile(r"(https?://)?(localhost|127\.0\.0\.1|\[::1\])([:/]|$)", re.I)
_CURL_VALUED = "ACDEFHKPQTUXYbcdehmoruwxyz"
_SUSPECT = re.compile(r"\b(docker|podman)(-compose)?\b.*\b(pull|run|build|up|create)\b|\b(install|npx|uvx|curl|wget)\b"
                      r"|\bgo (get|mod)\b|\bcargo (add|fetch|update)\b|\bgit clone\b|--no-verify|\bALLOW_\w+=1", re.S)


@dataclass
class Context:
    """What the judgement needs from the machine, so tests can supply it."""
    where: str | None
    have_image: Callable[[str], bool | None]
    recipe: Callable[[str], str | None]
    read_file: Callable[[str], str | None]
    tags: set[str] = field(default_factory=set)
    written: dict[str, str] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)

    def ask(self, reason: str) -> None:
        if reason not in self.reasons:
            self.reasons.append(reason)


def host_path(path: str, windows: bool = os.name == "nt") -> str:
    """A path as this process opens it: /mnt/c/x and /c/x are C:/x on Windows."""
    match = re.match(r"/(?:mnt/)?([a-zA-Z])(/.*|$)", path) if windows else None
    return f"{match.group(1).upper()}:{match.group(2) or '/'}" if match else path


def join(where: str | None, path: str) -> str | None:
    if "$" in path:
        return None
    path = host_path(path)
    if os.path.isabs(path) or re.match(r"[A-Za-z]:[/\\]", path):
        return path
    return None if where is None else os.path.join(where, os.path.expanduser(path))


def program(word: str) -> str:
    name = PurePosixPath(word.replace("\\", "/")).name.lower()
    return re.sub(r"\.(exe|cmd|bat|ps1)$", "", name)


def positionals(args: list[str], valued: set[str]) -> int:
    """The index of the first argument that is neither an option nor an option's value."""
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        if args[i] == "--":
            return i + 1
        i += 2 if args[i] in valued else 1
    return i


def option(args: list[str], *names: str) -> list[str]:
    found = []
    for i, arg in enumerate(args):
        for name in names:
            if arg == name and i + 1 < len(args):
                found.append(args[i + 1])
            elif name.startswith("--") and arg.startswith(name + "="):
                found.append(arg[len(name) + 1:])
    return found


def curl_saves(args: list[str]) -> bool:
    outputs, i = [], 0
    while i < len(args):
        arg = args[i]
        if arg in ("--output", "--output-dir") or arg.startswith("--output="):
            outputs.append(arg.split("=", 1)[1] if "=" in arg else "".join(args[i + 1:i + 2]))
            i += 0 if "=" in arg else 1
        elif arg.startswith("--remote-name"):
            return True
        elif re.match(r"-[A-Za-z]", arg):
            for j, letter in enumerate(arg[1:], 2):
                if letter == "O":
                    return True
                if letter in _CURL_VALUED:
                    value = arg[j:] or "".join(args[i + 1:i + 2])
                    i += 0 if arg[j:] else 1
                    if letter == "o":
                        outputs.append(value)
                    break
        i += 1
    return any(o not in ("-", "/dev/null", "NUL") for o in outputs)


def judge_fetch(name: str, args: list[str], command: Command, ctx: Context) -> None:
    urls = [a for a in args if re.match(r"https?://|ftp://|\$|localhost|127\.0\.0\.1", a) or re.match(r"[\w.-]+\.\w+/", a)]
    if urls and all(_LOCAL_URL.match(u) for u in urls):
        return
    if name == "curl":
        saves = curl_saves(args)
    elif name == "wget":
        saves = "--spider" not in args and not any(re.fullmatch(r"-\w*O-?", a) and (a.endswith("-") or "-" in args[i + 1:i + 2])
                                                   for i, a in enumerate(args))
    else:
        saves = any(a.lower().startswith("-outf") for a in args)
    saves = saves or any(w not in ("/dev/null", "NUL", "$null") for w in command.writes)
    after = command.pipe
    while after is not None and not saves:
        words = unwrap(after.argv, ctx, note=False)
        name = program(words[0]) if words else ""
        saves = name not in READERS or name == "cat" and bool(after.writes) or name.startswith("python") and words[1:2] in ([], ["-"])
        after = after.pipe
    if saves:
        ctx.ask(f"downloads a file: {' '.join(urls) or name}")


def judge_recipe(what: str, places: list[str | None], ctx: Context) -> None:
    for place in places:
        problem = "in a folder this check cannot work out" if place is None else ctx.recipe(place)
        if problem:
            ctx.ask(f"{what} can download software: {problem}")
            return


def judge_docker(args: list[str], ctx: Context, depth: int) -> None:
    args = args[positionals(args, VALUED["docker"]):]
    if args[:1] in (["image"], ["container"], ["buildx"], ["builder"]):
        group, args = args[0], args[1:]
        args = args[positionals(args, {"--builder"}):]
        if group == "buildx" and args[:1] == ["bake"]:
            args = ["build", *args[1:]]
    if args[:1] == ["compose"]:
        judge_compose(args[1:], ctx, depth)
        return
    if not args:
        return
    verb, rest = args[0], args[1:]
    if verb == "pull":
        ctx.ask(f"downloads a container image: {' '.join(a for a in rest if not a.startswith('-'))}")
    elif verb == "plugin" and rest[:1] == ["install"]:
        ctx.ask("installs a Docker plugin")
    elif verb == "build":
        ctx.tags.update(option(rest, "-t", "--tag"))
        if "--pull" in rest:
            ctx.ask("docker build --pull downloads newer base images")
        files = [f for f in option(rest, "-f", "--file") if f != "-"]
        contexts = [p for p in rest if p in (".", "..") or "/" in p and not p.startswith("-")
                    and p not in option(rest, *VALUED["build"])] or ["."]
        judge_recipe("docker build", [join(ctx.where, p) for p in contexts]
                     + [None if (at := join(ctx.where, f)) is None else os.path.dirname(at) for f in files], ctx)
    elif verb in ("run", "create"):
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            i += 1 if rest[i] in RUN_SWITCHES or "=" in rest[i] or re.fullmatch(r"-[evwpul].+", rest[i]) else 2
        if option(rest[:i], "--pull") == ["always"]:
            ctx.ask("docker run --pull always downloads a container image")
        if i >= len(rest):
            return
        image, inner = rest[i], rest[i + 1:]
        if image not in ctx.tags and not image.startswith("$(") and ctx.have_image(image) is not True:
            ctx.ask(f"downloads a container image: {image} is not on this machine")
        entry = option(rest[:i], "--entrypoint")
        judge_words(entry + inner, Command(), ctx, depth)
    elif verb == "exec":
        rest = rest[positionals(rest, VALUED["exec"]):]
        judge_words(rest[1:], Command(), ctx, depth)


def judge_compose(args: list[str], ctx: Context, depth: int) -> None:
    i = positionals(args, VALUED["compose"])
    options, verb, rest = args[:i], "".join(args[i:i + 1]), args[i + 1:]
    if verb == "pull" or verb in ("up", "build", "run", "create") and (
            "--pull" in rest and (verb == "build" or option(rest, "--pull") == ["always"]) or "--pull=always" in rest):
        ctx.ask(f"docker compose {verb} downloads container images")
    elif verb in ("up", "build", "run", "create", "watch"):
        named = [join(ctx.where, p) for p in option(options, "--project-directory")]
        files = [join(ctx.where, f) for f in option(options, "-f", "--file")]
        judge_recipe(f"docker compose {verb}", named + [f and os.path.dirname(f) for f in files] or [ctx.where], ctx)
    if verb in ("run", "exec"):
        rest = rest[positionals(rest, VALUED["compose run" if verb == "run" else "exec"]):]
        judge_words(rest[1:], Command(), ctx, depth)


def unwrap(words: list[str], ctx: Context, note: bool = True) -> list[str]:
    """The words from the program that really runs, past keywords, assignments and wrappers such as timeout."""
    while words:
        head = words[0]
        name = program(head)
        if re.match(r"[A-Za-z_]\w*=", head) or re.match(r"\$env:\w+$", head) or name in ("export", "set"):
            if note and re.match(r"(\$env:)?ALLOW_\w+(=1)?$", words[1] if name in ("export", "set") and len(words) > 1 else head):
                ctx.ask("switches off a check (ALLOW_...=1)")
            if head.startswith("$env:"):
                return []
            words = words[1:]
        elif head in KEYWORDS or name == "env" and len(words) == 1:
            words = words[1:]
        elif name in ("timeout", "sudo", "env", "nice", "stdbuf", "xargs"):
            words = words[1:]
            words = words[positionals(words, VALUED[name]):]
            words = words[1:] if name == "timeout" else words
        else:
            break
    return words


def judge_git(args: list[str], ctx: Context) -> None:
    if "--no-verify" in args or args[:1] == ["commit"] and any(re.fullmatch(r"-[a-z]*n[a-z]*", a) for a in args
                                                               if not a.startswith(("-m", "-F", "-C", "-c"))):
        ctx.ask("skips the git hooks (--no-verify)")
    if any(re.match(r"core\.hookspath(=|$)", a, re.I) and ("=" in a or i + 1 < len(args) or "--unset" in args)
           for i, a in enumerate(args)) and not {"--get", "get", "--get-all"} & set(args):
        ctx.ask("changes which git hooks run (core.hooksPath)")
    args = args[positionals(args, {"-C", "-c", "--git-dir", "--work-tree"}):]
    if args[:1] == ["clone"] and any(re.match(r"\w+://|[\w.-]+@", a) for a in args):
        ctx.ask(f"downloads a repository: {' '.join(a for a in args[1:] if not a.startswith('-'))}")
    if args[:2] == ["submodule", "add"]:
        ctx.ask("adds a dependency as a submodule")


def judge_words(argv: list[str], command: Command, ctx: Context, depth: int) -> None:
    words = unwrap(argv, ctx)
    if not words:
        return
    name, args = program(words[0]), words[1:]
    sub = next((a for a in args if not a.startswith(("-", "+"))), "")
    if name in ("cd", "pushd", "set-location"):
        ctx.where = join(ctx.where, sub) if sub else ctx.where
    elif name == "wsl":
        if {"--install", "--update", "--import"} & set(args):
            ctx.ask("installs or updates WSL")
        i = 0
        while i < len(args) and args[i].startswith("-") and args[i] not in ("-e", "--exec", "--"):
            i += 2 if args[i] in ("-d", "--distribution", "-u", "--user", "--cd") else 1
        if args[i:i + 1] in (["-e"], ["--exec"]):
            judge_words(args[i + 1:], command, ctx, depth)
        else:
            judge_text(" ".join(args[i + 1 if args[i:i + 1] == ["--"] else i:]), ctx, depth)
    elif name in SHELLS or name in ("source", "."):
        flag = next((i for i, a in enumerate(args) if re.fullmatch(r"-[a-z]*c", a)), None) if name in SHELLS else None
        if flag is not None:
            judge_text("".join(args[flag + 1:flag + 2]), ctx, depth)
        elif sub:
            judge_script(sub, ctx, depth)
        for body in [command.stdin, *(script(f, ctx) for f in command.reads)]:
            if body and not (sub and flag is None):
                judge_text(body, ctx, depth)
    elif name in POWERSHELLS or name == "cmd":
        start = next((i for i, a in enumerate(args) if a.lower() in ("-command", "-c", "/c", "/k")), None)
        if start is not None:
            judge_text(" ".join(args[start + 1:]), ctx, depth, powershell=name != "cmd")
    elif name in ("eval", "invoke-expression", "iex"):
        judge_text(" ".join(args), ctx, depth, powershell=name != "eval")
    elif name == "ssh":
        judge_text(" ".join(args[positionals(args, VALUED["ssh"]) + 1:]), ctx, depth)
    elif name in ("docker", "podman"):
        judge_docker(args, ctx, depth)
        if command.stdin or command.reads:
            for body in [command.stdin, *(script(f, ctx) for f in command.reads)]:
                if body and any(program(a) in SHELLS for a in args):
                    judge_text(body, ctx, depth)
    elif name == "docker-compose":
        judge_compose(args, ctx, depth)
    elif name in ("curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod"):
        judge_fetch(name, args, command, ctx)
    elif name == "git":
        judge_git(args, ctx)
    elif name == "gh" and args[:2] in (["release", "download"], ["repo", "clone"], ["extension", "install"]):
        ctx.ask(f"downloads with gh {' '.join(args[:2])}")
    elif re.fullmatch(r"python[\d.]*|py", name):
        if args[:1] == ["-m"]:
            judge_words(args[1:], command, ctx, depth)
        elif _INLINE_FETCH.search(" ".join(args) + (command.stdin or "")):
            ctx.ask("downloads from inline Python")
    elif name == "go" and args[:1] == ["mod"] and args[1:2] and args[1] in ("download", "tidy", "vendor"):
        ctx.ask(f"downloads Go modules: go mod {args[1]}")
    elif name == "dotnet" and args[:2] in (["add", "package"], ["tool", "install"], ["workload", "install"]):
        ctx.ask(f"installs software: dotnet {' '.join(args[:3])}")
    elif name in INSTALLS and (not INSTALLS[name] or sub in INSTALLS[name]):
        ctx.ask(f"installs software: {' '.join([name, *args])[:160]}")
    elif name in LOCKED_BUILDS and sub in LOCKED_BUILDS[name] and "--offline" not in args:
        judge_recipe(f"{name} {sub}", [ctx.where], ctx)
    elif name not in HARMLESS | READERS | INSTALLS.keys():
        urls = [a for a in args if re.match(r"(https?|ftp|git|ssh|oci)://", a) and not _LOCAL_URL.match(a)]
        if urls or sub in FETCH_WORDS:
            ctx.ask(f"may download software with a tool this check does not know: {' '.join([name, *args])[:160]}")


def script(path: str, ctx: Context) -> str | None:
    if path in ctx.written:
        return ctx.written[path]
    at = join(ctx.where, path)
    return ctx.read_file(at) if at else None


def judge_script(path: str, ctx: Context, depth: int) -> None:
    text = script(path, ctx)
    if text:
        judge_text(text, ctx, depth)


def judge(commands: list[Command], ctx: Context, depth: int) -> None:
    for command in commands:
        judge(command.nested, ctx, depth)
        is_script = [w for w in command.writes + command.argv if w.endswith((".sh", ".bash"))]
        if command.stdin and is_script and program(command.argv[0] if command.argv else "") in ("cat", "tee"):
            ctx.written.update({w: command.stdin for w in is_script})
            before = ctx.where
            judge_text(command.stdin, ctx, depth)
            ctx.where = before
        judge_words(command.argv, command, ctx, depth)


def judge_text(text: str, ctx: Context, depth: int = 0, powershell: bool = False) -> None:
    if depth > MAX_DEPTH:
        ctx.ask("nests too many shells to check")
        return
    before = ctx.where
    try:
        judge(parse(text, powershell), ctx, depth + 1)
    except ParseError as exc:
        if _SUSPECT.search(text):
            ctx.ask(f"may download software, and this check cannot read the command ({exc})")
    if depth:
        ctx.where = before


def _git(where: str, *args: str) -> str | None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        proc = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=where, env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def recipe_problem(where: str) -> str | None:
    """Why the files that decide what a build downloads cannot be taken as reviewed, or None when they are the merged ones."""
    root = _git(where, "rev-parse", "--show-toplevel")
    if not root:
        return f"{where} is not in a git repository, so nobody has reviewed what it builds"
    base = next((m for ref in BASES if (m := _git(root, "merge-base", ref, "HEAD"))), None)
    if not base:
        return "there is no merged branch to compare the build files with"
    specs = [f":(glob)**/{pattern}" for pattern in RECIPES]
    changed = _git(root, "diff", "--name-only", base, "--", *specs)
    new = _git(root, "ls-files", "--others", "--exclude-standard", "--", *specs)
    hidden = _git(root, "ls-files", "--others", "--", "docker-compose.override.yml", "docker-compose.override.yaml",
                  "compose.override.yml", "compose.override.yaml")
    if changed is None or new is None or hidden is None:
        return "git could not compare the build files with the merged ones"
    files = sorted({*changed.splitlines(), *new.splitlines(), *hidden.splitlines()})
    return f"this branch changes {', '.join(files[:4])}{' and more' if len(files) > 4 else ''}" if files else None


def have_image(image: str) -> bool | None:
    argv = [*(["wsl.exe", "-e"] if os.name == "nt" else []), "docker", "image", "inspect", "--format", "{{.Id}}", image]
    try:
        return subprocess.run(argv, capture_output=True, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None


def read_file(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            text = file.read(200_000)
    except OSError:
        return None
    first = text.split("\n", 1)[0]
    return None if first.startswith("#!") and "sh" not in first else text


def decide(payload: dict) -> dict | None:
    command = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return None
    ctx = Context(payload.get("cwd") or None, have_image, recipe_problem, read_file)
    judge_text(command, ctx, powershell=payload.get("tool_name") not in ("Bash", "Monitor"))
    if not ctx.reasons:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                   "permissionDecisionReason": "Needs your yes: " + "; ".join(ctx.reasons)}}


def main() -> int:
    answer = decide(json.load(sys.stdin))
    if answer:
        print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
