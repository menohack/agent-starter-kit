"""Refuse a dependency that is not pinned by hash, in container definitions, Compose files, Python requirements files and
submodules.

- Dockerfile / Containerfile: every FROM pins an `@sha256:` digest; a download is checked with `sha256sum -c` in the
  same RUN; `ADD <url>` has a `--checksum=`, or a full commit for a git repository; nothing is piped into a shell; apt packages pin `=<version>`; pip uses `--require-hashes`; npm uses `ci`.
- Compose files: every `image:` pins an `@sha256:` digest, unless the same service builds it.
- devcontainer.json: an "image" pins an `@sha256:` digest.
- requirements*.txt: every requirement pins `==` and carries `--hash=`.
- .gitmodules: no `branch =` line, which makes `git submodule update --remote` follow the branch tip.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

_DIGEST = "@sha256:"
_PIPE_TO_SHELL = re.compile(r"\|\s*(sudo\s+)?(ba|z|da)?sh\b")
_DOWNLOAD = re.compile(r"(^|&&|\|\||;|\$\()\s*(sudo\s+)?(curl|wget)\s")
_HASH_CHECK = re.compile(r"\bsha(256|512)sum\b[^&;|]*(-c\b|--check\b)")
_APT_INSTALL = re.compile(r"\bapt(-get)?\s+install\s+([^&;|]*)")
_PIP_INSTALL = re.compile(r"\bpip3?\s+install\b")
_NOT_CONTAINER_SUFFIXES = {".md", ".txt", ".rst", ".json", ".yml", ".yaml"}
_COMPOSE_NAME = re.compile(r"(docker-)?compose[\w.-]*\.ya?ml")
_KEY = re.compile(r"^(\s*)(?:- )?([\w.<-]+):(?:\s+(.*?))?\s*$")
_ANCHOR = re.compile(r"&([\w-]+)\s+(\S+)")
_REMOTE = re.compile(r"(https?|ftp|git|ssh)://|git@")
_GIT_COMMIT = re.compile(r"(\.git|^git@.*|^git://.*|^ssh://.*)#[0-9a-f]{40}(:|$)")
_NPM_INSTALL = re.compile(r"\bnpm\s+(install|i)\b")


def is_container_file(path: str) -> bool:
    name = PurePosixPath(path).name
    if PurePosixPath(name).suffix in _NOT_CONTAINER_SUFFIXES:
        return False
    return name in ("Dockerfile", "Containerfile") or name.startswith("Dockerfile.") or name.endswith(".Dockerfile")


def _instructions(text: str) -> list[tuple[int, str]]:
    """(first line number, instruction) with backslash continuations joined and comments dropped."""
    out, buffer, start = [], "", 0
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not buffer and (not line or line.startswith("#")):
            continue
        if not buffer:
            start = number
        if line.endswith("\\"):
            buffer += line[:-1] + " "
            continue
        out.append((start, buffer + line))
        buffer = ""
    if buffer:
        out.append((start, buffer))
    return out


def dockerfile_problems(path: str, text: str) -> list[str]:
    problems, stages = [], set()
    for number, instruction in _instructions(text):
        keyword, _, rest = instruction.partition(" ")
        keyword, where = keyword.upper(), f"{path}:{number}"
        if keyword == "FROM":
            words = [w for w in rest.split() if not w.startswith("--")]
            image = words[0] if words else ""
            if len(words) >= 3 and words[1].lower() == "as":
                stages.add(words[2].lower())
            if image != "scratch" and image.lower() not in stages and _DIGEST not in image:
                problems.append(f"{where}: FROM {image} is not pinned by {_DIGEST} digest")
        elif keyword == "ADD":
            words = rest.split()
            for source in [w for w in words if _REMOTE.match(w)]:
                if not any(w.startswith("--checksum=sha256:") for w in words) and not _GIT_COMMIT.search(source):
                    problems.append(f"{where}: ADD {source} has no --checksum=sha256: (or #<40-digit commit> for a git repository)")
        elif keyword == "RUN":
            if _PIPE_TO_SHELL.search(rest):
                problems.append(f"{where}: pipes a download into a shell")
            if _DOWNLOAD.search(rest) and not _HASH_CHECK.search(rest):
                problems.append(f"{where}: downloads without checking a SHA-256 (sha256sum -c) in the same RUN")
            for match in _APT_INSTALL.finditer(rest):
                loose = [p for p in match.group(2).split() if not p.startswith("-") and "=" not in p]
                if loose:
                    problems.append(f"{where}: apt packages without a pinned version: {', '.join(loose)}")
            if _PIP_INSTALL.search(rest) and "--require-hashes" not in rest:
                problems.append(f"{where}: pip install without --require-hashes")
            if _NPM_INSTALL.search(rest):
                problems.append(f"{where}: npm install resolves versions; use npm ci with a lockfile")
    return problems


def compose_problems(path: str, text: str) -> list[str]:
    lines = [re.sub(r"(^|\s)#.*$", "", line) for line in text.splitlines()]
    anchors = {m.group(1): m.group(2) for line in lines for m in [_ANCHOR.search(line)] if m}
    keys = [(n, len(m.group(1)), m.group(2), m.group(3) or "") for n, line in enumerate(lines) for m in [_KEY.match(line)] if m]
    problems = []
    for at, (number, indent, key, value) in enumerate(keys):
        if key != "image":
            continue
        siblings = set()
        for step in (-1, 1):
            i = at + step
            while 0 <= i < len(keys) and keys[i][1] >= indent:
                if keys[i][1] == indent:
                    siblings.add(keys[i][2])
                i += step
        image = value.strip("\"'")
        image = anchors.get(image[1:], image) if image.startswith("*") else re.sub(r"^&\S+\s+", "", image)
        if "build" not in siblings and _DIGEST not in image:
            problems.append(f"{path}:{number + 1}: image {image} is not pinned by {_DIGEST} digest")
    return problems


def devcontainer_problems(path: str, text: str) -> list[str]:
    stripped = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))
    try:
        image = json.loads(stripped).get("image")
    except json.JSONDecodeError as exc:
        return [f"{path}: cannot parse ({exc}); check it by hand or remove the comments"]
    if image and _DIGEST not in image:
        return [f"{path}: image {image} is not pinned by {_DIGEST} digest"]
    return []


def requirements_problems(path: str, text: str) -> list[str]:
    problems = []
    for number, requirement in _instructions(text):
        if requirement.startswith("-"):
            continue
        name = re.split(r"[\s;=<>!~\[]", requirement, maxsplit=1)[0]
        if "==" not in requirement:
            problems.append(f"{path}:{number}: {name} is not pinned with ==")
        elif "--hash=" not in requirement:
            problems.append(f"{path}:{number}: {name} has no --hash=")
    return problems


def gitmodules_problems(path: str, text: str) -> list[str]:
    return [f"{path}:{n}: '{line.strip()}' makes the submodule follow a branch tip; pin the commit only"
            for n, line in enumerate(text.splitlines(), 1) if re.match(r"\s*branch\s*=", line)]


def problems_for(path: str, text: str) -> list[str] | None:
    """Problems in one file, or None when this gate does not check the file."""
    name = PurePosixPath(path).name
    if is_container_file(path):
        return dockerfile_problems(path, text)
    if _COMPOSE_NAME.fullmatch(name):
        return compose_problems(path, text)
    if name == "devcontainer.json":
        return devcontainer_problems(path, text)
    if re.fullmatch(r"requirements.*\.txt", name):
        return requirements_problems(path, text)
    if path == ".gitmodules":
        return gitmodules_problems(path, text)
    return None


def main() -> int:
    import fnmatch
    exempt = _repo.config().get("exempt_globs", [])
    checked, problems = 0, []
    for path in _repo.repo_files():
        if any(fnmatch.fnmatchcase(path, g) for g in exempt):
            continue
        text = _repo.read_text(path)
        found = problems_for(path, text or "") if text is not None else None
        if found is not None:
            checked += 1
            problems += found
    if checked == 0:
        print("ok (pinned-deps): 0 dependency files found. NOTHING CHECKED: add the dev container definition.")
        return 0
    return _repo.report("pinned-deps", problems,
                        "pin by hash: an @sha256: digest, a sha256sum -c check, a hashed lockfile, a submodule commit "
                        f"({_repo.kit_path('docs/dev-environment.md')})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("pinned-deps", main))
