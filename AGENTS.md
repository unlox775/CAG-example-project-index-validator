# Agent Instructions: Project Index Validator with CAG

This file describes how an agent should operate this repository.

## Core Goal

Run the project index validator. When a validation gate fails, fix the index or project files and rerun until the gate passes.

## Composite Agentic Gate

The validator enforces a single gate with multiple condition types:

- **MISSING_INDEX_ENTRY** — Project exists on disk but not in `project-index.md`. Add a `### \`path\`` section with Status and Last updated.
- **AGGREGATOR_INDEX_ENTRY** — Aggregator directory incorrectly indexed as a project. Remove aggregator entry.
- **ORPHAN_INDEX_ENTRY** — Catalog entry no longer maps to a real directory. Remove stale entry or recreate directory.
- **MISSING_README** — Project has no `README.md`. Add `README.md` in that project folder.
- **INCOMPLETE_SECTION_MISMATCH** — Incomplete-project section does not match non-green statuses. Add/remove entries so `## Incomplete Projects` matches.
- **STALE_LAST_UPDATED** — `Last updated` lags latest git commit. Update date line in `project-index.md`.

## Gate Handling Procedure (Mandatory)

When you see output containing `❌ VALIDATION ERROR:` and `🔧 AI AGENT HELPER --> FIX REQUIRED:`, do the following:

1. Read the failing criteria and Top 5 Issues to Fix from the gate output.
2. Edit the mutation target(s) indicated: `project-index.md`, `project-index-structure.json`, or add/fix `README.md` in the affected project folder.
3. Rerun the exact command shown in the gate output (usually `python3 project_index_report.py`).
4. Repeat until the script exits successfully (exit 0).

## Commands

```bash
python3 project_index_report.py
```

Or via Make:

```bash
make validate-project-index
make agent-validate-project-index   # runs inside Codex
```

## Expected Success Signals

- Command exits 0.
- No `❌ VALIDATION ERROR` in output.
- Gate output (if any) shows `Then rerun this validation to verify fixes:` — rerun until pass.
