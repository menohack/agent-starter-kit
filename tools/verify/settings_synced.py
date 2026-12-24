"""Refuse a host repository whose .claude/settings.json lacks a permission rule or hook that the kit's has.

Claude Code reads settings only from the repository's own .claude/, so the kit's take effect only through that copy.
A hook left out on purpose is named in "settings_exempt" in gates.json, by its script's name.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _repo  # noqa: E402

SETTINGS = ".claude/settings.json"
_SCRIPT = re.compile(r"tools/hooks/(\w+)\.py")
COMPARED = ("onFailure", "timeout")


def hooks(settings: dict) -> dict[tuple[str, str], dict]:
    """(event, script name) -> its matcher and the fields that decide what happens when it cannot run."""
    found = {}
    for event, groups in settings.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                for name in _SCRIPT.findall(" ".join([hook.get("command", ""), *hook.get("args", [])])):
                    found[event, name] = {"matcher": group.get("matcher"), **{k: hook.get(k) for k in COMPARED}}
    return found


def problems(kit: dict, host: dict, exempt: list[str]) -> list[str]:
    found = []
    for kind in ("deny", "ask"):
        have = set(host.get("permissions", {}).get(kind, []))
        found += [f"permissions.{kind} lacks {rule}" for rule in kit.get("permissions", {}).get(kind, []) if rule not in have]
    mine = hooks(host)
    for (event, name), wanted in hooks(kit).items():
        if name in exempt:
            continue
        if (event, name) not in mine:
            found.append(f"no {event} hook runs {name}.py")
        elif mine[event, name] != wanted:
            found.append(f"the {event} hook {name}.py differs from the kit's: {mine[event, name]}, not {wanted}")
    return found


def load(root: Path) -> dict:
    try:
        return json.loads((root / SETTINGS).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise _repo.GateError(f"cannot read {(root / SETTINGS).as_posix()}: {exc}. Copy the kit's and point its hooks at "
                              f"{_repo.kit_path('tools/hooks')}") from exc


def main() -> int:
    kit = load(_repo.KIT)
    if not hooks(kit) or not kit.get("permissions", {}).get("ask"):
        raise _repo.GateError(f"the kit's own {SETTINGS} has no hooks or no ask rules, so there is nothing to compare")
    return _repo.report("settings-synced", problems(kit, load(_repo.ROOT), _repo.config().get("settings_exempt", [])),
                        f"copy it from {_repo.kit_path(SETTINGS)}, or name a hook in settings_exempt in {_repo.CONFIG} and say why")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("settings-synced", main))
