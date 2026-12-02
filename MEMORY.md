# MEMORY.md — beautiful-devops

Durable operational memory for this repo: decisions, constraints and
pointers. One fact per line under the right heading; no transcripts, no
secrets.

## Protocol

This repo follows the memory-ops rule (`.claude/rules/memory-ops.md`):
for structural questions consult the indexes before grep/read — CodeGraph
(`.codegraph/`, `codegraph explore "<question>"`) and Graphify
(`graphify-out/graph.json`, `graphify query "<question>"`). The
knowledge-sync hook keeps both fresh after edits.

## Decisions

- Skills pack, not a platform product: three published skills teach and
  enforce the platform and infrastructure contract; no cluster, no
  `mcp.json`, and no `infra/` directory ships here.
- Source of truth is the playbook repo, not this repo:
  `PLAYBOOK_DEVOPS_INFRA.md` (reviewed 2026-11-19, depends on MASTER,
  BACKEND, SECURITY, TESTS); skill sections cite playbook sections, and
  dated claims carry the playbook's `(verify)` marks.
- The policy pack is stdlib Python on purpose: no conftest/opa/kyverno/
  terraform binaries in CI; each rule maps 1:1 to a playbook section and is
  designed to port to Conftest/OPA (Rego) or Kyverno, with the harness as
  the gate that proves the rules fire.
- The YAML-subset parser in `scripts/check-skill.py` is reused by the
  engine via a patched sequence branch (`lints/engine.py`), so K8s list
  items like `- name: api` parse as maps.

## Constraints

- SKILL.md bodies stay under 500 lines; longer material goes to `references/`
  digests (8–16 KB each), all linked from the skill.
- Every rule in `lints/engine.py` keeps a failing fixture that fires and a
  passing fixture that stays silent; `scripts/check-lints.sh` fails on any
  gap.
- YAML blocks in README, CONTRIBUTING, `examples/`, and the skills must pass
  the policy engine (or carry a skip reason in `scripts/examples.json`;
  `first_line` pins block order).
- Four gates green before push: `check-skill.py`, `check-examples.py`,
  `check-lints.sh`, `python3 -I -m unittest discover -s tests -t .`.

## Pointers

- Playbooks: `ai-coding-playbook/PLAYBOOK_DEVOPS_INFRA.md` (+ MASTER,
  BACKEND, SECURITY, TESTS).
- Sibling with the shared plane and manifest shape: `work/beautiful-mcp`.
- Eval layout: `case.yaml` (`schema_version`, `name`, `expected_outcome`),
  `prompt.md` (tags/max_turns/timeout_seconds), `graders/NN-slug.md`
  (type/focus/weight), `files/` + `place-files.sh`.
