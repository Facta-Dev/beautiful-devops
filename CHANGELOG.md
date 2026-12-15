# Changelog

All notable changes to this project are listed here. Versions follow
[Semantic Versioning](https://semver.org/), and the version lives in
`.claude-plugin/plugin.json`.

## 2026-12-14

### Added

- `infrastructure-robustness-reviewer` joins the core agent plane (`.claude/agents/core/`):
  a Facta-Dev customization of the ei2 `aap-robustness` methodology — the Robustness
  and Fault Tolerance patterns (Ch. 7 of *Agentic Architectural Patterns*, MIT). It
  keeps the source's reasoning (a five-level robustness ladder, a four-tier check
  order, findings ranked by what is lost, and the drill-evidence guardrail) and
  re-anchors every citation to this pack's playbook, reporting in the
  `devops-review` shape plus one posture line (L1–L5). Provenance also recorded in
  `.claude/agents/core/CREDITS.md` and the README's Agent kit section.

### Changed

- This pack is now the **hub** of the devops sub-series — the `1` of its own
  1:n beside the four sibling delivery edges — and gains `deploy-intake`
  (`.claude/agents/core/deploy-intake.md`), authored from
  `PLAYBOOK_DEVOPS_INFRA.md` (§1 D16, §2.1, Appendix G): it asks exactly three
  intake question sets — what to deploy (backend, frontend, or both), where
  (self-hosted single host, AWS, GCP, Azure, or DigitalOcean), and which form
  (the standard Tunnel + compose shape or a named add-on) — then routes to the
  play sections and reviewers (the Appendix G sketch plus
  `infrastructure-robustness-reviewer`, §4 plus `terraform-reviewer`, §5 plus
  `kubernetes-reviewer`, the Appendix D CI posture plus
  `github-actions-reviewer`), hands frontend, CLI/container, and store
  artifacts to the sibling pack that owns their type, and returns one short
  deploy plan naming shape, provider posture, gates, and artifact owner.
- The README's hub section adds the provider-general deploy table — substrate,
  managed Kubernetes (EKS/GKE/AKS/DOKS), registry (D8), and the CI trust
  posture per provider (Appendix D: OIDC federation on AWS/GCP/Azure; scoped
  rotated tokens on DigitalOcean) — for self-hosted single host, DigitalOcean,
  AWS, GCP, and Azure, grounded only in the play (D1, D3, §5, D8).
- The README sibling registry now names the twenty-one implementations of
  the playbook series — the three new devops companions,
  [`beautiful-devops-cli`](https://github.com/Facta-Dev/beautiful-devops-cli),
  [`beautiful-devops-mobile`](https://github.com/Facta-Dev/beautiful-devops-mobile),
  and [`beautiful-devops-extension`](https://github.com/Facta-Dev/beautiful-devops-extension),
  joined the Beautiful series, and the README's count reads twenty-one.
- The eval-runner grader front matter across all three skills' eval cases
  is normalized to the `focus: trace` enum the installed CLI accepts, so
  the graders pass validation instead of the harness rejecting the older
  `recall`/`procedure` values.
- `github-actions-reviewer` joins the backend agent layer
  (`.claude/agents/backend/`), authored from
  `PLAYBOOK_DEVOPS_INFRA.md` (§12, §13, Appendix D): it judges the
  CI/CD surface the policy engine cannot evaluate in context — OIDC trust
  per provider (the Appendix D AWS sketch and its GCP/Azure equivalents),
  `pull_request_target` trust boundaries, secret exposure paths, deploy key
  scoping, runner isolation, and the §12 automation posture (agents read
  plans and open PRs; never apply, rotate or hold production credentials) —
  reporting in the pack's one-line BLOCK/WARN/PASS reviewer format with an
  APPROVE/BLOCK verdict and an explicit cannot-judge residue.
- Established the changelog convention: every change to this repository
  ships a dated entry here in the same change; README.md carries the
  synthesis and link.
- `terraform-reviewer` joins the backend agent plane (`.claude/agents/backend/`),
  authored from this repo's play — the judgment layer above the policy engine's
  machine rules: plan-vs-apply discipline, state and version locking, module
  and provider pinning, OIDC federation design for CI versus long-lived keys
  (§3, §4 of the play + Appendix D), secret-store integration, and
  provider-portability debt, reported one finding per line in the pack's
  BLOCK/WARN/PASS shape with an APPROVE/BLOCK verdict and its residue stated.
- `kubernetes-reviewer` joins the backend agent plane (`.claude/agents/backend/`),
  authored from the platform play itself (`PLAYBOOK_DEVOPS_INFRA.md`, no adaptation
  lineage): it judges Kubernetes workload posture beyond the engine's eight manifest
  machine rules — requests/limits and QoS, probe design and shutdown, security
  contexts, namespace tenancy, admission coverage, canary routing and image
  provenance at admission — citing §5 and Appendices A–C per finding in the pack's
  BLOCK/WARN/PASS shape with an APPROVE/BLOCK verdict and its residue stated.

## [Unreleased]

## [0.1.3] - 2026-12-14

Released with this date's content: see the details below.


- Added an Open Code Review (`ocr`) pre-pass to the `review` skill: `ocr delegate preview|rule` selects the reviewable files and seeds the rule set, and a native `ocr review --model <tier>` pass can fold its line-level findings into the verdict.
## [0.1.2] - 2026-12-01

- Normalized element-anchored finding lines to file-absolute coordinates for non-first YAML documents (a multi-document test now covers it).

## [0.1.1] - 2026-12-01

- Fixed the policy engine and the three skills from functional tests: element-anchored finding lines, YAML-only directory scans that skip generated lock files, comments inside sequence items, tree-wide default-deny and signed-image checks (including total absence), required_providers pins, a platform registry allowlist override, and the evidence rules for drills, parity and Kyverno enforcement.

### Fixed

- **Engine: element-anchored findings.** The engine's parser locs map now
  anchors violations at the offending element (the `image:`,
  `privileged:`, `stringData:`, `hostPath:`, or env `value:` line) instead
  of the document start; regression tests assert the image line.
- **Engine: tree-level evaluation.** Directory scans now evaluate
  `networkpolicy-default-deny` (a namespace's workloads and its policy may
  live in different files) and `images-signed-admission` across the whole
  scanned tree; a workload tree with no enforcing signed-image policy
  reports an absence finding, and policies without `verifyImages` (a
  deny-latest ClusterPolicy) are no longer flagged for missing
  verification. A `verifyImages` rule that carries no `imageReferences` is
  flagged for not targeting images.
- **Engine: scan surface.** Directory scans read only `.yaml`/`.yml` and
  `.tf`/`.hcl` files; markdown, shell, JSON, and generated artifacts such
  as `.terraform.lock.hcl` are ignored. `.tf`-shaped text quoted in review
  notes no longer produces findings.
- **Engine: YAML subset parser.** Comment lines between mapping keys inside
  a sequence item no longer break parsing; a fixture with comments between
  keys was added to the passing fixtures.
- **Engine: required_providers.** A pinned `required_providers` version
  constraint satisfies `iac-pinned`; the OpenTofu-deprecated in-provider
  `version` attribute is no longer required when it exists there.
- **Engine: allowlist override.** The registry allowlist can be overridden
  per platform by `lints/platform.yaml` or the `DEVOPS_ALLOWED_REGISTRIES`
  environment variable; the finding names the allowlist applied.
- **Skills: evidence wording.** The admission set requires a Kyverno apply
  (`rekor.url` on keyless attestors, `match` kind matched to the pattern
  path) before claiming enforcement, and a backup may be called "tested
  with a restore drill" only when the drill ran and its evidence file
  exists. The port skill requires pin provenance (registry source and
  resolution date), a hand-built legacy manifest as source-side admission
  proof, real legacy output for the parity gate, and states that a drill
  that cannot run is not evidence. The review skill names
  `examples/review-infra.md` the canonical report shape and documents the
  element-anchored engine lines.

## [0.1.0] - 2026-12-01

### Added

- **Three skills for the platform and infrastructure contract.**
  `devops-best-practices` teaches everything as code with a read-only console
  in production, cloud-agnostic contracts with cloud-specific modules, least
  privilege by identity (workload identity, OIDC for CI, per-slice database
  roles), default deny for network and admission, the Kubernetes baseline
  (Gateway API, GitOps, the §5.3 admission set), managed data stores with
  tested backups, observability provisioned with the cluster, DR runbooks
  with RTO/RPO drills, isolated sandbox pools for untrusted workloads, and
  FinOps. `devops-review` reviews IaC, manifests, policies, pipelines,
  backups, and DR runbooks in a prioritized report where data exposure and
  lateral movement rank above everything. `devops-port` moves
  console-managed, laptop-kubectl, and Compose-stacks into the as-code
  contract — identity, secrets, GitOps, admission, and the backup story —
  porting behaviors first with a PORTING.md.
- **Playbook digests.** Five reference digests under
  `skills/devops-best-practices/references/` (landing zone and identity, IaC
  and the Kubernetes baseline, data services / observability / DR, isolated
  pools and FinOps, the review checklist), each citing the playbook section
  it restates.
- **A policy pack with proven rules.** `lints/engine.py` — a stdlib Python
  engine with ten rules, each mapping 1:1 to a playbook section
  (`PLAYBOOK_DEVOPS_INFRA.md` §4.4, §5.3), each with a failing and a passing
  fixture under `lints/fixtures/`, and `scripts/check-lints.sh` proving
  every rule fires and stays silent where required. Every rule ports to
  Conftest/OPA (Rego), Checkov/Trivy, or Kyverno.
- **The YAML example gate.** `scripts/check-examples.py` validates every
  YAML code block in the README, CONTRIBUTING, `examples/`, and the skills:
  each parses through the engine's YAML subset parser and stays silent
  under all policy rules, or carries a skip reason in
  `scripts/examples.json` (first_line pins block order).
- **Gates and tests.** `scripts/check-skill.py` (frontmatter, links, evals,
  manifests), `scripts/check-lints.sh`, `scripts/check-examples.py`, and a
  `tests/` suite covering the checker and packager, the example gate, and
  the policy engine (rules, fixtures, rule table, exit codes).
- **A worked review.** `examples/review-infra.md`, produced with
  `devops-review` on a plausible flawed platform, marked as an example.
- **Eval cases.** One per skill: `wire-platform-baseline`,
  `review-platform-module`, `port-compose-stack`.
- A plugin icon generated by `assets/icon.py`.

[Unreleased]: https://github.com/Facta-Dev/beautiful-devops/compare/v0.1.3...HEAD
[0.1.0]: https://github.com/Facta-Dev/beautiful-devops/releases/tag/v0.1.0
[0.1.1]: https://github.com/Facta-Dev/beautiful-devops/compare/v0.1.0...v0.1.1
[0.1.2]: https://github.com/Facta-Dev/beautiful-devops/compare/v0.1.1...v0.1.2
[0.1.3]: https://github.com/Facta-Dev/beautiful-devops/compare/v0.1.2...v0.1.3
