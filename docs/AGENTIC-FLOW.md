# Agentic Flow: Project Index Validator

This file explains the deterministic pipeline and the agentic gates in this repository.

## Deterministic Core

`project_index_report.py` executes these deterministic steps:

1. Load discovery rules from `project-index-structure.json`.
2. Discover project directories from the filesystem.
3. Parse catalog entries from `project-index.md`.
4. Compare discovered projects vs documented projects.
5. Exit `0` on pass, exit `1` on gate failure.

## Gate Contract

A gate fires when any validation condition fails. Every gate output includes:

- `❌ VALIDATION ERROR: <type>`
- `🔧 AI AGENT HELPER --> FIX REQUIRED:` with mutation guidance
- `Then rerun this validation to verify fixes:` with exact command

Re-entry command (default):
```bash
python3 project_index_report.py
```

## Gate Types

### `MISSING_INDEX_ENTRY`
Condition: Project exists on disk but not in `project-index.md`.
Mutation: Add a `### \`path\`` section with `Status` and `Last updated`.

### `AGGREGATOR_INDEX_ENTRY`
Condition: A directory configured as an aggregator (`project_depth >= 0`) is listed as a project.
Mutation: Remove aggregator entry and keep only child project entries.

### `ORPHAN_INDEX_ENTRY`
Condition: Catalog entry no longer maps to a real directory.
Mutation: Remove stale entry or recreate the directory intentionally.

### `MISSING_README`
Condition: Discovered project has no `README.md`.
Mutation: Add `README.md` in that project folder.

### `INCOMPLETE_SECTION_MISMATCH` / `INCOMPLETE_SECTION_EXTRA`
Condition: Incomplete-project section does not match non-green statuses.
Mutation: Add/remove entries so `## Incomplete Projects` matches current status icons.

### `STALE_LAST_UPDATED` (optional enforcement)
Condition: `Last updated` in index lags latest git commit date.
Mutation: Update date line in `project-index.md`.

## Why This Is Composite Agentic

The pipeline is not just one prompt. It is a sequence of deterministic checks, each capable of emitting a gate with:

- A precise condition
- A bounded context payload (top issues + items)
- A concrete mutation target
- A deterministic re-entry command

That repeated mutate-and-rerun loop is the composite agentic pattern this example is meant to teach.
