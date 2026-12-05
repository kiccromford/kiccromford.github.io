#!/usr/bin/env python3
"""Borrowed code register: record, fingerprint, check and watch third party code.

Commands:
  adopt      record an approved (or rejected) component from an intake report, copying the files you chose
  verify     tamper check: every recorded file must match the fingerprint you approved (runs in CI)
  rehash     accept your own deliberate changes to borrowed files, and record why
  install    copy an approved skill from the repository into your Claude skills folder
  status     list everything borrowed, with review dates
  watch      look for newer versions of each original and summarise what changed (runs weekly in CI)
  publish-issues   open, update or close GitHub issues from the watch results (runs in CI)

Nothing here ever runs code from a borrowed repository. Downloads are data only.
Standard library only. Needs Python 3.11 or later.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.version_info < (3, 11):
    print("thirdparty.py needs Python 3.11 or later.")
    sys.exit(2)

import tomllib  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import intake  # noqa: E402

DEFAULT_PROJECT = Path(__file__).resolve().parents[2]
REGISTER = "secure-build/third-party.toml"
DECISIONS = ("approve", "approve-with-controls", "reject")
REVIEW_MONTHS = {1: 12, 2: 12, 3: 6, 4: 3}
PROTECTED = (".git/", "secure-build/", ".github/", ".semgrep/", ".claude/settings")
SHA = re.compile(r"^[0-9a-f]{40}$")
MARKER = "<!-- secure-build-key: {} -->"

REGISTER_HEADER = """# Borrowed code register
# Everything taken from someone else's repository, theme, skill or MCP server is
# recorded here: where it came from, the exact version you reviewed, its licence,
# and a fingerprint of every file you copied. Written by thirdparty.py. You can
# read it, and edit decisions, controls and notes by hand.
#
# The Borrowed code check fails if a recorded file changes from what you approved.
# The weekly watch opens a GitHub issue when the original has a newer version.
"""


# --------------------------------------------------------------------------- register io

def tv(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(tv(v) for v in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


COMPONENT_ORDER = ["name", "source", "how_used", "version", "commit", "previous_commit", "licence", "tier",
                   "decision", "controls", "reviewed_by", "reviewed_on", "next_review", "report", "watch",
                   "skill_dir", "installed_to", "locally_modified", "notes"]


def load(project: Path) -> dict:
    path = project / REGISTER
    if not path.exists():
        return {"settings": {"notify": "", "cooldown_days": 14}, "component": []}
    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    data.setdefault("settings", {}).setdefault("cooldown_days", 14)
    data["settings"].setdefault("notify", "")
    data.setdefault("component", [])
    return data


def save(project: Path, data: dict) -> None:
    lines = [REGISTER_HEADER, "[settings]",
             "# GitHub username to mention in update issues so you get a notification, for example \"@yourname\"",
             f"notify = {tv(data['settings'].get('notify', ''))}",
             "# Days a new release must have been public before the watcher raises it",
             f"cooldown_days = {tv(int(data['settings'].get('cooldown_days', 14)))}"]
    for comp in data["component"]:
        lines += ["", "[[component]]"]
        for key in COMPONENT_ORDER:
            if key in comp and comp[key] not in (None, ""):
                lines.append(f"{key} = {tv(comp[key])}")
        for f in comp.get("files", []):
            lines += ["", "[[component.files]]", f"path = {tv(f['path'])}", f"from = {tv(f['from'])}", f"sha256 = {tv(f['sha256'])}"]
    path = project / REGISTER
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def emit(text: str) -> None:
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def safe_text(text: str, limit: int = 120) -> str:
    """Upstream controlled text for issues: no hidden characters, no mentions, no markup breakouts."""
    return intake.clean(str(text), limit).replace("@", "(at)")


def safe_version(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._+\-]", "", str(text))[:60] or "unnamed"


def add_months(day: dt.date, months: int) -> dt.date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return dt.date(year, month, min(day.day, 28))


# --------------------------------------------------------------------------- adopt

def resolve_inside(base: Path, rel: str) -> Path:
    if not rel or rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel) or ".." in Path(rel).parts:
        raise ValueError(f"'{rel}' must be a plain relative path with no '..'")
    path = (base / rel).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"'{rel}' points outside the folder")
    return path


def cmd_adopt(args) -> int:
    project = Path(args.project).resolve()
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    name, how, commit, source = report["name"], report["how"], report.get("commit", ""), report["source"]

    if args.decision != "reject":
        if report["verdict"] == "STOP" and not args.accept_stop:
            print("The intake report says STOP. Either reject it (--decision reject), or if you have checked every Stop item "
                  "and can explain why each is harmless, give that explanation with --accept-stop \"...\".")
            return 1
        if how != "idea" and not SHA.match(commit or ""):
            print("This component is not pinned to an exact commit. Run the intake check on the repository address with --ref, not on a folder.")
            return 1

    data = load(project)
    existing = next((c for c in data["component"] if c["name"] == name), None)
    files: list[dict] = []
    skill_dir = ""
    specs = list(args.file)
    if not specs and existing and args.decision != "reject":
        specs = [f"{f['from']}:{f['path']}" for f in existing.get("files", []) if not f["path"].startswith("third-party/licences/")]
    if args.decision != "reject" and specs:
        workdir = Path(tempfile.mkdtemp(prefix="secure-build-adopt-"))
        try:
            root = workdir / "code"
            got, _, _ = intake.fetch(source, commit, root)
            if got != commit:
                print(f"Fetched commit {got} does not match the reviewed commit {commit}. Stopping.")
                return 1
            default_base = f"third-party/skills/{name}" if how == "skill" else f"third-party/{name}"
            if how == "skill":
                skill_dir = default_base
            pairs = []
            for spec in specs:
                theirs, _, ours = spec.partition(":")
                src = resolve_inside(root, theirs)
                if not src.exists():
                    print(f"'{theirs}' is not in their repository at that commit.")
                    return 1
                sources = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file() and not p.is_symlink() and ".git" not in p.relative_to(root).parts)
                for item in sources:
                    if item.is_symlink():
                        print(f"'{item.relative_to(root)}' is a symbolic link. Not copied.")
                        return 1
                    rel_theirs = item.relative_to(root).as_posix()
                    if ours:
                        rel_ours = ours if src.is_file() else f"{ours.rstrip('/')}/{item.relative_to(src).as_posix()}"
                    else:
                        rel_ours = f"{default_base}/{rel_theirs}"
                    pairs.append((item, rel_theirs, rel_ours))
            for lic in sorted(p for p in root.iterdir() if p.is_file() and re.match(r"(LICEN[CS]E|COPYING|NOTICE)", p.name, re.I)):
                pairs.append((lic, lic.name, f"third-party/licences/{name}/{lic.name}"))
            for item, rel_theirs, rel_ours in pairs:
                if rel_ours.startswith(PROTECTED):
                    print(f"Refusing to write borrowed code into '{rel_ours}': that folder holds your security controls.")
                    return 1
                dest = resolve_inside(project, rel_ours)
                if dest.exists() and dest.read_bytes() != item.read_bytes():
                    owned = existing and any(f["path"] == rel_ours for f in existing.get("files", []))
                    if existing and existing.get("locally_modified") and owned and not args.replace:
                        print(f"'{rel_ours}' was customised after it was borrowed. Merge the update by hand (or with your AI tool), "
                              "then run rehash. Use --replace only if you want to throw your changes away.")
                        return 1
                    if not owned and not args.replace:
                        print(f"'{rel_ours}' already exists and is not borrowed code. Choose another destination, or use --replace.")
                        return 1
            for item, rel_theirs, rel_ours in pairs:
                dest = project / rel_ours
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(item, dest)
                files.append({"path": rel_ours, "from": rel_theirs, "sha256": sha256(dest)})
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    tier = int(report.get("tier") or 2)
    controls = args.controls or ""
    if args.accept_stop:
        controls = (controls + "; " if controls else "") + f"Stop findings accepted: {args.accept_stop}"
    comp = {
        "name": name, "source": source, "how_used": how, "version": report.get("ref", ""), "commit": commit,
        "licence": report.get("licence", {}).get("id", ""), "tier": tier, "decision": args.decision,
        "controls": controls, "reviewed_by": args.reviewed_by, "reviewed_on": today,
        "next_review": add_months(today, args.next_review_months or REVIEW_MONTHS.get(tier, 12)),
        "report": report.get("report", ""), "watch": args.decision != "reject" and not args.no_watch and how != "idea",
        "skill_dir": skill_dir or (existing or {}).get("skill_dir", ""),
        "installed_to": args.installed_to or (existing or {}).get("installed_to", ""),
        "locally_modified": False, "notes": (existing or {}).get("notes", ""),
        "files": files,
    }
    if existing and existing.get("commit") and existing["commit"] != commit:
        comp["previous_commit"] = existing["commit"]
    data["component"] = [c for c in data["component"] if c["name"] != name] + [comp]
    save(project, data)

    print(f"Recorded {name}: {args.decision}, tier {tier}, licence {comp['licence'] or 'unknown'}, commit {commit[:12] or 'n/a'}.")
    for f in files:
        print(f"  copied {f['from']} -> {f['path']}")
    if args.decision != "reject":
        print(f"Next review due {comp['next_review']}. {'Watched for updates weekly.' if comp['watch'] else 'Not watched for updates.'}")
        print("Commit the register and the copied files together so the Borrowed code check has the fingerprints.")
    return 0


# --------------------------------------------------------------------------- verify, rehash, install, status

def cmd_verify(args) -> int:
    project = Path(args.project).resolve()
    if not (project / REGISTER).exists():
        emit("## Borrowed code check: PASS\n\nNo borrowed code is recorded in this project.")
        return 0
    try:
        data = load(project)
    except tomllib.TOMLDecodeError as exc:
        emit(f"## Borrowed code check: FAIL\n\nThe register {REGISTER} is not valid: {exc}")
        return 1
    problems, checked = [], 0
    names = set()
    for comp in data["component"]:
        name = comp.get("name", "?")
        if name in names:
            problems.append(f"**{name}** is recorded twice")
        names.add(name)
        if comp.get("decision") not in DECISIONS:
            problems.append(f"**{name}**: decision must be one of {', '.join(DECISIONS)}")
        if comp.get("how_used") not in intake.HOW_USED:
            problems.append(f"**{name}**: how_used must be one of {', '.join(intake.HOW_USED)}")
        if comp.get("decision") != "reject" and comp.get("how_used") != "idea" and not SHA.match(comp.get("commit", "")):
            problems.append(f"**{name}**: not pinned to an exact 40 character commit")
        if comp.get("decision") == "reject" and comp.get("files"):
            problems.append(f"**{name}** was rejected but files from it are recorded in the project")
        for f in comp.get("files", []):
            checked += 1
            try:
                path = resolve_inside(project, f["path"])
            except ValueError as exc:
                problems.append(f"**{name}**: {exc}")
                continue
            if not path.is_file():
                problems.append(f"**{name}**: `{f['path']}` is missing")
            elif sha256(path) != f.get("sha256"):
                problems.append(f"**{name}**: `{f['path']}` has changed since it was approved")
        if args.local and comp.get("installed_to") and comp.get("skill_dir"):
            base = Path(os.path.expanduser(comp["installed_to"]))
            for f in comp.get("files", []):
                if not f["path"].startswith(comp["skill_dir"] + "/"):
                    continue
                installed = base / f["path"][len(comp["skill_dir"]) + 1:]
                if not installed.is_file():
                    problems.append(f"**{name}**: installed copy is missing `{installed}`")
                elif sha256(installed) != f["sha256"]:
                    problems.append(f"**{name}**: the installed copy at `{installed}` differs from the approved copy. "
                                    "A plugin manager may have updated it, or it was edited. Reinstall with `thirdparty.py install`")
    count = len(data["component"])
    if problems:
        emit("\n".join([
            f"## Borrowed code check: FAIL ({len(problems)} problem(s))", "",
            "Borrowed code no longer matches what you approved. (AC09 Coming in through a dependency)", "",
            *[f"- {p}" for p in problems], "",
            "If you changed a borrowed file on purpose, record it with "
            "`python3 secure-build/scripts/thirdparty.py rehash --name NAME --reason \"why\"`. "
            "If you did not, find out who or what changed it before going further.",
        ]))
        return 1
    emit(f"## Borrowed code check: PASS\n\n{count} borrowed component(s), {checked} file(s), all match their approved fingerprints.")
    return 0


def find(data: dict, name: str) -> dict:
    comp = next((c for c in data["component"] if c["name"] == name), None)
    if not comp:
        raise SystemExit(f"No component called '{name}' in {REGISTER}.")
    return comp


def cmd_rehash(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    comp = find(data, args.name)
    changed = []
    for f in comp.get("files", []):
        path = resolve_inside(project, f["path"])
        if not path.is_file():
            print(f"`{f['path']}` is missing. Remove it from the register by hand if that is intended.")
            return 1
        new = sha256(path)
        if new != f["sha256"]:
            changed.append(f["path"])
            f["sha256"] = new
    if not changed:
        print("Nothing has changed. No update needed.")
        return 0
    note = f"{dt.date.today().isoformat()}: customised {', '.join(changed)} ({args.reason})"
    comp["notes"] = (comp.get("notes", "") + " | " if comp.get("notes") else "") + note
    comp["locally_modified"] = True
    save(project, data)
    print(f"Recorded your changes to {len(changed)} file(s) in {args.name}. Future updates to these files will need merging by hand.")
    return 0


def cmd_install(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    comp = find(data, args.name)
    if comp.get("how_used") != "skill" or not comp.get("skill_dir") or not comp.get("installed_to"):
        print("Only skills with skill_dir and installed_to recorded can be installed this way.")
        return 1
    if comp.get("decision") == "reject":
        print("This component was rejected.")
        return 1
    for f in comp.get("files", []):
        if sha256(project / f["path"]) != f["sha256"]:
            print(f"`{f['path']}` does not match its approved fingerprint. Not installing.")
            return 1
    base = Path(os.path.expanduser(comp["installed_to"]))
    for f in comp.get("files", []):
        if f["path"].startswith(comp["skill_dir"] + "/"):
            dest = base / f["path"][len(comp["skill_dir"]) + 1:]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project / f["path"], dest)
    print(f"Installed the approved copy of {args.name} to {base}.")
    return 0


def cmd_status(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    today = dt.date.today()
    if not data["component"]:
        print("No borrowed code recorded.")
        return 0
    rows = ["| Name | How used | Version | Licence | Decision | Next review | Watched |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for c in data["component"]:
        due = c.get("next_review")
        overdue = isinstance(due, dt.date) and due <= today and c.get("decision") != "reject"
        rows.append(f"| {c['name']} | {c.get('how_used')} | {c.get('version') or c.get('commit', '')[:7]} | {c.get('licence', '')} | "
                    f"{c.get('decision')} | {due}{' **OVERDUE**' if overdue else ''} | {'yes' if c.get('watch') else 'no'} |")
    print("\n".join(rows))
    return 0


# --------------------------------------------------------------------------- watch

VERSION_TAG = re.compile(r"^v?(\d+(?:\.\d+){0,3})$")


def latest_release(url: str) -> tuple[str, str]:
    """Return (label, commit) for the newest stable version tag, or the default branch if there are no tags."""
    out = intake.git("ls-remote", "--tags", url)
    tags: dict[str, str] = {}
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        name = ref.removeprefix("refs/tags/")
        peeled = name.endswith("^{}")
        name = name.removesuffix("^{}")
        if VERSION_TAG.match(name) and (peeled or name not in tags):
            tags[name] = sha
    if tags:
        best = max(tags, key=lambda n: tuple(int(x) for x in VERSION_TAG.match(n).group(1).split(".")))
        return best, tags[best]
    head = intake.git("ls-remote", url, "HEAD").split("\t")[0]
    return "default branch", head


def added_lines(diff: str) -> dict[str, list[str]]:
    files: dict[str, list[str]] = {}
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
            if current is not None:
                files.setdefault(current, [])
        elif line.startswith("+") and current is not None and not line.startswith("+++"):
            files[current].append(line[1:])
    return files


def examine_update(comp: dict, label: str, new: str, cooldown: int, today: dt.date) -> dict:
    url, old = comp["source"], comp["commit"]
    workdir = Path(tempfile.mkdtemp(prefix="secure-build-watch-"))
    try:
        intake.git("init", "-q", str(workdir))
        intake.git("fetch", "-q", "--depth", "1", "--no-tags", url, old, cwd=workdir)
        intake.git("fetch", "-q", "--depth", "1", "--no-tags", url, new, cwd=workdir)
        date = intake.git("log", "-1", "--format=%cI", new, cwd=workdir)
        released = dt.datetime.fromisoformat(date).date()
        names = intake.git("diff", "--name-status", "--no-renames", old, new, cwd=workdir).splitlines()
        used = [f["from"] for f in comp.get("files", []) if not f["path"].startswith("third-party/licences/")]
        used_changes = []
        for line in names:
            status, _, path = line.partition("\t")
            if path in used:
                stat = intake.git("diff", "--numstat", old, new, "--", path, cwd=workdir).split("\t")
                used_changes.append((path, status, stat[0] if len(stat) > 1 else "?", stat[1] if len(stat) > 1 else "?"))
        probe = intake.Result(name=comp["name"], source=url, ref=label, commit=new, commit_date=date, committer="",
                              how=comp.get("how_used", "files"), client=False, fetched_on=today.isoformat())
        changed_paths = [line.partition("\t")[2] for line in names if not line.startswith("D")]
        for path in changed_paths:
            content = intake.git("show", f"{new}:{path}", cwd=workdir, check=False)
            before = len(probe.findings)
            intake.check_auto_run(probe, path, content)
            probe.findings = probe.findings[:before] + [f for f in probe.findings[before:] if f.category == "Runs automatically"]
        diff = intake.git("diff", "-U0", "--no-color", old, new, "--", *changed_paths, cwd=workdir, check=False) if changed_paths else ""
        for path, lines in added_lines(diff).items():
            intake.check_content(probe, path, "\n".join(lines))
        warnings = [f for f in probe.findings if f.level in ("stop", "high") or f.category == "Runs automatically"]
        licence_files = [p for p in changed_paths if re.match(r"(LICEN[CS]E|COPYING|NOTICE)", p.rsplit("/", 1)[-1], re.I) and "/" not in p]
        new_licence = ""
        if licence_files or any(line.startswith("D") and re.search(r"LICEN[CS]E|COPYING", line, re.I) for line in names):
            text = "\n".join(intake.git("show", f"{new}:{p}", cwd=workdir, check=False) for p in licence_files)
            new_licence = next((lid for lid, _, rx in intake.LICENCES if rx.search(text)), "None or unrecognised")
        return {"released": released, "age": (today - released).days, "ready": (today - released).days >= cooldown,
                "total_changed": len(names), "used_changes": used_changes, "warnings": warnings,
                "licence_changed": bool(new_licence) and new_licence != comp.get("licence"), "new_licence": new_licence}
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def update_issue(comp: dict, label: str, new: str, info: dict, cooldown: int) -> dict:
    name, version = comp["name"], safe_version(label)
    lines = [
        MARKER.format(f"update:{name}"),
        f"## {name}: a newer version is available",
        "",
        "**Nothing has changed in your project.** You are still on the version you approved, and you stay on it until you approve an update.",
        "",
        "| | |",
        "| --- | --- |",
        f"| What it is | {safe_text(comp['source'], 150)} |",
        f"| How you use it | {intake.HOW_USED.get(comp.get('how_used'), comp.get('how_used'))} |",
        f"| Your approved version | `{safe_version(comp.get('version') or '')}` at commit `{comp['commit'][:12]}` |",
        f"| Newest version | `{version}` at commit `{new[:12]}` |",
        f"| Released | {info['released']} ({info['age']} days ago, past the {cooldown} day cooling off period) |",
        f"| Files changed in their repository | {info['total_changed']} |",
        "",
    ]
    if comp.get("how_used") in ("files", "skill"):
        if info["used_changes"]:
            lines += ["### Changes to the files you use", "", "| File | Change | Lines added | Lines removed |", "| --- | --- | --- | --- |"]
            labels = {"M": "changed", "D": "**deleted**", "A": "added"}
            for path, status, plus, minus in info["used_changes"]:
                lines.append(f"| `{safe_text(path, 90)}` | {labels.get(status[:1], status)} | {plus} | {minus} |")
            if comp.get("locally_modified"):
                lines += ["", "You customised some of these files, so the update will need merging rather than copying over."]
        else:
            lines += ["None of the files you copied have changed. You can update the record to the new version, or simply close this issue."]
        lines.append("")
    if info["licence_changed"]:
        lines += [f"### Licence changed", "", f"**The licence appears to have changed from {comp.get('licence')} to {safe_text(info['new_licence'], 40)}.** "
                  "Check it before adopting anything from the new version, especially for client work.", ""]
    if info["warnings"]:
        lines += ["### Warning signs anywhere in the new version", "",
                  "The check found these in new or changed files across their repository, not only the files you use. "
                  "They need a close look before anything is adopted:", "",
                  "| Level | File | What |", "| --- | --- | --- |"]
        for f in info["warnings"][:25]:
            lines.append(f"| {intake.LEVEL_LABEL[f.level]} | `{safe_text(f.path, 80)}` | {safe_text(f.what, 120)} |")
        lines.append("")
    lines += [
        "### What to do",
        "",
        f"- [ ] In Claude Code, inside this project, say: *Use the secure-build-intake skill to review the {name} update*",
        "- [ ] Read the plain language summary it gives you and decide",
        "- [ ] If you approve, it updates the files and the register on a branch so the checks run before anything merges",
        "",
        "Not interested? Close this issue. Nothing changes and you stay on your approved version. "
        "A newer release later will open a fresh issue.",
    ]
    return {"key": f"update:{name}", "title": f"Review needed: {name} has a newer version ({version})", "body": "\n".join(lines) + "\n"}


def cmd_watch(args) -> int:
    project = Path(args.project).resolve()
    data = load(project)
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    cooldown = int(data["settings"].get("cooldown_days", 14))
    issues, summary = [], []
    for comp in data["component"]:
        if args.name and comp["name"] != args.name:
            continue
        if not comp.get("watch") or comp.get("decision") == "reject" or not SHA.match(comp.get("commit", "")):
            continue
        name = comp["name"]
        try:
            label, new = latest_release(intake.validate_url(comp["source"]))
        except RuntimeError as exc:
            summary.append(f"| {name} | Could not reach the original | {safe_text(exc, 80)} |")
            issues.append({"key": f"unreachable:{name}", "title": f"Check needed: cannot reach the original of {name}",
                           "body": MARKER.format(f"unreachable:{name}") + f"\n## {name}: the original could not be reached\n\n"
                           f"Source: {safe_text(comp['source'], 150)}\n\nIt may have been deleted, made private, renamed or moved to a new owner. "
                           "Your approved copy is unaffected. Find out what happened before relying on it further: a repository that "
                           "changes hands is a known route for supply chain attacks.\n"})
            continue
        if new == comp["commit"]:
            summary.append(f"| {name} | Up to date | `{safe_version(label)}` |")
            continue
        try:
            info = examine_update(comp, label, new, cooldown, today)
        except RuntimeError:
            summary.append(f"| {name} | **Approved version no longer in the original** | Issue opened |")
            issues.append({"key": f"unreachable:{name}", "title": f"Check needed: your approved version of {name} has disappeared from the original",
                           "body": MARKER.format(f"unreachable:{name}") + f"\n## {name}: your approved commit is no longer in the original\n\n"
                           f"Source: {safe_text(comp['source'], 150)}\n\nThe owner has rewritten their history or removed that version. "
                           "That is unusual and sometimes a sign of a compromised repository. Your approved copy in this project is unaffected. "
                           "Do not adopt anything new from this source until you know why.\n"})
            continue
        if not info["ready"]:
            wait = info["released"] + dt.timedelta(days=cooldown)
            summary.append(f"| {name} | Newer version `{safe_version(label)}`, too new | Released {info['released']}, will be raised after {wait} |")
            continue
        flags = (" with warning signs" if info["warnings"] else "") + (", licence changed" if info["licence_changed"] else "")
        summary.append(f"| {name} | **Review needed**: `{safe_version(label)}`{flags} | Issue opened or updated |")
        issues.append(update_issue(comp, label, new, info, cooldown))
    due = [c for c in data["component"] if c.get("decision") != "reject" and isinstance(c.get("next_review"), dt.date) and c["next_review"] <= today]
    if due:
        issues.append({"key": "reviews-due", "title": f"Reviews due: {len(due)} borrowed component(s)",
                       "body": MARKER.format("reviews-due") + "\n## Scheduled reviews are due\n\n"
                       "Your vetting workflow sets a review date for everything borrowed. These have reached it:\n\n"
                       + "\n".join(f"- [ ] **{c['name']}** (tier {c.get('tier')}, due {c['next_review']})" for c in due)
                       + "\n\nFor each one, ask Claude Code to *use the secure-build-intake skill to review NAME again*. "
                       "It reruns the check on your approved version and sets the next review date.\n"})
    emit("\n".join(["## Borrowed code watch", "", "| Component | Status | Detail |", "| --- | --- | --- |", *summary]) if summary
         else "## Borrowed code watch\n\nNothing is being watched in this project.")
    if args.issues_dir:
        out = Path(args.issues_dir)
        out.mkdir(parents=True, exist_ok=True)
        notify = data["settings"].get("notify", "")
        if notify and not re.fullmatch(r"@[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(/[A-Za-z0-9._-]+)?", notify):
            notify = ""
        for issue in issues:
            if notify:
                issue["body"] += f"\n{notify}\n"
            (out / (re.sub(r"[^A-Za-z0-9._-]", "_", issue["key"]) + ".json")).write_text(json.dumps(issue), encoding="utf-8")
        (out / "_active_keys.json").write_text(json.dumps([i["key"] for i in issues]), encoding="utf-8")
    return 0


# --------------------------------------------------------------------------- publish issues

def gh(*args: str, check: bool = True) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip())
    return proc.stdout


def cmd_publish(args) -> int:
    folder = Path(args.folder)
    keys_file = folder / "_active_keys.json"
    if not keys_file.exists():
        print("No watch results to publish.")
        return 0
    active = set(json.loads(keys_file.read_text()))
    gh("label", "create", "secure-build", "--color", "B60205", "--description", "Raised by the secure build framework", "--force", check=False)
    existing = json.loads(gh("issue", "list", "--label", "secure-build", "--state", "open", "--limit", "200", "--json", "number,title,body") or "[]")
    by_key = {}
    for item in existing:
        match = re.search(r"<!-- secure-build-key: (\S+) -->", item.get("body") or "")
        if match:
            by_key[match.group(1)] = item
    for path in sorted(folder.glob("*.json")):
        if path.name == "_active_keys.json":
            continue
        issue = json.loads(path.read_text())
        body_file = folder / (path.stem + ".body.md")
        body_file.write_text(issue["body"], encoding="utf-8")
        current = by_key.get(issue["key"])
        if current:
            if (current.get("body") or "").strip() != issue["body"].strip() or current.get("title") != issue["title"]:
                gh("issue", "edit", str(current["number"]), "--title", issue["title"], "--body-file", str(body_file))
                print(f"Updated issue #{current['number']}: {issue['title']}")
        else:
            gh("issue", "create", "--title", issue["title"], "--body-file", str(body_file), "--label", "secure-build")
            print(f"Opened issue: {issue['title']}")
    for key, item in by_key.items():
        if key not in active and (key.startswith(("update:", "unreachable:")) or key == "reviews-due"):
            gh("issue", "close", str(item["number"]), "--comment", "Resolved: this no longer applies (up to date, reviewed, or removed). Closed by the weekly check.")
            print(f"Closed issue #{item['number']}")
    return 0


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=str(DEFAULT_PROJECT), help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("adopt", help="record a reviewed component and copy the files you chose")
    p.add_argument("--report", required=True, help="the .json file the intake check wrote next to its report")
    p.add_argument("--file", action="append", default=[], help="THEIRS or THEIRS:OURS. A file or folder in their repository, and where it goes in yours")
    p.add_argument("--decision", required=True, choices=DECISIONS)
    p.add_argument("--reviewed-by", required=True)
    p.add_argument("--controls", default="", help="any extra controls you are applying")
    p.add_argument("--accept-stop", default="", help="only if you have checked every Stop finding: why each is harmless")
    p.add_argument("--installed-to", default="", help="for skills: where it is installed, e.g. ~/.claude/skills/NAME")
    p.add_argument("--next-review-months", type=int)
    p.add_argument("--no-watch", action="store_true")
    p.add_argument("--replace", action="store_true", help="overwrite existing files at the destination")
    p.add_argument("--today", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_adopt)

    p = sub.add_parser("verify", help="tamper check against the approved fingerprints")
    p.add_argument("--local", action="store_true", help="also check installed skill copies on this computer")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("rehash", help="accept your own deliberate changes to borrowed files")
    p.add_argument("--name", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_rehash)

    p = sub.add_parser("install", help="install an approved skill from the repository")
    p.add_argument("--name", required=True)
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("status", help="list everything borrowed")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("watch", help="look for newer versions of each original")
    p.add_argument("--name")
    p.add_argument("--issues-dir")
    p.add_argument("--today", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("publish-issues", help="open, update or close GitHub issues from watch results")
    p.add_argument("folder")
    p.set_defaults(func=cmd_publish)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
