#!/usr/bin/env python3
"""
Generate a project coverage report by combining project-index-structure.json with project-index.md.

The script:
1. Loads the JSON rules that describe which directories contain projects (and how deep to look).
2. Walks the repo to discover real project directories.
3. Parses project-index.md to see which projects are already documented (and captures status/last-updated lines).
4. Compares the two lists and reports on:
   - Missing index entries
   - Index entries that no longer map to a real project directory
   - Entries whose recorded "Last updated" date lags behind the latest git commit date (advisory by default)
   - Projects that are missing a README

Run this after editing either the JSON or the Markdown index to ensure everything stays in sync.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = REPO_ROOT / "project-index-structure.json"
DEFAULT_INDEX = REPO_ROOT / "project-index.md"

DIR_BLOCKLIST = {".git", ".hg", ".svn", ".DS_Store", "__pycache__", "node_modules", ".mypy_cache"}
NAME_BLOCKLIST = {"data", "docs", "results", "logs", "scripts", "tests", "tmp", "archive", ".git", "__pycache__"}

HEADING_RE = re.compile(r"^###\s+`?([^`]+)`?")
LAST_UPDATED_RE = re.compile(r"\*\*Last updated:\*\*\s*([0-9]{4}-[0-9]{2}-[0-9]{2})")

# Validator behavior flags (set from CLI)
ENFORCE_LAST_UPDATED = False
ALLOW_MTIME_FALLBACK = False


@dataclasses.dataclass
class Rule:
    path: str
    project_depth: Optional[int] = None
    exclude: bool = False
    description: Optional[str] = None


@dataclasses.dataclass
class ProjectMeta:
    path: str
    abs_path: Path
    last_change_date: Optional[dt.date]
    last_change_source: str  # "git" | "mtime" | "none"
    has_readme: bool
    source_rule: str


STATUS_RE = re.compile(r"^\*\*Status:\*\*\s*([^\s]+)\s*(.*)$")


@dataclasses.dataclass
class IndexEntry:
    path: str
    status_line: Optional[str]
    status_icon: Optional[str]
    status_text: Optional[str]
    is_complete: bool = False
    last_updated: Optional[dt.date] = None


SUBMODULE_INIT_STATE: Dict[str, bool] = {}


def load_submodule_init_state() -> Dict[str, bool]:
    """
    Return a map of submodule path -> initialized?

    If a submodule is not initialized in the current checkout, its working tree is often empty,
    so README checks should not fail the entire index validation.
    """
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "submodule", "status", "--recursive"],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except OSError:
        return {}

    out = (completed.stdout or "").splitlines()
    state: Dict[str, bool] = {}
    for line in out:
        line = line.rstrip()
        if not line:
            continue
        flag = line[0]
        parts = line.split()
        if len(parts) < 2:
            continue
        sub_path = parts[1].strip().rstrip("/")
        # '-' means not initialized.
        state[sub_path] = flag != "-"
    return state


def is_under_uninitialized_submodule(rel_path: str) -> bool:
    rel = rel_path.rstrip("/")
    for sub_path, initialized in SUBMODULE_INIT_STATE.items():
        if initialized:
            continue
        if rel == sub_path or rel.startswith(sub_path + "/"):
            return True
    return False


def load_rules(config_path: Path) -> Dict[str, Rule]:
    with config_path.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    rules: Dict[str, Rule] = {}
    for raw_path, data in payload.items():
        path = raw_path.strip().rstrip("/")
        rule = Rule(
            path=path,
            project_depth=data.get("project_depth"),
            exclude=bool(data.get("exclude", False)),
            description=data.get("description"),
        )
        rules[path] = rule
    return rules


def normalize_path(path: Path) -> str:
    rel = path.relative_to(REPO_ROOT).as_posix()
    return rel.rstrip("/")


def iter_projects_for_rule(rule: Rule, rules: Dict[str, Rule]) -> Iterator[ProjectMeta]:
    base = REPO_ROOT / rule.path
    if rule.exclude:
        return
    if not base.exists():
        print(f"[warn] Missing path for rule '{rule.path}'", file=sys.stderr)
        return
    if rule.project_depth is None:
        return
    if rule.project_depth == -1:
        yield build_project_meta(rule.path, base, rule.path)
        return

    def recurse(current_path: Path, rel_path: str, depth_left: int) -> Iterator[ProjectMeta]:
        if not current_path.exists():
            return
        try:
            children = sorted(p for p in current_path.iterdir() if p.is_dir())
        except PermissionError:
            return
        for child in children:
            name = child.name
            if name in DIR_BLOCKLIST:
                continue
            child_rel = f"{rel_path}/{name}" if rel_path else name
            child_rule = rules.get(child_rel.rstrip("/"))
            if child_rule:
                # Skip anything with its own rule (it will be handled separately),
                # or explicitly excluded entries.
                if child_rule.exclude or child_rule.project_depth is not None:
                    continue
            if depth_left == 0:
                if name in NAME_BLOCKLIST:
                    continue
                yield build_project_meta(child_rel, child, rule.path)
            else:
                yield from recurse(child, child_rel, depth_left - 1)

    yield from recurse(base, rule.path, rule.project_depth)


def build_project_meta(rel_path: str, abs_path: Path, source_rule: str) -> ProjectMeta:
    latest_date, source = find_latest_change_date(abs_path, rel_path.rstrip("/"))
    has_readme = (abs_path / "README.md").exists()
    if not has_readme and is_under_uninitialized_submodule(rel_path):
        has_readme = True
    return ProjectMeta(
        path=rel_path.rstrip("/"),
        abs_path=abs_path,
        last_change_date=latest_date,
        last_change_source=source,
        has_readme=has_readme,
        source_rule=source_rule,
    )


def find_latest_mtime(path: Path) -> Optional[dt.datetime]:
    latest: Optional[float] = None
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in DIR_BLOCKLIST]
        for fname in files:
            if fname.startswith("."):
                continue
            full = Path(root) / fname
            try:
                mtime = full.stat().st_mtime
            except FileNotFoundError:
                continue
            if latest is None or mtime > latest:
                latest = mtime
    if latest is None:
        return None
    return dt.datetime.fromtimestamp(latest)


def git_last_commit_date(rel_path: str) -> Optional[dt.date]:
    """
    Return the last git commit date (YYYY-MM-DD) that affected rel_path.

    Notes:
    - This uses committed history only (ignores uncommitted working tree changes).
    - If the path is untracked or git isn't available, returns None.
    """
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "log", "-1", "--format=%cs", "--", rel_path],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except OSError:
        return None

    out = (completed.stdout or "").strip()
    if not out:
        return None
    try:
        return dt.datetime.strptime(out, "%Y-%m-%d").date()
    except ValueError:
        return None


def find_latest_change_date(path: Path, rel_path: str) -> Tuple[Optional[dt.date], str]:
    """
    Prefer git last-commit date for the project directory.

    By default this does NOT use filesystem mtimes, because a fresh checkout can update mtimes
    and create false "stale last updated" reports. Enable mtime fallback explicitly via CLI.
    """
    git_date = git_last_commit_date(rel_path)
    if git_date:
        return git_date, "git"
    if ALLOW_MTIME_FALLBACK:
        mtime = find_latest_mtime(path)
        if mtime:
            return mtime.date(), "mtime"
    return None, "none"


def discover_projects(rules: Dict[str, Rule]) -> Dict[str, ProjectMeta]:
    projects: Dict[str, ProjectMeta] = {}
    for path, rule in rules.items():
        if rule.exclude:
            continue
        if rule.project_depth is None:
            continue
        for project in iter_projects_for_rule(rule, rules):
            projects.setdefault(project.path, project)
    return projects


def parse_index(index_path: Path) -> Dict[str, IndexEntry]:
    entries: Dict[str, IndexEntry] = {}
    current_path: Optional[str] = None
    with index_path.open(encoding="utf-8") as fh:
        for line in fh:
            heading = HEADING_RE.match(line.strip())
            if heading:
                rel = heading.group(1).strip().rstrip("/")
                entries[rel] = IndexEntry(path=rel, status_line=None, status_icon=None, status_text=None, is_complete=False)
                current_path = rel
                continue
            if not current_path:
                continue
            stripped = line.strip()
            if stripped.startswith("**Status:**"):
                entries[current_path].status_line = stripped[len("**Status:**") :].strip()
                match = STATUS_RE.match(stripped)
                if match:
                    icon, text = match.groups()
                    entries[current_path].status_icon = icon
                    entries[current_path].status_text = text.strip()
                    entries[current_path].is_complete = icon == "🟢"
                else:
                    entries[current_path].status_icon = None
                    entries[current_path].status_text = entries[current_path].status_line
                    entries[current_path].is_complete = False
            elif stripped.startswith("**Last updated:**"):
                match = LAST_UPDATED_RE.search(stripped)
                if match:
                    try:
                        entries[current_path].last_updated = dt.datetime.strptime(match.group(1), "%Y-%m-%d").date()
                    except ValueError:
                        pass
    return entries


def parse_incomplete_section(index_path: Path) -> Dict[str, str]:
    entries: Dict[str, str] = {}
    lines = index_path.read_text(encoding="utf-8").splitlines()
    in_section = False
    for line in lines:
        if line.startswith("## "):
            in_section = line.strip().lower() == "## incomplete projects"
            continue
        if not in_section:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("## "):
            break
        if not stripped.startswith("-"):
            continue
        match = re.match(r"^-\s*`([^`]+)`\s*[—-]\s*(.+)$", stripped)
        if match:
            path, note = match.groups()
            entries[path.strip()] = note.strip()
    return entries


def build_rerun_command(
    args: argparse.Namespace,
    *,
    force_enforce_last_updated: bool = False,
) -> str:
    cmd: List[str] = ["python3", Path(__file__).name]
    if args.config != DEFAULT_CONFIG:
        cmd.extend(["--config", str(args.config)])
    if args.index != DEFAULT_INDEX:
        cmd.extend(["--index", str(args.index)])
    if args.allow_mtime_fallback:
        cmd.append("--allow-mtime-fallback")
    if args.enforce_last_updated or force_enforce_last_updated:
        cmd.append("--enforce-last-updated")
    return " ".join(shlex.quote(part) for part in cmd)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Validate that project-index.md stays aligned with project-index-structure.json "
            "and real project directories."
        ),
        epilog=(
            "Examples:\n"
            "  python3 project_index_report.py\n"
            "  python3 project_index_report.py --enforce-last-updated\n"
            "  python3 project_index_report.py --config ./project-index-structure.json --index ./project-index.md"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to project-index-structure.json")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX, help="Path to project-index.md")
    parser.add_argument(
        "--enforce-last-updated",
        action="store_true",
        help="Treat stale 'Last updated' lines as validation errors (default: warn only).",
    )
    parser.add_argument(
        "--allow-mtime-fallback",
        action="store_true",
        help="If git history is unavailable for a path, fall back to filesystem mtimes (default: off).",
    )
    args = parser.parse_args()

    global ENFORCE_LAST_UPDATED, ALLOW_MTIME_FALLBACK
    ENFORCE_LAST_UPDATED = bool(args.enforce_last_updated)
    ALLOW_MTIME_FALLBACK = bool(args.allow_mtime_fallback)

    global SUBMODULE_INIT_STATE
    SUBMODULE_INIT_STATE = load_submodule_init_state()
    rerun_command = build_rerun_command(args)

    rules = load_rules(args.config)
    projects = discover_projects(rules)
    index_entries = parse_index(args.index)
    incomplete_section = parse_incomplete_section(args.index)

    project_paths = set(projects.keys())
    index_paths = set(index_entries.keys())

    missing = sorted(project_paths - index_paths)
    orphans = []
    aggregator_entries = []  # Entries that are aggregators (shouldn't be in index)
    for path in sorted(index_paths - project_paths):
        rule = rules.get(path)
        if rule and rule.project_depth is not None and rule.project_depth >= 0:
            # This is an aggregator directory - it shouldn't be in the index
            aggregator_entries.append(path)
            continue
        orphans.append(path)
    
    # Also check entries that ARE in projects but have aggregator rules
    for path in sorted(index_paths & project_paths):
        rule = rules.get(path)
        if rule and rule.project_depth is not None and rule.project_depth >= 0:
            # This directory exists but has an aggregator rule - it shouldn't be indexed
            aggregator_entries.append(path)

    stale: List[Tuple[str, dt.date, dt.date]] = []
    for path, entry in index_entries.items():
        proj = projects.get(path)
        if not proj or not entry.last_updated or not proj.last_change_date:
            continue
        project_date = proj.last_change_date
        if project_date > entry.last_updated:
            stale.append((path, entry.last_updated, project_date))

    no_readme = sorted(path for path, proj in projects.items() if not proj.has_readme)
    incomplete_paths = sorted(path for path, entry in index_entries.items() if not entry.is_complete)
    recorded_incomplete = sorted(incomplete_section.keys())

    # Collect all actionable errors
    errors: List[Tuple[str, str, List[str]]] = []  # (error_type, description, items)

    if missing:
        errors.append((
            "MISSING_INDEX_ENTRY",
            "Projects discovered in filesystem but missing from project-index.md",
            [f"{path} (last change: {projects[path].last_change_date.isoformat() if projects[path].last_change_date else 'unknown'})" for path in missing[:5]]
        ))

    if aggregator_entries:
        errors.append((
            "AGGREGATOR_INDEX_ENTRY",
            "Index entries for aggregator directories (these should only list their children, not themselves)",
            sorted(aggregator_entries)[:5]
        ))

    if orphans:
        errors.append((
            "ORPHAN_INDEX_ENTRY",
            "Index entries without a backing directory",
            orphans[:5]
        ))

    if stale:
        if ENFORCE_LAST_UPDATED:
            errors.append((
                "STALE_LAST_UPDATED",
                "Entries whose recorded 'Last updated' is older than the latest git commit date",
                [
                    f"{path}: index {recorded.isoformat()} vs git {actual.isoformat()} (source: {projects[path].last_change_source})"
                    for path, recorded, actual in stale[:5]
                ],
            ))

    if no_readme:
        errors.append((
            "MISSING_README",
            "Projects missing README.md",
            no_readme[:5]
        ))

    expected = set(incomplete_paths)
    recorded = set(incomplete_section.keys())
    if expected != recorded:
        missing_in_section = expected - recorded
        extra_in_section = recorded - expected
        if missing_in_section:
            errors.append((
                "INCOMPLETE_SECTION_MISMATCH",
                "Projects marked incomplete but missing from 'Incomplete Projects' section",
                sorted(missing_in_section)[:5]
            ))
        if extra_in_section:
            errors.append((
                "INCOMPLETE_SECTION_EXTRA",
                "Projects listed as incomplete but status is green",
                sorted(extra_in_section)[:5]
            ))

    # Output only first 5 errors (AI agents fail on too-complex requests)
    if errors:
        print("## Top 5 Issues to Fix:\n")
        for i, (error_type, description, items) in enumerate(errors[:5], 1):
            print(f"### {i}. {description}")
            print(f"❌ VALIDATION ERROR: {error_type.lower().replace('_', ' ')}")
            for item in items:
                print(f"  - {item}")
            print()
            
            # Provide agentic instructions based on error type
            print("🔧 AI AGENT HELPER --> FIX REQUIRED:")
            if error_type == "MISSING_INDEX_ENTRY":
                print("Add entries to project-index.md for the above projects. Follow the existing format:")
                print("  - Add a `### project-path` heading")
                print("  - Include a **Status:** line (use 🟡 for in-progress, 🟢 for complete)")
                print("  - Include a **Last updated:** line with the project's latest git commit date")
                print("  - Add a brief description if needed")
            elif error_type == "AGGREGATOR_INDEX_ENTRY":
                print("Remove the above entries from project-index.md. These directories have project_depth >= 0 rules,")
                print("which means they are aggregators - only their children should be listed as projects, not the directory itself.")
            elif error_type == "ORPHAN_INDEX_ENTRY":
                print("Remove the above entries from project-index.md as they no longer have backing directories.")
            elif error_type == "STALE_LAST_UPDATED":
                print("Update the **Last updated:** line for the above projects in project-index.md to match the latest git commit date for that project.")
                print("Note: filesystem mtime fallback is disabled by default; enable it only when intentionally validating untracked worktrees.")
            elif error_type == "MISSING_README":
                print("Create README.md files for the above projects with purpose, scope, and current status.")
            elif error_type == "INCOMPLETE_SECTION_MISMATCH":
                print("Add the above projects to the 'Incomplete Projects' section in project-index.md.")
            elif error_type == "INCOMPLETE_SECTION_EXTRA":
                print("Remove the above projects from the 'Incomplete Projects' section in project-index.md, or update their status lines to reflect incomplete status.")
            
            print()
            print("Then rerun this validation to verify fixes:")
            print(f"  {rerun_command}")
            print()
        
        if len(errors) > 5:
            remaining = len(errors) - 5
            print(f"⚠️  Note: {remaining} more error type(s) will be shown after fixing the above issues.\n")
        
        sys.exit(1)
    else:
        if stale and not ENFORCE_LAST_UPDATED:
            print("## Advisory: stale 'Last updated' entries (not failing)\n")
            for path, recorded, actual in stale[:5]:
                src = projects[path].last_change_source if path in projects else "unknown"
                print(f"- {path}: index {recorded.isoformat()} vs git {actual.isoformat()} (source: {src})")
            remaining = len(stale) - 5
            if remaining > 0:
                print(f"- ... and {remaining} more")
            print()
            print("To enforce this check, rerun with:")
            print(f"  {build_rerun_command(args, force_enforce_last_updated=True)}\n")

        print("✅ All project index validations passed.\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
