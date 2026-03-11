# CAG Example: Project Index Validator

A standalone **Composite Agentic Gate (CAG)** example that validates a project catalog against real folders in a repo.

**What’s a CAG?** A Composite Agentic Gate is a checkpoint where code pauses and hands off to an AI agent (or human): the gate gives context, states what to fix or decide, and prints the exact rerun command. That turns messy, judgment-heavy validation into a repeatable loop instead of ad-hoc fixes. **Read more:** [The Compound Agentic Workflow — How AI agents can solve messy real-world problems](https://medium.com/constant-total-amazement/the-compound-agentic-workflow-how-ai-agents-can-solve-messy-real-world-problems-25561e482876).

**About this repo.** This code was extracted from a private monorepo, sanitized, and AI-ported to demonstrate a CAG example. It may be usable—you’re welcome to use it under the MIT license—but it is not intended (yet) as a ready-to-use, production tool.

The validator is deterministic code. The fixes are agentic: when checks fail, the script emits targeted gate output that tells an agent exactly what to change and exactly how to re-enter the flow.

## Why This Is a CAG Example

This project demonstrates a repeatable loop:

1. Deterministic validator runs.
2. A gate fails with `❌ VALIDATION ERROR:` and `🔧 AI AGENT HELPER --> FIX REQUIRED:`.
3. The agent mutates code/data (`project-index.md`, `project-index-structure.json`, or missing `README.md`).
4. The agent reruns the exact command printed by the gate.

No hidden orchestration is required; the gate contract is explicit in CLI output.

## Run with an AI Agent (Primary)

The point of this repo is to run the validator with an AI agent. You do one-time setup, then the agent runs the script and handles gate output (fix index/READMEs, rerun) for you.

**Agent runner:** This is configured for **Codex**. Have Codex installed and logged in so it can run in this repo. To use another agent (Cursor, Claude, etc.), the gate output and flow are the same—port the runner; it should work with minimal changes.

**Codex setup (brief):** Install the Codex CLI, log in, and ensure it can execute in this directory. Once that’s done, you’re ready to run the flow with an agent.

**One-time setup (you):**

- Python 3.10+
- Git (optional but recommended for `Last updated` comparisons)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Run the flow with your agent:** Point your agent at this repo and tell it to run the project index validator. The agent should:

1. Run: `python3 project_index_report.py`
2. If the gate fails, read the gate output (`❌ VALIDATION ERROR:`, `🔧 AI AGENT HELPER --> FIX REQUIRED`, and the listed issues), fix `project-index.md`, `project-index-structure.json`, or add/fix READMEs as indicated, then rerun the same command.
3. Repeat until the script exits successfully.

That’s it. The agent keeps the catalog in sync; you don’t hunt for drift by hand.

**Manual run (if you prefer):** `python3 project_index_report.py`. When it fails, fix the reported issues and rerun. See CLI help: `python3 project_index_report.py --help`.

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
- `docs/AGENTIC-FLOW.md`: Detailed CAG flow documentation

## Adapt This To Your Repo

1. Update `project-index-structure.json` paths and depths to match your directory model.
2. Keep `project-index.md` entries aligned with discovered project paths.
3. Run `python3 project_index_report.py` in CI and local workflows.
4. Treat each failure as a gate: mutate, rerun, continue.

## License

MIT. See `LICENSE`.
