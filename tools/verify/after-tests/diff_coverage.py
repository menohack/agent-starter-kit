"""Refuse when too few of the changed source lines ran under the unit tests, judged from the coverage report `task test` writes (Cobertura XML or LCOV)."""
from __future__ import annotations

import fnmatch
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[1])]
import _repo  # noqa: E402
import _testfiles  # noqa: E402

Report = dict[str, dict[int, int]]


def parse_cobertura(text: str) -> Report:
    report: Report = {}
    for cls in ET.fromstring(text).iter("class"):
        lines = report.setdefault(cls.get("filename", "").replace("\\", "/"), {})
        for line in cls.iter("line"):
            number, hits = int(line.get("number", "0")), int(line.get("hits", "0"))
            lines[number] = max(hits, lines.get(number, 0))
    return report


def parse_lcov(text: str) -> Report:
    report: Report = {}
    lines: dict[int, int] = {}
    for raw in text.splitlines():
        if raw.startswith("SF:"):
            lines = report.setdefault(raw[3:].strip().replace("\\", "/"), {})
        elif raw.startswith("DA:"):
            number, hits = raw[3:].split(",")[:2]
            lines[int(number)] = max(int(hits), lines.get(int(number), 0))
    return report


def parse(text: str) -> Report:
    return parse_cobertura(text) if text.lstrip().startswith("<") else parse_lcov(text)


def find(report: Report, path: str) -> dict[int, int] | None:
    for key, lines in report.items():
        if key == path or key.endswith("/" + path) or path.endswith("/" + key):
            return lines
    return None


def ranges(numbers: list[int]) -> str:
    spans: list[list[int]] = []
    for n in sorted(numbers):
        if spans and n == spans[-1][1] + 1:
            spans[-1][1] = n
        else:
            spans.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in spans)


def evaluate(added: dict[str, set[int]], report: Report, min_pct: float) -> tuple[list[str], int, int]:
    """(problems, covered, measurable) for the added lines of each changed source file."""
    missing, uncovered_by_file = [], {}
    covered = measurable = 0
    for path in sorted(added):
        data = find(report, path)
        if data is None:
            missing.append(f"{path}: changed, but the coverage report has no data for it (no test loads it)")
            continue
        lines = [n for n in added[path] if n in data]
        measurable += len(lines)
        hit = [n for n in lines if data[n] > 0]
        covered += len(hit)
        uncovered = sorted(set(lines) - set(hit))
        if uncovered:
            uncovered_by_file[path] = uncovered
    problems = list(missing)
    pct = 100.0 * covered / measurable if measurable else 100.0
    if pct < min_pct:
        problems.append(f"{covered} of {measurable} changed lines covered ({pct:.0f}%), minimum {min_pct:g}%")
        problems += [f"{path}: uncovered lines {ranges(lines)}" for path, lines in uncovered_by_file.items()]
    return problems, covered, measurable


def main() -> int:
    tests_cfg = _repo.config().get("tests")
    if not tests_cfg or "coverage" not in tests_cfg:
        raise _repo.GateError("gates.json has no tests.coverage section")
    cov = tests_cfg["coverage"]
    added: dict[str, set[int]] = {}
    for path, line_no, _ in _repo.added_lines(_repo.base()):
        if _testfiles.kind(path, tests_cfg) == "source" and not any(
                fnmatch.fnmatchcase(path, g) for g in cov.get("exclude", [])):
            added.setdefault(path, set()).add(line_no)
    if not added:
        print("ok (diff-coverage): no changed source lines")
        return 0
    reports = [_repo.ROOT / r for r in cov.get("reports", [])]
    report_path = next((r for r in reports if r.is_file()), None)
    if report_path is None:
        raise _repo.GateError(f"no coverage report at {', '.join(cov.get('reports', []))}: make the 'test' command "
                              f"in tools/game.json write one ({_testfiles.POLICY})")
    newest = max((_repo.ROOT / p).stat().st_mtime for p in added if (_repo.ROOT / p).exists())
    if report_path.stat().st_mtime < newest:
        raise _repo.GateError(f"{report_path.name} is older than the changed sources: run `task test` first")
    try:
        report = parse(report_path.read_text(encoding="utf-8", errors="replace"))
    except (ET.ParseError, ValueError) as exc:
        raise _repo.GateError(f"cannot parse {report_path.name}: {exc}") from exc
    problems, covered, measurable = evaluate(added, report, float(cov.get("min_changed_line_pct", 80)))
    if not problems:
        print(f"ok (diff-coverage): {covered} of {measurable} changed lines covered")
        return 0
    return _repo.report("diff-coverage", problems,
                        f"test the uncovered lines; code no unit test can reach goes in tests.coverage.exclude "
                        f"({_testfiles.POLICY})")


if __name__ == "__main__":
    sys.exit(_repo.run_gate("diff-coverage", main))
