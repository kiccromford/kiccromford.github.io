#!/usr/bin/env python3
"""Turn scanner output into a plain language summary and a pass or fail.

Subcommands:
  config KEY            print a value from secure-build/config.toml, e.g. checks.semgrep_registry_rules
  gitleaks REPORT.json  summarise a gitleaks JSON report; fails on any finding
  osv REPORT.json       summarise an osv-scanner JSON report; fails at or above the configured severity
  semgrep REPORT.json   summarise a Semgrep JSON report; fails on ERROR severity findings
  nuclei REPORT.jsonl   summarise a Nuclei JSONL report; fails on high or critical findings

The summary is printed and, inside GitHub Actions, added to the job summary page.
Standard library only. Needs Python 3.11 or later.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

if sys.version_info < (3, 11):
    print("report.py needs Python 3.11 or later.")
    sys.exit(2)

import tomllib  # noqa: E402

CONFIG_PATH = "secure-build/config.toml"
SEVERITY_ORDER = ["unknown", "low", "medium", "high", "critical"]
CHECKLIST = {
    "AC01": "Getting in without an account",
    "AC02": "Becoming someone else",
    "AC03": "Giving yourself more power",
    "AC04": "Making the server run or fetch things",
    "AC05": "Attacking your other users",
    "AC06": "Getting data out",
    "AC07": "Abusing the business flow",
    "AC08": "Finding the keys",
    "AC09": "Coming in through a dependency",
    "AC10": "Running up the bill",
    "AC11": "Making it fail badly",
    "AC12": "Doing it without anyone noticing",
    "AC13": "Turning the AI against you",
}


def emit(text: str) -> None:
    print(text)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def load_json(path: str, empty):
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read().strip()
    except FileNotFoundError:
        return None
    return json.loads(text) if text else empty


def load_config() -> dict:
    try:
        with open(CONFIG_PATH, "rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError:
        return {}


def cmd_config(args) -> int:
    value = load_config()
    for part in args.key.split("."):
        if not isinstance(value, dict) or part not in value:
            print(args.default)
            return 0
        value = value[part]
    print(str(value).lower() if isinstance(value, bool) else value)
    return 0


def scanner_failed(name: str, code) -> bool:
    """A scanner that errored must never be read as a pass."""
    if code is None or code == 0:
        return False
    emit(f"## {name}: ERROR\n\nThe scanner stopped with an error (exit code {code}), so its report cannot be trusted. "
         "This check fails until the error is fixed. See the job log.")
    return True


def cmd_gitleaks(args) -> int:
    if scanner_failed("Secrets scan", args.scanner_exit):
        return 1
    findings = load_json(args.report, [])
    if findings is None:
        emit("## Secrets scan: ERROR\n\nNo report was produced, so the scan cannot be treated as a pass.")
        return 1
    if not findings:
        emit("## Secrets scan: PASS\n\nNo secrets found in the code or its history. (AC08 Finding the keys)")
        return 0
    lines = [
        f"## Secrets scan: FAIL ({len(findings)} found)",
        "",
        "Something that looks like a password, key or token is in the code or its history. (AC08 Finding the keys)",
        "",
        "**Treat each one as exposed.** Replace the key with the service that issued it first, then remove it from the code. "
        "Deleting it in a new commit is not enough: it stays in the history.",
        "",
        "| Type | File | Line | Commit |",
        "| --- | --- | --- | --- |",
    ]
    for f in findings:
        lines.append(f"| {f.get('RuleID', '?')} | {f.get('File', '?')} | {f.get('StartLine', '?')} | {str(f.get('Commit', ''))[:8]} |")
    lines += ["", "If one is a false positive (a dummy value in a test, for example), get the owner's agreement and record it in the review record before allowing it."]
    emit("\n".join(lines))
    return 1


def score_to_level(score: str) -> str:
    try:
        value = float(score)
    except (TypeError, ValueError):
        return "unknown"
    if value >= 9.0:
        return "critical"
    if value >= 7.0:
        return "high"
    if value >= 4.0:
        return "medium"
    if value > 0:
        return "low"
    return "unknown"


def vuln_level(group: dict, vulns_by_id: dict) -> str:
    level = score_to_level(group.get("max_severity", ""))
    if level != "unknown":
        return level
    for vid in group.get("ids", []):
        text = str((vulns_by_id.get(vid, {}).get("database_specific") or {}).get("severity", "")).lower()
        if text == "moderate":
            text = "medium"
        if text in SEVERITY_ORDER:
            return text
    return "unknown"


def fixed_versions(vulns: list, name: str) -> list[str]:
    fixed = set()
    for vuln in vulns:
        for affected in vuln.get("affected", []):
            if (affected.get("package") or {}).get("name") not in (None, name):
                continue
            for rng in affected.get("ranges", []):
                for event in rng.get("events", []):
                    if "fixed" in event:
                        fixed.add(event["fixed"])
    return sorted(fixed)


def cmd_osv(args) -> int:
    if args.scanner_exit == 128:
        emit("## Dependency scan: PASS\n\nNo dependency files were found to scan. (AC09) If this project does have dependencies, check that its lockfile is committed.")
        return 0
    if args.scanner_exit not in (None, 0, 1) and scanner_failed("Dependency scan", args.scanner_exit):
        return 1
    data = load_json(args.report, {})
    if data is None:
        emit("## Dependency scan: ERROR\n\nNo report was produced, so the scan cannot be treated as a pass.")
        return 1
    threshold = args.fail_on or load_config().get("checks", {}).get("fail_on_dependency_severity", "high")
    threshold = str(threshold).lower()
    if threshold not in SEVERITY_ORDER[1:]:
        threshold = "high"

    rows, failing, unknown = [], 0, 0
    for result in data.get("results", []):
        source = (result.get("source") or {}).get("path", "?")
        for pkg in result.get("packages", []):
            info = pkg.get("package", {})
            vulns = pkg.get("vulnerabilities", [])
            by_id = {v.get("id"): v for v in vulns}
            groups = pkg.get("groups") or [{"ids": [v.get("id")], "max_severity": ""} for v in vulns]
            levels = [vuln_level(g, by_id) for g in groups]
            if not levels:
                continue
            worst = max(levels, key=SEVERITY_ORDER.index)
            if SEVERITY_ORDER.index(worst) >= SEVERITY_ORDER.index(threshold):
                failing += 1
            if worst == "unknown":
                unknown += 1
            fixes = ", ".join(fixed_versions(vulns, info.get("name"))) or "no fix listed yet"
            ids = ", ".join(sorted({i for g in groups for i in g.get("ids", [])}))
            rows.append(f"| {info.get('name', '?')} {info.get('version', '')} | {info.get('ecosystem', '')} | {worst} | {fixes} | {ids} | {source} |")

    if not rows:
        emit("## Dependency scan: PASS\n\nNo known vulnerabilities in the project's dependencies. (AC09 Coming in through a dependency)")
        return 0

    status = "FAIL" if failing else "PASS WITH WARNINGS"
    lines = [
        f"## Dependency scan: {status}",
        "",
        f"{len(rows)} package(s) have published vulnerabilities. This check fails at **{threshold}** or above "
        "(set in secure-build/config.toml). (AC09 Coming in through a dependency)",
        "",
        "The usual fix is to update the package to a fixed version. Check the release is at least 14 days old before adopting it.",
        "",
        "| Package | Ecosystem | Worst severity | Fixed in | Advisories | Found in |",
        "| --- | --- | --- | --- | --- | --- |",
        *rows,
    ]
    if unknown:
        lines += ["", f"{unknown} package(s) have no severity score yet. Check those advisories by hand."]
    emit("\n".join(lines))
    return 1 if failing else 0


def cmd_semgrep(args) -> int:
    if scanner_failed("Code scan", args.scanner_exit):
        return 1
    data = load_json(args.report, {})
    if data is None:
        emit("## Code scan: ERROR\n\nNo report was produced, so the scan cannot be treated as a pass.")
        return 1
    results = data.get("results", [])
    errors = data.get("errors", [])
    blocking = [r for r in results if (r.get("extra") or {}).get("severity", "").upper() == "ERROR"]

    if not results:
        status = "PASS"
    elif blocking:
        status = f"FAIL ({len(blocking)} must fix, {len(results) - len(blocking)} to review)"
    else:
        status = f"PASS WITH WARNINGS ({len(results)} to review)"
    lines = [f"## Code scan: {status}", ""]
    if not results:
        lines.append("No risky code patterns found by the framework's rules.")
    else:
        lines += [
            "**Must fix** findings block the merge. **Review** findings need a person to decide.",
            "",
            "| Level | Checklist item | File | Line | What it means |",
            "| --- | --- | --- | --- | --- |",
        ]
        for r in sorted(results, key=lambda r: (r.get("extra", {}).get("severity") != "ERROR", r.get("path", ""))):
            extra = r.get("extra") or {}
            item = (extra.get("metadata") or {}).get("checklist", "")
            label = f"{item} {CHECKLIST.get(item, '')}".strip()
            level = "Must fix" if extra.get("severity", "").upper() == "ERROR" else "Review"
            message = " ".join(str(extra.get("message", "")).split()).replace("|", "/")
            lines.append(f"| {level} | {label} | {r.get('path', '?')} | {(r.get('start') or {}).get('line', '?')} | {message} |")
    if errors:
        lines += ["", f"Semgrep reported {len(errors)} error(s) while scanning, usually files it could not parse. Check the job log."]
    lines += ["", "A scanner only catches patterns. It cannot tell whether a user should be allowed to see a record. That needs the review and the negative tests."]
    emit("\n".join(lines))
    return 1 if blocking else 0


def cmd_nuclei(args) -> int:
    if scanner_failed("Exposure check", args.scanner_exit):
        return 1
    try:
        with open(args.report, encoding="utf-8") as handle:
            lines = [line for line in handle.read().splitlines() if line.strip()]
    except FileNotFoundError:
        lines = []
    rows = []
    for line in lines:
        item = json.loads(line)
        info = item.get("info") or {}
        rows.append((str(info.get("severity", "unknown")).lower(), item.get("template-id", "?"),
                     str(info.get("name", "")).replace("|", "/"), item.get("matched-at", "?")))
    if not rows:
        emit("## Exposure check: PASS\n\nNo known exposures or misconfigurations found by the non intrusive checks.")
        return 0
    rows.sort(key=lambda r: SEVERITY_ORDER.index(r[0]) if r[0] in SEVERITY_ORDER else 0, reverse=True)
    serious = sum(1 for r in rows if r[0] in ("high", "critical"))
    lines_out = [
        f"## Exposure check: {'FAIL' if serious else 'PASS WITH WARNINGS'} ({len(rows)} found)",
        "",
        "Known exposures and misconfigurations found on the running site. Mostly AC06 Getting data out, "
        "sometimes AC01, AC02 or AC09. Check each one by hand before acting: some will be expected.",
        "",
        "| Severity | Check | What | Where |",
        "| --- | --- | --- | --- |",
        *[f"| {sev} | {tid} | {name} | {where} |" for sev, tid, name, where in rows],
    ]
    emit("\n".join(lines_out))
    return 1 if serious else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("config")
    p.add_argument("key")
    p.add_argument("--default", default="")
    p.set_defaults(func=cmd_config)
    p = sub.add_parser("gitleaks")
    p.add_argument("report")
    p.add_argument("--scanner-exit", type=int, help="the scanner's own exit code, so errors are never read as a pass")
    p.set_defaults(func=cmd_gitleaks)
    p = sub.add_parser("osv")
    p.add_argument("report")
    p.add_argument("--scanner-exit", type=int, help="the scanner's own exit code, so errors are never read as a pass")
    p.add_argument("--fail-on", choices=SEVERITY_ORDER[1:])
    p.set_defaults(func=cmd_osv)
    p = sub.add_parser("semgrep")
    p.add_argument("report")
    p.add_argument("--scanner-exit", type=int, help="the scanner's own exit code, so errors are never read as a pass")
    p.set_defaults(func=cmd_semgrep)
    p = sub.add_parser("nuclei")
    p.add_argument("report")
    p.add_argument("--scanner-exit", type=int, help="the scanner's own exit code, so errors are never read as a pass")
    p.set_defaults(func=cmd_nuclei)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
