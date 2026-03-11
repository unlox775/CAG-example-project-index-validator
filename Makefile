# Project Index Validator with CAG — Make targets

PWD := $(shell pwd)
PY := $(or $(wildcard $(PWD)/.venv/bin/python3),python3)
VALIDATOR := $(PY) project_index_report.py

$(if $(wildcard $(PWD)/project_index_report.py),,$(error Run make from project root. project_index_report.py not found.))

# --- Agent target (primary) — run inside Codex so it handles gate failures ---

agent-validate-project-index:
	EDITOR=true codex exec \
	  -C $(PWD) \
	  -s workspace-write \
	  -c approval_policy=never \
	  'Run the project index validator and handle any gate failures. Command: $(VALIDATOR). Use AGENTS.md instructions. When the gate fails (❌ VALIDATION ERROR, 🔧 AI AGENT HELPER --> FIX REQUIRED), fix project-index.md, project-index-structure.json, or add/fix READMEs as indicated, then rerun. Loop until the script exits successfully.'

# --- Manual target — same command, no Codex wrapper ---

validate-project-index:
	$(VALIDATOR)

# --- Utility ---

install:
	@python3 -m venv .venv 2>/dev/null || true
	@.venv/bin/pip install -q -r requirements.txt 2>/dev/null || true

.PHONY: agent-validate-project-index validate-project-index install
