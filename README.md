<p align="center">
  <img src="assets/icon.png" alt="Beautiful DevOps: a hexagon-cluster glyph with three wired nodes" width="160">
</p>

# Beautiful DevOps

Three standard [Agent Skills](https://agentskills.io) and a policy pack that
teach coding agents to build, review, and port **platform and
infrastructure** — landing zones, IaC, Kubernetes baselines, data services,
observability, DR, and sandbox pools:

- **`devops-best-practices`** loads whenever an agent adds IaC, a manifest, an
  admission or network policy, a backup or DR runbook, or a sandbox pool, and
  steers it toward everything-as-code with a read-only console in production,
  cloud-agnostic contracts with cloud-specific modules, least privilege by
  identity, default deny, and tested backups.
- **`devops-review`** reviews an IaC module, a manifests directory, a policy
  file, a deploy pipeline, a DR runbook, or a diff — and writes a prioritized
  report where every finding cites the playbook rule it breaks and shows the
  fix. Data exposure and lateral movement rank above everything.
- **`devops-port`** moves unmanaged infrastructure into the as-code contract —
  console-created resources into imported IaC, laptop `kubectl` into GitOps,
  static keys into workload identity and the secret manager — porting
  behaviors first and writing a `PORTING.md`.
- **`lints/`** is a policy pack: ten stdlib-Python rules with failing and
  passing fixtures, a harness that proves every rule fires, and YAML and
  Terraform/OpenTofu checkers that gate the examples in this repo.

They work with Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Gemini CLI,
and any other agent that reads the Agent Skills format. The three skills
teach and enforce the platform and infrastructure contract; they are not the
product itself — no cluster, no `infra/` tree, and no MCP server ships in
this repository.

### The devops-series hub

This pack is the **hub** of the devops sub-series — the `1` of its own 1:n,
exactly as [`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook)
is the 1 for the whole series. It implements `PLAYBOOK_DEVOPS_INFRA.md` and
routes deploy work to the four sibling delivery edges of the same play:

- [`beautiful-devops-frontend`](https://github.com/Facta-Dev/beautiful-devops-frontend) — frontend deploy recipes (its §4) and `cloud-deploy-reviewer`.
- [`beautiful-devops-cli`](https://github.com/Facta-Dev/beautiful-devops-cli) — CLI and container release channels with `container-image-reviewer`.
- [`beautiful-devops-mobile`](https://github.com/Facta-Dev/beautiful-devops-mobile) — mobile store delivery.
- [`beautiful-devops-extension`](https://github.com/Facta-Dev/beautiful-devops-extension) — extension store delivery.

The hub carries the provider-general deploy configuration; the standard shape
is §2.1/D16 with the Appendix G sketch, and every column below is grounded in
the play (D1, D3, §5, D8, Appendix D):

| Provider | Substrate | Kubernetes | Registry | CI trust posture |
|---|---|---|---|---|
| Self-hosted single host (the standard) | Cloudflare Tunnel → docker-compose, Nginx edge, no open inbound ports (§2.1) | Add-on by ADR (D16) | Private OCI registry, immutable tags, digest pins (D8, Appendix G) | Host-runner or SSH deploy step (Appendix G); secrets from the host env file (§3.3) |
| DigitalOcean | Standard shape; App Platform for low-ops services by ADR (D3) | DOKS (D3) | Private OCI registry (D8) | Scoped write-only API/deploy tokens, rotated — no OIDC federation equivalent (Appendix D) |
| AWS | Standard shape; ECS Fargate / App Runner by ADR (D3) | EKS (D3) | Private OCI registry (D8) | OIDC federation to roles scoped per repo and per environment (Appendix D) |
| GCP | Standard shape; Cloud Run by ADR (D3) | GKE (D3) | Private OCI registry (D8) | OIDC federation (Appendix D) |
| Azure | Standard shape; managed container platform by ADR (D3) | AKS (D3) | Private OCI registry (D8) | OIDC federation (Appendix D) |

Start any deploy ask at the [deploy-intake agent](.claude/agents/core/deploy-intake.md)
— three questions, one plan. The normative source is
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
(§1 D16, §2.1, Appendix G, Appendix D).

### Changelog

Every change to this repository is recorded in [CHANGELOG.md](CHANGELOG.md) — Keep a Changelog format, dated entries, newest first (see CLAUDE.md for the convention). Latest, in one line: the core agent plane adds `infrastructure-robustness-reviewer`, a Facta-Dev customization of the ei2 `aap-robustness` fault-tolerance methodology that reviews IaC, manifests and DR config for failures that are contained, detected and recovered from; the backend agent plane adds `terraform-reviewer`, authored from the play (§3, §4, §13, Appendix D), the judgment layer above the policy engine's machine rules, and `github-actions-reviewer`, authored from the play (§12, §13, Appendix D), which judges the CI/CD surface the engine cannot — OIDC trust per provider, `pull_request_target` boundaries, secret exposure paths, runner isolation, and the §12 automation posture; the backend plane also adds `kubernetes-reviewer`, authored from the play's own §5 platform baseline (§5, §13, Appendices A–C), judging workload posture above the floor the engine's eight manifest rules prove — requests/limits QoS, probe design and shutdown, security contexts, namespace tenancy, admission coverage, canary routing, image provenance at admission — and the pack is now the hub of the devops sub-series, having gained `deploy-intake` (`.claude/agents/core/deploy-intake.md`), the intake router that asks the three deploy questions and routes to the play sections, reviewers, and sibling delivery packs.

## The playbooks

These skills are the runnable, machine-checked enforcement of the
[facta playbooks](https://github.com/Facta-Dev/ai-coding-playbook). Start with
[`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
the catalog, precedence and cross-playbook invariants — then read
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
for this layer, and use this repository as the worked example. The backend
workloads the platform hosts live in
[`PLAYBOOK_BACKEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_BACKEND.md);
the shared contracts (`PLAYBOOK_SECURITY.md`, `PLAYBOOK_TESTS.md`,
`PLAYBOOK_URLS.md`, `PLAYBOOK_AUDIT.md`, `PLAYBOOK_CLAUDE_CODE.md`) apply
across the series.

This repository is one of the **twenty-one** implementations of the single
playbook set (the **1:n** series: `ai-coding-playbook` is the 1, the
Beautiful repositories are the n). It implements
`PLAYBOOK_DEVOPS_INFRA.md`; the playbook governs this repository, and
implementation gaps are reported upstream. The rule is in
[`PLAYBOOK_MASTER_PART3.md` §12](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER_PART3.md).

## What the skills cover

Every rule in the skills is distilled from the playbook, and each section
cites the playbook section it restates:

- **Everything as code.** IaC, manifests, policies, dashboards, alerts — the
  console is read-only in production; plans are PR artifacts, applies run
  from `main` only, drift detection runs nightly (§4).
- **The workload contract.** OCI image, Kubernetes API, Postgres protocol,
  Redis protocol, S3-compatible storage, OIDC — stable contracts, one
  cloud-specific module set per cloud (§1, D1–D2).
- **Identity.** Workload identity for pods, OIDC for CI, per-slice database
  roles, time-bound elevation for humans; no shared admin credentials
  (§3.2).
- **Default deny.** Network (default-deny NetworkPolicy per namespace),
  admission (the §5.3 set, enforced not audit-only), egress, permissions
  (§1, §5.3).
- **The Kubernetes baseline.** Gateway API (Ingress NGINX retired),
  GitOps with Argo CD or Flux, topology spread and PDBs, node pools
  including an isolated `sandbox` pool, add-ons pinned and upgraded on a
  cadence (§5).
- **Data and DR.** Managed Postgres with PITR and per-slice roles,
  Redis/Dragonfly ACLs, private buckets; tiered RPO/RTO; restore drills
  quarterly with recorded evidence — a backup not restored in a drill does
  not exist (§6, §9).
- **Observability as a platform feature.** OTel pipeline, redaction before
  storage, SLO-based paging, dashboards as code per slice (§8).
- **Isolation and cost.** gVisor/Kata-class pools with no egress and no
  identity for untrusted workloads (§10); tags, budgets, autoscaling floors,
  and TTL on previews (§11).

The dated claims (Kubernetes minors, the 2026-03-24 Ingress NGINX
retirement, the Agent Sandbox maturity) carry the playbook's `(verify)`
marks — pin and verify at adoption.

## The policy pack

The skills teach the rules; the engine proves they fire.
[`lints/engine.py`](lints/engine.py) is stdlib Python 3.9+ operating on YAML
and text fixtures — no conftest, opa, kyverno, tflint, or terraform binary
is needed. Every rule maps 1:1 to a playbook section and can be ported to
Conftest/OPA (Rego), Checkov/Trivy config, or Kyverno; the Python harness is
the gate that proves each rule actually fires.

| Rule | Fires on | Passing fixture | Playbook |
|---|---|---|---|
| `images-mutable-tag` | `ghcr.io/...:latest` and tag-only references | digest-pinned / immutable tag | §5.3 |
| `images-registry-allowlist` | images outside the approved registries | allowlisted images | §5.3 |
| `resources-requests-limits` | containers without requests/limits (cpu, memory) | full requests + limits | §5.3 |
| `pod-security-restricted` | non-root, escalation, writable root FS violations | restricted security context | §5.3 |
| `host-access-denied` | privileged containers, `hostPath`, `hostNetwork` | isolation intact | §5.3 |
| `networkpolicy-default-deny` | namespaces with workloads and no default deny | Appendix B deny | §5.3 |
| `iam-wildcard` | `Action = "*"` / `Resource = "*"` grants | named actions and ARNs | §4.4 |
| `iac-pinned` | missing `required_version`, unpinned providers | pinned toolchain | §4.2 |
| `no-inline-secrets` | `stringData` and literal secret env values | `valueFrom` references | §3.3 |
| `images-signed-admission` | admission left in Audit or without `verifyImages` | Enforce + `verifyImages` | §5.3 |

The engine's findings carry element-anchored line numbers (the `image:`,
`privileged:`, `stringData:`, or `hostPath:` line) and its tree-level rules
(default-deny per namespace, a signed-image admission policy per platform)
evaluate across every file of a directory scan: workloads in one file and
the policy in another satisfy the rule. Directory scans read only policy
files — `.yaml`/`.yml` and `.tf`/`.hcl`; markdown, shell scripts, JSON, and
generated state such as `.terraform.lock.hcl` are ignored. The registry
allowlist is platform-owned, not hardcoded: override it by committing a
`lints/platform.yaml` that declares an `allowed_registries` list, or by
exporting `DEVOPS_ALLOWED_REGISTRIES` (comma-separated prefixes) in the
pipeline; the finding names whichever allowlist was applied. Terraform
providers may be pinned in the provider block or in `required_providers`.

Prove them from the repo root:

```bash
bash scripts/check-lints.sh
```

It exits non-zero if a rule stops firing on its failing fixture or fires on
its passing fixture, and prints the rule-by-rule table above. The same
engine backs `scripts/check-examples.py`, which validates every YAML block
in the README, CONTRIBUTING, `examples/`, and the skills.

```bash
python3 scripts/check-examples.py
python3 scripts/check-skill.py
python3 -I -m unittest discover -s tests -t .
```

## Agent kit (Claude Code)

This repo carries the platform kit plane from
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook):
`.claude/agents`, `.claude/skills`, `.claude/commands`, and the
`model-routing:ollama` block in `CLAUDE.md`.

Some agents in this pack are Facta-Dev customizations of ei2 methodology
agents (https://facta.dev/products/ei2), used under their MIT license.

Verify or repair the wiring from the playbook checkout:

```
bash ai-coding-playbook/scripts/claude-kit/configure-repo.sh . --check
```

`configure-repo.sh` is idempotent, never deletes, and backs up
`.claude/settings.json` under `.claude/backups/` before any merge.

## Toolchain

The repository is built and maintained with the same code-intelligence and
token stack as the Beautiful series, installed and wired by
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook):

| Tool | Role in this repository |
| --- | --- |
| [Archify](https://github.com/tt-a1i/archify) | Generates the repository diagrams in `docs/architecture/` as explorable HTML, typed JSON and SVG exports. |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Builds the queryable knowledge graph at `graphify-out/graph.json`; `/graphify` and `graphify query` answer cross-file questions. |
| [CodeGraph](https://github.com/colbymchenry/codegraph) | Indexes symbols into `.codegraph/`; `codegraph explore`, `impact` and `affected` answer structural questions before grep. |
| [RTK](https://github.com/rtk-ai/rtk) | Token-optimized shell proxy: a `PreToolUse` hook rewrites commands and `rtk gain` reports the savings. |
| [Open Code Review](https://github.com/Facta-Dev/open-code-review) | Runs the deterministic review pre-pass: `ocr delegate` selects the reviewable files and rules, and `ocr review` adds line-level findings with a per-run model tier. |
| [claudectx](https://github.com/Horilla/claudectx) | Audits what the context loads and what it costs; `npx claudectx analyze` is read-only. |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | Optional second code graph over MCP, with the startup timeouts its large binary needs. |
| [Understand Anything](https://github.com/Egonex-AI/Understand-Anything) | Codebase-comprehension plugin: layers, guided tours and the knowledge-graph dashboard. |
| [claude-code-cli-cost-tracker](https://github.com/Facta-Dev/claude-code-cli-cost-tracker) | Stop-hook accounting: per-model token totals, with USD, land in `.claude/costs.json`. |

`scripts/hooks/knowledge-sync.sh` runs `codegraph sync` and `graphify update`
after an edit and when a response ends; `scripts/hooks/cost-sync.sh` bills the
session. The `memory-ops` rule in `.claude/rules/memory-ops.md` makes the order
explicit: CodeGraph and Graphify before grep, the repository `MEMORY.md` before
re-deriving history. The indexes and the cost file are local to the checkout and
gitignored; nothing here is imported by the product build.

Install reference and the verified versions: [`PLAYBOOK_INSTALL.md` §4.2](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_INSTALL.md#42-code-intelligence-and-token-tools) and the [playbook README §4.4](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/README.md#44-the-ai-toolchain).

## Install

Each skill is a folder under `skills/`: `devops-best-practices/`,
`devops-review/`, and `devops-port/`. Every option below puts those folders
where your agent looks for skills. Install all three; the review and port
skills lean on the best-practices skill for the contract.

### Any agent, one command

The [`skills`](https://github.com/vercel-labs/skills) installer supports most
agents (Node 22.20 or later):

```bash
npx skills add Facta-Dev/beautiful-devops
```

Add `-g` to install for your user instead of the current project, or
`-a <agent>` to pick an agent, such as `-a codex` or `-a cursor`.

### Claude Code

Install it as a plugin so updates arrive with one command:

```bash
claude plugin install beautiful-devops --marketplace Facta-Dev/beautiful-devops
```

Inside a session, the same thing is:

```
/plugin marketplace add Facta-Dev/beautiful-devops
/plugin install beautiful-devops@beautiful-devops
```

This installs all three skills. They appear as
`/beautiful-devops:devops-best-practices`, `/beautiful-devops:devops-review`,
and `/beautiful-devops:devops-port`, though you rarely need to call them,
since they trigger on their own. To try it for one session without
installing, clone the repo and run `claude --plugin-dir ./beautiful-devops`.

### OpenAI Codex

Install it as a plugin:

```bash
codex plugin marketplace add Facta-Dev/beautiful-devops
codex plugin add beautiful-devops@beautiful-devops
```

This installs all three skills as `beautiful-devops:devops-best-practices`,
`beautiful-devops:devops-review`, and `beautiful-devops:devops-port`. The
same package works in the ChatGPT desktop app.

### GitHub Copilot

With GitHub CLI 2.90 or later:

```bash
gh skill install Facta-Dev/beautiful-devops devops-best-practices
gh skill install Facta-Dev/beautiful-devops devops-review
gh skill install Facta-Dev/beautiful-devops devops-port
```

This installs into the current project by default. Add `--scope user` to
install for your user, or `--agent <name>` to install for a different agent.

### Gemini CLI

```bash
gemini skills install https://github.com/Facta-Dev/beautiful-devops --path skills/devops-best-practices
gemini skills install https://github.com/Facta-Dev/beautiful-devops --path skills/devops-review
gemini skills install https://github.com/Facta-Dev/beautiful-devops --path skills/devops-port
```

### Cursor or anything else: copy the folder

Clone the repo and copy the three skill folders into your agent's skills
directory. Most agents now read the shared `.agents/skills/` location:

```bash
git clone https://github.com/Facta-Dev/beautiful-devops
mkdir -p ~/.agents/skills
cp -R beautiful-devops/skills/devops-* ~/.agents/skills/
```

| Agent | User directory | Project directory |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenAI Codex | `~/.agents/skills/` | `.agents/skills/` |
| GitHub Copilot | `~/.copilot/skills/` or `~/.agents/skills/` | `.github/skills/` or `.agents/skills/` |
| Cursor | `~/.cursor/skills/` or `~/.agents/skills/` | `.cursor/skills/` or `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `.agents/skills/` |

Claude Code does not read `.agents/skills/`, so use its own directory or the
plugin. Restart the agent if the skill doesn't show up right away.

### claude.ai

claude.ai takes one zip per skill, with the skill folder as the zip root:

```bash
cd skills
zip -r ../devops-best-practices.zip devops-best-practices -x '*.DS_Store' -x '*/evals/*'
zip -r ../devops-review.zip devops-review -x '*.DS_Store' -x '*/evals/*'
zip -r ../devops-port.zip devops-port -x '*.DS_Store' -x '*/evals/*'
```

Upload each under **Customize > Skills**. Code execution must be enabled
first.

## Reviewing a platform

Ask your agent to review a module, a manifests directory, a policy file, or
a diff — for example "review these manifests" or "is this platform
production-ready?". The `devops-review` skill ranks data-exposure and
lateral-movement findings above style, cites `file:line` and the playbook
section for every finding, shows each fix as a small change, and ends with
what the platform already does well.
[`examples/review-infra.md`](examples/review-infra.md) is a full worked
review of a plausible flawed platform, marked as an example.

## Layout

```
beautiful-devops/
├── .claude-plugin/
│   ├── plugin.json         Claude Code plugin manifest
│   └── marketplace.json    lets this repo act as its own marketplace
├── .agents/plugins/
│   └── marketplace.json    the same, for Codex
├── plugin.json             Codex and ChatGPT plugin manifest
├── assets/icon.png         plugin icon for Codex and ChatGPT
├── skills/
│   ├── devops-best-practices/   writing skill, with playbook digests in references/
│   ├── devops-review/           review skill
│   └── devops-port/             porting skill
├── lints/
│   ├── engine.py             the stdlib policy engine (rules + selftest)
│   └── fixtures/             one failing and one passing fixture per rule
├── scripts/
│   ├── check-skill.py        validates skills, evals, and manifests
│   ├── check-lints.sh        proves every rule in the pack fires
│   ├── check-examples.py     validates every YAML example in the docs
│   ├── examples.json         ledger for fragment and quoted blocks
│   ├── package-openai-plugin.py   builds the ChatGPT / Codex directory ZIP
│   └── hooks/                Claude Code kit hooks (cost sync, guard, graph sync)
├── examples/
│   └── review-infra.md       a full worked review of a flawed platform
├── tests/                    the gates, tested
├── CHANGELOG.md
├── CONTRIBUTING.md
├── PRIVACY.md
└── README.md
```

## Testing the skills

`skills/*/evals/` holds one test case per skill in the layout
`claude plugin eval` reads: a baseline task on a flawed Deployment
(`devops-best-practices`), a review of a flawed manifests-plus-module
platform (`devops-review`), and a port of a Compose/console stack into the
contract (`devops-port`). Each case has the prompt, a description of a good
result, and one assertion per file under `graders/`. Run a case with and
without the skill from the skill's directory:

```bash
claude plugin eval . --allow-tools Write,Edit,Bash --scaffold
```

These are real model runs and are billed.

## Updating

Edit the skill, bump `version` in both `.claude-plugin/plugin.json` and
`plugin.json` (the checker fails if they differ), commit, and push. Claude
Code plugin users pick up the new version with:

```bash
claude plugin update beautiful-devops
```

Codex users refresh the marketplace with:

```bash
codex plugin marketplace upgrade beautiful-devops
```

Anyone who copied the folder or used an installer re-runs the install
command. Record each release in [CHANGELOG.md](CHANGELOG.md).

Validate before pushing:

```bash
python3 scripts/check-skill.py
python3 scripts/check-examples.py
bash scripts/check-lints.sh
python3 -I -m unittest discover -s tests -t .
claude plugin validate .
```

To publish a release to the ChatGPT / Codex Plugins Directory, build the
upload:

```bash
python3 scripts/package-openai-plugin.py
```

This writes `dist/beautiful-devops-<version>.zip` with the manifest, the
skills and their references, the icon, the license, and the privacy policy,
but not the eval cases. Upload it at
[platform.openai.com/plugins](https://platform.openai.com/plugins) from a
verified developer account, as described in OpenAI's
[submission guide](https://developers.openai.com/plugins/deploy/submission).

## Contributing

Issues and pull requests are welcome. Every rule needs a source; see
[CONTRIBUTING.md](CONTRIBUTING.md) for how to propose a rule, report a
review false positive, or add an eval case.

## Sources and attribution

The guidance in the skills is a synthesis of
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
and the shared playbooks it depends on, written for this project; the digests
in `skills/devops-best-practices/references/` restate the playbook in
condensed form and link back to it. Read the playbook for the full reasoning.
The skill text, the digests, the policy engine, the check scripts, and the
icon generator in this repository are MIT licensed (see [LICENSE](LICENSE)).

## Siblings

Beautiful DevOps is part of the Beautiful series for the facta playbooks, the
21 implementations of [ai-coding-playbook](https://github.com/Facta-Dev/ai-coding-playbook):
[beautiful-android](https://github.com/Facta-Dev/beautiful-android),
[beautiful-cli](https://github.com/Facta-Dev/beautiful-cli),
[beautiful-cli-rust](https://github.com/Facta-Dev/beautiful-cli-rust),
[beautiful-desktop-gpui](https://github.com/Facta-Dev/beautiful-desktop-gpui),
[beautiful-devops-cli](https://github.com/Facta-Dev/beautiful-devops-cli),
[beautiful-devops-extension](https://github.com/Facta-Dev/beautiful-devops-extension),
[beautiful-devops-frontend](https://github.com/Facta-Dev/beautiful-devops-frontend),
[beautiful-devops-mobile](https://github.com/Facta-Dev/beautiful-devops-mobile),
[beautiful-electron](https://github.com/Facta-Dev/beautiful-electron),
[beautiful-extension](https://github.com/Facta-Dev/beautiful-extension),
[beautiful-go](https://github.com/Facta-Dev/beautiful-go),
[beautiful-ios](https://github.com/Facta-Dev/beautiful-ios),
[beautiful-j2ee](https://github.com/Facta-Dev/beautiful-j2ee),
[beautiful-mcp](https://github.com/Facta-Dev/beautiful-mcp),
[beautiful-nodejs](https://github.com/Facta-Dev/beautiful-nodejs),
[beautiful-python](https://github.com/Facta-Dev/beautiful-python),
[beautiful-qt](https://github.com/Facta-Dev/beautiful-qt),
[beautiful-react](https://github.com/Facta-Dev/beautiful-react),
[beautiful-react-native](https://github.com/Facta-Dev/beautiful-react-native),
[beautiful-rust](https://github.com/Facta-Dev/beautiful-rust).

The playbook is the normative 1 in the 1:n series; this repository is one of the
21 implementations, and every sibling ships the same three-skill shape.

## Architecture diagrams

Architecture diagrams are generated with [Archify](https://github.com/tt-a1i/archify)
into `docs/architecture/` as standalone HTML plus the typed JSON source - never
hand-drawn:

```bash
npx -y skills add tt-a1i/archify --skill archify --agent claude-code --global --copy --yes
```

<p align="center">
  <img src="docs/architecture/c4-containers.svg" alt="Container architecture of beautiful-devops: the agent runtime loading the three devops skills, the policy engine with its fixtures and check gates, and the plugin manifests and packaging script that distribute them" width="100%">
</p>

The full index with JSON, HTML and SVG for each diagram lives in
[`docs/architecture/README.md`](docs/architecture/README.md). The set covers C4
containers, slices, auth and outbox algorithms and sequences, data flow and runtime
lifecycle. Regenerate it after a structural change; cite file:line evidence; nothing
under `docs/` is imported by the build.

| Diagram | SVG | What it shows |
|---|---|---|
| [c4-containers](docs/architecture/c4-containers.html) | [svg](docs/architecture/c4-containers.svg) | The platform as a container view: the agent runtime loads the three skills, the policy engine proves them against fixtures, and manifests plus the package script distribute the kit, with the playbook and the facta working set outside the boundary |
| [services-slices](docs/architecture/services-slices.architecture.html) | [svg](docs/architecture/services-slices.architecture.svg) | Module topology: one slice per skill with its references and evals, the enforcement slice around `lints/engine.py`, fixtures, gates and `tests/`, plus `scripts/` and `examples/`, with the slice walls keeping teaching, enforcement and distribution apart |
| [auth-algorithm](docs/architecture/auth-algorithm.workflow.html) | [svg](docs/architecture/auth-algorithm.workflow.svg) | The identity algorithm, adapted to the credential and trust boundary: workload identity and OIDC for the runnable identity, per-slice database roles, the secret manager for values, and time-bound JIT elevation instead of shared admin credentials |
| [outbox-algorithm](docs/architecture/outbox-algorithm.workflow.html) | [svg](docs/architecture/outbox-algorithm.workflow.svg) | The deferred-delivery path, adapted from a transactional outbox to the GitOps loop: Git holds the declared state, plan review is the delivery gate, apply runs only from reviewed `main`, and reconcile plus the nightly drift detection settle convergence |
| [auth-sequence](docs/architecture/auth-sequence.sequence.html) | [svg](docs/architecture/auth-sequence.sequence.svg) | One credential resolution in time: the agent authenticates through workload identity or OIDC, secrets resolve into the narrowest per-slice role that fits, elevation is time-bound, and the shared admin credential never appears |
| [outbox-sequence](docs/architecture/outbox-sequence.sequence.html) | [svg](docs/architecture/outbox-sequence.sequence.svg) | Reconciliation in time: plan review gates the apply, GitOps reconciles toward the declared state, the nightly drift run catches out-of-band change, and a drifting resource returns to review rather than a manual fix |
| [database-dataflow](docs/architecture/database-dataflow.dataflow.html) | [svg](docs/architecture/database-dataflow.dataflow.svg) | Where the data goes: workload identity and the secret manager feed the managed data services (Postgres, Redis/Dragonfly, object storage), the OTel collector ships redacted telemetry to the Grafana backend, and backup, DR and the audit account close the loop |
| [runtime-lifecycle](docs/architecture/runtime-lifecycle.lifecycle.html) | [svg](docs/architecture/runtime-lifecycle.lifecycle.svg) | The runtime states of a platform change: declare, plan and review, apply, reconcile, converged, with the rejected plan, the nightly drift branch and the quarterly restore drill as the exits back into the loop |

## License

MIT. See [LICENSE](LICENSE).
