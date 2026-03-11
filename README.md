# CAG Example: Project Index Validator

A standalone **Composite Agentic Gate (CAG)** example that validates a project catalog against real folders in a repo.

## Why This Exists: BrainGraft and On-the-Go Agentic Help

This validator lives inside **BrainGraft**, my personal cloud agent knowledge graph. I use it constantly for talking to AI wherever I am—on the go, at home, in the car, at the high school (drama advisor), at church, everywhere. Ideas don't stop: personal life, family, kids, health, finances, household, side projects, and everything in between. I need agentic help for all of it.

**Dictation is the main way I talk to AI.** When I'm out in the middle of nowhere, I dictate on my phone, copy and paste into a Cursor Cloud Agent, and hit go. The agent runs this validator and other tools to keep the knowledge graph sane—always modifying things, always keeping things indexed. A small plug: [Web Whisper](https://unlox775.github.io/web-whisper/) is the dictation app I use (I made it 100% with AI). It makes durable recordings, doesn't glitch, and doesn't drop what I say. Highly recommended if you want reliable voice-to-AI capture.

BrainGraft is a massive monorepo: folders for each life domain, **90+ complete projects**, and a lot of churn. I need to know what I've worked on, what's in an incomplete state, and what's recent. This auto-validator runs the logic checks and keeps the index honest. The composite agentic gate makes that practical: when something's wrong, the agent sees exactly what to fix and how to rerun—no manual hunting for drift.

## What's a CAG?

A **Composite Agentic Gate** is a checkpoint where code pauses and hands off to an AI agent (or human): the gate gives context, states what to fix or decide, and prints the exact rerun command. That turns messy, judgment-heavy validation into a repeatable loop instead of ad-hoc fixes. **Read more:** [The Compound Agentic Workflow — How AI agents can solve messy real-world problems](https://medium.com/constant-total-amazement/the-compound-agentic-workflow-how-ai-agents-can-solve-messy-real-world-problems-25561e482876).

**About this repo.** This code was extracted from a private monorepo, sanitized, and AI-ported to demonstrate a CAG example. It may be usable—you're welcome to use it under the MIT license—but it is not intended (yet) as a ready-to-use, production tool.

The validator is deterministic code. The fixes are agentic: when checks fail, the script emits targeted gate output that tells an agent exactly what to change and exactly how to re-enter the flow.

### What the CAG Does for This Use Case

When you're pasting dictated instructions into a cloud agent and hitting go, the agent needs to run validation, fix issues, and rerun—without you babysitting. The CAG makes that possible:

1. **Deterministic checks** run first: missing index entries, orphan entries, missing READMEs, stale dates, incomplete-section mismatches.
2. On failure, the gate emits a bounded list of issues, typed error, and concrete mutation instructions.
3. The agent fixes `project-index.md`, `project-index-structure.json`, or adds READMEs.
4. The gate prints the exact rerun command; the agent reruns and continues.
5. Repeat until the validator passes.

No hidden orchestration. The gate contract is explicit in CLI output. That's what keeps the knowledge graph sane when you're dictating from the road and the agent is doing the work.

## Why This Is a CAG Example

This project demonstrates a repeatable loop:

1. Deterministic validator runs.
2. A gate fails with `❌ VALIDATION ERROR:` and `🔧 AI AGENT HELPER --> FIX REQUIRED:`.
3. The agent mutates code/data (`project-index.md`, `project-index-structure.json`, or missing `README.md`).
4. The agent reruns the exact command printed by the gate.

No hidden orchestration is required; the gate contract is explicit in CLI output.

## Run with an AI Agent (Primary)

The primary way to use this repo. The `make agent-validate-project-index` target wraps the validator inside a **Codex** `exec` call. Codex reads [`AGENTS.md`](AGENTS.md), runs the validator, and handles gate failures (fix index/READMEs, rerun) automatically.

**Run from the project root.** If you run `make` from a parent directory (e.g. a monorepo that contains this repo), you'll get "No rule to make target" because the parent has its own Makefile. `cd` into this repo first:

```bash
cd CAG-example-project-index-validator   # or your clone path
```

**Prerequisites:** Python 3.10+, Codex CLI installed and logged in. Git optional but recommended for `Last updated` comparisons.

```bash
# One-time setup (optional; validator uses stdlib only)
make install

# Run with Codex (agent handles gate failures)
make agent-validate-project-index
```

**How Codex is used:** The Makefile's `agent-validate-project-index` target runs `codex exec -C $(PWD) -s workspace-write -c approval_policy=never` with a prompt that instructs Codex to run the validator and loop on gate failures until pass. The prompt references AGENTS.md for gate-handling procedure. To use another agent (Cursor, Claude, etc.), the gate output and flow are the same—adapt the Makefile or have your agent run `python3 project_index_report.py` directly and handle the gate output.

**Already inside an agent session?** Skip Make and run the validator directly—common when this repo is a subproject of a larger agent flow:

```bash
python3 project_index_report.py
```

When the gate fails, the agent reads the output, fixes `project-index.md`, `project-index-structure.json`, or adds READMEs, then reruns until the script exits successfully.

## Run Manually (No Agent)

Same command, no Codex wrapper. Useful when the index is already in sync. Run from the project root.

```bash
make validate-project-index
```

Or call the script directly:

```bash
python3 project_index_report.py
```

When it fails, fix the reported issues and rerun. See `python3 project_index_report.py --help`.

## Gate Conditions Enforced

- Missing index entries for discovered projects
- Aggregator directories incorrectly indexed as projects
- Orphan index entries (directory no longer exists)
- Missing `README.md` in discovered projects
- Incomplete-section mismatch in `project-index.md`
- Stale `Last updated` (warning by default, enforce with `--enforce-last-updated`)

## What the Gate Outputs

When a check fails, the script prints:

- A bounded issue list (`Top 5 Issues to Fix`)
- A typed error (`VALIDATION ERROR`)
- Mutation instructions (`AI AGENT HELPER --> FIX REQUIRED`)
- A rerun command to continue the same flow

Example rerun command:

```bash
python3 project_index_report.py
```

## Repository Layout

- `project_index_report.py`: Validator and gate output logic
- `project-index-structure.json`: Discovery rules (`project_depth`, exclusions)
- `project-index.md`: Human-maintained project catalog validated by the script
- `example-projects/`, `ops-playbook/`: Minimal sample projects for out-of-the-box validation
- `Makefile`: Agent (`agent-validate-project-index`) and manual (`validate-project-index`) targets
- `AGENTS.md`: Agent instructions for Codex
- `docs/AGENTIC-FLOW.md`: Detailed CAG flow documentation

## Adapt This To Your Repo

This repo contains a **minimal example** — a handful of sample projects under `example-projects/` and `ops-playbook/`. In practice, you run the validator against a repo with many projects (like BrainGraft's 90+). You tell the validator where to look and what counts as a project via `project-index-structure.json`. Copy the script and config into your repo (or add this repo as a subproject) and adjust the structure file to match your layout.

1. Update `project-index-structure.json` paths and depths to match your directory model.
2. Keep `project-index.md` entries aligned with discovered project paths.
3. Run `make validate-project-index` (or `python3 project_index_report.py`) in CI and local workflows.
4. Treat each failure as a gate: mutate, rerun, continue.

## `project-index-structure.json` — Defining What Counts as a Project

Different parts of a knowledge graph or monorepo are organized at different depths. Some areas have projects one level down; others nest four levels deep. `project-index-structure.json` lets you define, per top-level (or intermediate) folder, at what depth something is considered a project versus just a subfolder.

Each key is a directory path relative to the repo root. Options:

- **`exclude: true`** — Skip this path entirely (e.g. `archive`, scratch folders).
- **`project_depth: -1`** — Treat this directory itself as a single project. Example: `ops-playbook` is one project.
- **`project_depth: 0`** — Treat each direct child as a project. Example: `example-projects` → `example-projects/api-catalog` and `example-projects/ui-dashboard` are projects.
- **`project_depth: 1`** — Go down one level; direct children at that level are projects. Use when you have a layer of grouping (e.g. `life/finances/2024` → each child of `2024` is a project).
- **`project_depth: 2, 3, 4, ...`** — Same idea: descend N levels, then treat immediate children as projects. Lets you handle deeply nested structures where "project" lives at different depths in different areas.

In BrainGraft, for example, some domains use `project_depth: 0` (flat list of projects), others use `project_depth: 1` or `project_depth: 2` where projects live under year or category subfolders. The validator walks only the paths you define and applies the right depth per area.

Example structure:

```json
{
  "archive": { "exclude": true },
  "example-projects": { "project_depth": 0 },
  "ops-playbook": { "project_depth": -1 },
  "life/finances": { "project_depth": 1 }
}
```

## License

MIT. See `LICENSE`.