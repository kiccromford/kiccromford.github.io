#!/usr/bin/env python3
"""Scope gate for active scanning.

Refuses to authorise a scan unless secure-build/scope.toml lists the exact
target, permits the requested activity, names who authorised it with a
reference, and today's date falls inside the authorised window.

Exit codes: 0 authorised, 1 refused, 2 the scope file or arguments are broken.
Standard library only. Needs Python 3.11 or later (for tomllib).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from urllib.parse import urlsplit

if sys.version_info < (3, 11):
    print("check_scope.py needs Python 3.11 or later.")
    sys.exit(2)

import tomllib  # noqa: E402

ACTIVITIES = {
    "baseline": "passive baseline scan (crawls and observes, sends no attacks)",
    "full": "full active scan (sends attack payloads to the target)",
}
OWNERS = {"own", "client"}
MAX_WINDOW_DAYS = 366
PLACEHOLDER_MARKERS = ("change_me", "changeme", "todo", "<", ">", "example", "xxx")
PLACEHOLDER_HOST_SUFFIXES = (".example", ".invalid", ".test", "example.com", "example.org", "example.net")
DEFAULT_PORTS = {"http": 80, "https": 443}


class ScopeError(Exception):
    """The scope file or the request is malformed."""


def normalise(url: str) -> tuple[str, str, int, str]:
    """Return (scheme, host, port, path) or raise ScopeError."""
    if not isinstance(url, str) or not url.strip():
        raise ScopeError("a target URL is empty")
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise ScopeError(f"'{url}' must start with http:// or https://")
    if parts.username or parts.password:
        raise ScopeError(f"'{url}' must not contain a username or password")
    if parts.query or parts.fragment:
        raise ScopeError(f"'{url}' must not contain a query string or fragment")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise ScopeError(f"'{url}' has no host name")
    try:
        port = parts.port or DEFAULT_PORTS[scheme]
    except ValueError as exc:
        raise ScopeError(f"'{url}' has an invalid port") from exc
    path = parts.path or "/"
    if not path.endswith("/"):
        path += "/"
    return scheme, host, port, path


def covers(entry_url: str, target_url: str) -> bool:
    e_scheme, e_host, e_port, e_path = normalise(entry_url)
    t_scheme, t_host, t_port, t_path = normalise(target_url)
    return (
        e_scheme == t_scheme
        and e_host == t_host
        and e_port == t_port
        and t_path.startswith(e_path)
    )


def looks_like_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return not lowered or any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def check_entry(entry: dict, activity: str, today: dt.date) -> list[str]:
    """Return the reasons this entry does not authorise the scan. Empty means authorised."""
    problems: list[str] = []

    host = normalise(entry["url"])[1]
    if host.endswith(PLACEHOLDER_HOST_SUFFIXES):
        problems.append(f"the URL '{entry['url']}' is still the example placeholder")

    owner = entry.get("owner")
    if owner not in OWNERS:
        problems.append("'owner' must be \"own\" or \"client\"")

    for field in ("authorised_by", "authorisation_reference"):
        value = entry.get(field, "")
        if not isinstance(value, str) or looks_like_placeholder(value):
            problems.append(f"'{field}' is missing or still a placeholder")

    if owner == "client":
        name = entry.get("client_name", "")
        if not isinstance(name, str) or looks_like_placeholder(name):
            problems.append("client work needs 'client_name' filled in")

    activities = entry.get("activities", [])
    if not isinstance(activities, list) or not activities:
        problems.append("'activities' must list at least one of: baseline, full")
    else:
        unknown = [a for a in activities if a not in ACTIVITIES]
        if unknown:
            problems.append(f"unknown activities {unknown}; allowed are baseline and full")
        if activity not in activities:
            problems.append(f"this entry does not permit a {ACTIVITIES[activity]}")

    start, end = entry.get("start_date"), entry.get("end_date")
    if not isinstance(start, dt.date) or not isinstance(end, dt.date) or isinstance(start, dt.datetime) or isinstance(end, dt.datetime):
        problems.append("'start_date' and 'end_date' must be plain dates like 2026-11-25, without quotes")
    else:
        if end < start:
            problems.append("'end_date' is before 'start_date'")
        elif (end - start).days > MAX_WINDOW_DAYS:
            problems.append(f"the authorised window is longer than {MAX_WINDOW_DAYS} days; renew it rather than extend it")
        if today < start:
            problems.append(f"authorisation starts on {start}, which is in the future")
        if today > end:
            problems.append(f"authorisation expired on {end}")

    return problems


def decide(scope_path: str, target: str, activity: str, today: dt.date) -> tuple[bool, list[str]]:
    if activity not in ACTIVITIES:
        raise ScopeError(f"activity must be one of {sorted(ACTIVITIES)}")
    normalise(target)  # validates the requested target

    try:
        with open(scope_path, "rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError as exc:
        raise ScopeError(f"no scope file at {scope_path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ScopeError(f"the scope file is not valid TOML: {exc}") from exc

    entries = data.get("target", [])
    if not isinstance(entries, list):
        raise ScopeError("the scope file must use [[target]] entries")

    matching = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict) or "url" not in entry:
            raise ScopeError(f"entry {index} has no 'url'")
        if covers(entry["url"], target):
            matching.append((index, entry))

    if not matching:
        return False, [f"{target} is not listed in {scope_path}"]

    reasons: list[str] = []
    for index, entry in matching:
        problems = check_entry(entry, activity, today)
        if not problems:
            who = entry.get("client_name") if entry.get("owner") == "client" else "own project"
            return True, [
                f"Authorised by entry {index} ({entry['url']}, {who})",
                f"Authorised by: {entry['authorised_by']}",
                f"Reference: {entry['authorisation_reference']}",
                f"Window: {entry['start_date']} to {entry['end_date']}",
                f"Activity: {ACTIVITIES[activity]}",
            ]
        reasons.extend(f"entry {index} ({entry['url']}): {p}" for p in problems)
    return False, reasons


def write_summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check that an active scan is authorised by the scope file.")
    parser.add_argument("--target", required=True, help="URL to be scanned")
    parser.add_argument("--activity", required=True, choices=sorted(ACTIVITIES))
    parser.add_argument("--scope", default="secure-build/scope.toml")
    parser.add_argument("--whole-host", action="store_true",
                        help="require authorisation for the whole host, for tools that probe paths across the site")
    parser.add_argument("--today", help="override today's date (YYYY-MM-DD), for testing only")
    args = parser.parse_args(argv)

    if args.whole_host:
        try:
            scheme, host, port, _ = normalise(args.target)
        except ScopeError as exc:
            print(f"## Scope check: REFUSED\n\n{exc}")
            return 2
        default = DEFAULT_PORTS[scheme] == port
        args.target = f"{scheme}://{host}{'' if default else f':{port}'}/"

    today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(dt.timezone.utc).date()

    try:
        allowed, lines = decide(args.scope, args.target, args.activity, today)
    except ScopeError as exc:
        message = f"## Scope check: REFUSED\n\nThe scope file could not be used: {exc}\n\nNo scan was run."
        print(message)
        write_summary(message)
        return 2

    if allowed:
        message = "## Scope check: AUTHORISED\n\n" + "\n".join(f"- {line}" for line in lines)
        code = 0
    else:
        message = (
            "## Scope check: REFUSED\n\nNo scan was run. Reasons:\n\n"
            + "\n".join(f"- {line}" for line in lines)
            + "\n\nActive scanning needs a matching entry in secure-build/scope.toml with a written "
            "authorisation reference, the activity permitted, and today's date inside the window."
        )
        code = 1
    print(message)
    write_summary(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
