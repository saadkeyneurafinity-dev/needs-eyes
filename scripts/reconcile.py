#!/usr/bin/env python3
"""Needs-Eyes: reconcile a coding agent's changes against safety budgets.

Local-first, stdlib only, no network. Reads `git status` / `git diff`
in a repository and produces a short report a human can approve in
seconds. Exit 0 = within budget, 2 = needs eyes, 1 = error.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

RISKY_PATHS = [
    (r"(^|/)\.env(\.|$)", "environment file"),
    (r"(^|/)(secrets?|credentials?)(\.|/|$)", "secrets/credentials path"),
    (r"\.(pem|key|p12)$", "private key material"),
    (r"(^|/)migrations?/", "database migration"),
    (r"(^|/)(payments?|billing|checkout)/", "payments/billing code"),
    (r"(^|/)\.github/workflows/", "CI workflow"),
    (r"(^|/)(Dockerfile|docker-compose\.ya?ml)$", "deployment config"),
]

SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS access key id"),
    (r"gh[pousr]_[A-Za-z0-9_]{30,}", "GitHub token"),
    (r"sk-[A-Za-z0-9_-]{20,}", "API secret key"),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "private key block"),
    (r"(?i)(password|passwd|secret)\s*[:=]\s*['\"][^'\"]{6,}['\"]", "hardcoded password/secret"),
]

SOURCE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".rb", ".php", ".cs"}
TEST_HINTS = ("test", "spec", "__tests__")


@dataclass
class Finding:
    level: str  # "needs-eyes" | "note"
    message: str


@dataclass
class Report:
    files_changed: int = 0
    lines_added: int = 0
    lines_deleted: int = 0
    files: list = field(default_factory=list)
    findings: list = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return "NEEDS-EYES" if any(f.level == "needs-eyes" for f in self.findings) else "WITHIN-BUDGET"


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args],
                         capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or f"git {' '.join(args)} failed")
    return out.stdout


def changed_files(repo: Path, base: str | None) -> list[tuple[int, int, str]]:
    """Return (added, deleted, path) for tracked changes plus untracked files."""
    rows: dict[str, tuple[int, int]] = {}
    ranges = [f"{base}...HEAD"] if base else ["HEAD"]
    for rng in ranges:
        try:
            numstat = git(repo, "diff", "--numstat", rng)
        except RuntimeError:
            numstat = git(repo, "diff", "--numstat")  # repo with no commits yet
        for line in numstat.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                added = int(parts[0]) if parts[0].isdigit() else 0
                deleted = int(parts[1]) if parts[1].isdigit() else 0
                rows[parts[2]] = (added, deleted)
    if not base:
        for line in git(repo, "status", "--porcelain", "--untracked-files=all").splitlines():
            path = line[3:].strip().strip('"')
            if line.startswith("??") and path not in rows:
                p = repo / path
                lines = 0
                if p.is_file():
                    try:
                        lines = len(p.read_text(errors="ignore").splitlines())
                    except OSError:
                        lines = 0
                rows[path] = (lines, 0)
    return [(a, d, p) for p, (a, d) in sorted(rows.items())]


def diff_text(repo: Path, base: str | None) -> str:
    try:
        return git(repo, "diff", f"{base}...HEAD" if base else "HEAD")
    except RuntimeError:
        return git(repo, "diff")


def reconcile(repo: Path, base: str | None, max_files: int, max_lines: int) -> Report:
    try:
        git(repo, "rev-parse", "--git-dir")
    except RuntimeError:
        raise RuntimeError(f"{repo} is not a git repository") from None
    report = Report()
    changes = changed_files(repo, base)
    report.files = [p for _, _, p in changes]
    report.files_changed = len(changes)
    report.lines_added = sum(a for a, _, _ in changes)
    report.lines_deleted = sum(d for _, d, _ in changes)
    total = report.lines_added + report.lines_deleted

    if report.files_changed > max_files:
        report.findings.append(Finding("needs-eyes",
            f"File budget exceeded: {report.files_changed} files changed (budget {max_files}). "
            "Split the change or get a human to raise the budget."))
    if total > max_lines:
        report.findings.append(Finding("needs-eyes",
            f"Line budget exceeded: {total} lines changed (budget {max_lines})."))

    for path in report.files:
        for pattern, label in RISKY_PATHS:
            if re.search(pattern, path):
                report.findings.append(Finding("needs-eyes",
                    f"Risky path touched ({label}): {path}"))
                break

    added_lines = [ln[1:] for ln in diff_text(repo, base).splitlines()
                   if ln.startswith("+") and not ln.startswith("+++")]
    for line in added_lines:
        for pattern, label in SECRET_PATTERNS:
            if re.search(pattern, line):
                report.findings.append(Finding("needs-eyes",
                    f"Possible secret in added lines ({label}). Rotate it if real, "
                    "then remove it from the change."))
                break

    source = [p for p in report.files
              if Path(p).suffix in SOURCE_EXT and not any(h in p.lower() for h in TEST_HINTS)]
    tests = [p for p in report.files if any(h in p.lower() for h in TEST_HINTS)]
    if source and not tests:
        report.findings.append(Finding("note",
            f"{len(source)} source file(s) changed with no test file in the same change. "
            "Attach test evidence before handoff."))
    if not changes:
        report.findings.append(Finding("note", "No changes detected. Nothing to reconcile."))
    return report


def render_markdown(report: Report) -> str:
    lines = [
        f"# Needs-Eyes reconciliation: {report.verdict}",
        "",
        f"- Files changed: {report.files_changed}",
        f"- Lines: +{report.lines_added} / -{report.lines_deleted}",
        "",
    ]
    if report.findings:
        lines.append("## Findings")
        lines += [f"- [{f.level}] {f.message}" for f in report.findings]
    else:
        lines.append("No findings. Safe to hand back.")
    if report.files:
        lines += ["", "## Files", *[f"- {p}" for p in report.files]]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=".", help="repository path (default: cwd)")
    ap.add_argument("--base", default=None, help="base ref to diff against, e.g. origin/main")
    ap.add_argument("--max-files", type=int, default=20)
    ap.add_argument("--max-lines", type=int, default=800)
    ap.add_argument("--json", action="store_true", help="emit JSON instead of Markdown")
    args = ap.parse_args(argv)
    try:
        report = reconcile(Path(args.repo), args.base, args.max_files, args.max_lines)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"needs-eyes: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({
            "verdict": report.verdict,
            "files_changed": report.files_changed,
            "lines_added": report.lines_added,
            "lines_deleted": report.lines_deleted,
            "files": report.files,
            "findings": [vars(f) for f in report.findings],
        }, indent=2))
    else:
        print(render_markdown(report), end="")
    return 2 if report.verdict == "NEEDS-EYES" else 0


if __name__ == "__main__":
    raise SystemExit(main())
