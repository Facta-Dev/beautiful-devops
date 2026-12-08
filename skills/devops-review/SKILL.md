---
name: devops-review
description: >-
  Review a platform or infrastructure change — Terraform/OpenTofu modules,
  Kubernetes manifests, admission and network policies, CI deploy pipelines,
  backups and DR runbooks, sandbox pool config — against the facta platform
  and infrastructure playbook, and write a prioritized report where every
  finding cites the rule it breaks and shows the fix. Use whenever the user
  asks to review, audit, or check IaC, cluster manifests, a landing zone, a
  DR runbook, or a sandbox pool, or asks whether their platform is
  production-ready, even if they don't say "review". Pairs with the
  devops-best-practices skill, which covers building new platforms.
---

# Platform review

Review a platform change against the same contract the `devops-best-practices`
skill teaches, and report what to change. The output is a review, not a
rewrite: the reader decides what to fix. Only rewrite IaC or manifests when
the user asks for that.

> Playbook set: start with
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> then
> [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md).
> This skill restates that contract as a review checklist; `§N` cites the
> playbook section. Security-boundary findings also draw on
> [`PLAYBOOK_SECURITY.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_SECURITY.md)
> §12–§13. When a Python toolchain is available, run
> `python3 lints/engine.py <files>` from the beautiful-devops repo on the
> manifests under review; the rules there are the machine-checkable subset
> of §4.4 and §5.3.

## Deterministic pre-pass (Open Code Review)

Before walking the checklist, let `ocr` decide *what* to review and seed the
rule set:

1. `ocr delegate preview --format json` lists the reviewable files, the
   excluded files and the reason; review every reviewable file.
2. `ocr delegate rule --format json <path...>` returns the base rule group per
   language; treat it as the minimum bar under this skill's categories.
3. For a deeper pass, `ocr review --audience agent --format json --model <tier>`
   runs OCR's native pipeline over the same diff; fold its critical/high
   findings into the verdict.

Delegation is LLM-free. Native review reuses the Claude Code endpoint when
`ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` are set, and takes the model
from `--model`. If `ocr` is not on `PATH`, note it and continue with the
checklist. A critical/high finding from either mode is a BLOCK.

## 1. Decide the scope

- **What to read.** Review exactly what the user pointed at: a Terraform /
  OpenTofu module or live root, a manifests directory, a policy file, a
  deploy pipeline, a DR runbook, a diff — or the whole platform. For a diff,
  review the changed lines and anything they break.
- **Which layer.** Landing zone and identity (§3), IaC and pipeline (§4),
  cluster baseline (§5), data services (§6), edge (§7), observability (§8),
  DR (§9), sandbox pools (§10), cost (§11). The threats differ: a landing
  zone review hunts privilege and audit gaps; a manifests review hunts
  admission-policy violations; a DR review hunts backups that do not restore.
- **Machine-checkable first.** Run the engine on YAML and `.tf` files under
  review; every finding the engine reports is a finding in the report, but
  the engine does not see everything — identity design, DR drills and cost
  posture need reading.

## 2. Priority order — what fails first

Rank findings by what can be lost:

1. **Data exposure** — public databases or buckets, shared admin DB
   credentials, secrets in Git, env files, images, or Terraform state (§3.3,
   §13, SECURITY §13). This is the worst tier: it is a breach.
2. **Lateral movement** — one namespace and a flat network, missing
   default-deny NetworkPolicy, sandbox workloads on general nodes with
   egress, no host-access isolation (§5.3, §10, §13).
3. **Supply and admission gaps** — unsigned or unapproved-registry images,
   mutable tags, admission policies that are audit-only forever, no policy
   as code in CI (§4.4, §5.3, §13).
4. **Drift and unmanaged production** — console changes, unmanaged
   resources, production applies from laptops, no drift detection (§4.2, §13).
5. **Untested recovery** — backups without restore drills, no PITR,
   multi-region claims without tested failover, no DR runbook (§6.1, §9, §13).
6. **Wildcard privilege** — wildcard IAM actions or resources, admin
   bindings, automounted tokens without need (§3.2, §4.4, Appendix D).
7. **Unbounded workloads** — no resource requests/limits, no PDBs or
   topology spread on replicated workloads, no probes on services (§5.1,
   §5.3, §13).
8. **Observability and audit gaps** — no redaction or retention policy on
   logs, audit logs not shipped or not immutable, no SLO-based alerting
   (§3.4, §8, §13, SECURITY §14).
9. **Cost leaks** — missing tags, previews without TTL, no budgets (§11, §13).

Findings in tiers 1–2 are **must fix**: the platform is not shippable with
them. A diff that breaks a policy the engine enforces is must-fix too.

## 3. What to check in IaC and CI

- Everything reproducible from Git; no manual production changes; drift
  detection scheduled (§14.3).
- `required_version` and every provider pinned; modules versioned and
  referenced by version (§4.2, engine rule `iac-pinned`).
- State remote, encrypted, locked, per root, pipeline-identity access only
  (§4.2).
- CI federates OIDC into scoped roles; no stored cloud keys; the agent or
  human applying changes has no production credentials (§3.2, §12).
- No wildcard `Action`/`Resource` in any policy the module produces
  (§4.4, engine rule `iam-wildcard`).
- Mandatory tags on everything taggable; data-class tags drive backup
  policy (§4.3).
- Policy-as-code checks block the pipeline: Conftest/OPA or the equivalent,
  IaC and manifests both (§4.4, D13).

## 4. What to check in manifests

- Every workload: requests and limits on CPU and memory; non-root with
  privilege escalation disabled and a read-only root filesystem; no
  `privileged`, `hostPath`, `hostNetwork`, `hostPID`; digest-pinned image
  from the approved registry; one service account per workload with token
  automount off unless needed (§5.3).
- A default-deny NetworkPolicy for every namespace that has workloads;
  explicit allows reviewed (§5.3, Appendix B).
- Admission enforcement: signed-image policy with
  `validationFailureAction: Enforce` and `verifyImages` (§5.3, Appendix C).
- Probes and `terminationGracePeriodSeconds` on services; PDBs and topology
  spread on replicated workloads; quotas on namespaces (§5.1, §5.3).
- Secrets referenced from `valueFrom`, synced by External Secrets; no
  `stringData`, no literal secret values in env (§3.3, engine rule
  `no-inline-secrets`).
- Gateway API for north-south routing; no new Ingress NGINX resources
  (§5.5, D4).

## 5. What to check in data, DR and sandbox config

- Data stores: managed or operator-run by ADR, HA, PITR, private endpoints,
  per-slice roles, TLS (§6).
- Backups: configuration present, cross-region copies for tier-1, and — the
  one that matters — restore drills executed quarterly with recorded
  evidence and a measured RTO/RPO (§6.1, §9.2). A backup not restored in a
  drill does not exist.
- DR runbook exists per tier-1 service with triggers, declaration
  authority, steps, abort criteria, comms and evidence (Appendix E).
- Sandbox pools: dedicated and tainted, runtime isolation class, no egress,
  no identity or secrets, resource and PID limits, pod recycling (§10).

## 6. Procedure

1. **Scan, then read.** Run `python3 lints/engine.py <files>` on the
   manifests and `.tf` files; note every report as a finding. Then read the
   rest of the platform fully — identity, pipelines, backup config — the
   engine only sees the file surface.
2. **Trace one credential.** Pick a workload and follow its access: workload
   identity → IAM policy → database role → network policy. Any layer missing
   or wildcarded is a finding (§3.2, §4.4).
3. **Trace one recovery.** Pick the tier-1 data store and follow: backup
   config → PITR window → last drill date → evidence. No drill is a
   must-fix (§9.2).
4. **Trace one untrusted byte.** If the platform hosts sandbox workloads,
   verify the pool isolation controls in the manifests: taints, RuntimeClass,
   egress policy (§10, §5.3).
5. **Write the report** (section 7). Cite `file:line`, the rule it breaks
   with the playbook section, and the smallest fix. Do not rewrite the files.
6. **End with what is already right.** Name the contract rules the platform
   already meets, so the reader calibrates the findings.

## 7. Report format

```markdown
# Review: <module, manifests, or platform>

Must fix
1. <finding> — <file:line> breaks <rule (playbook §N)>:
   <the smallest fix>

Should fix
2. ...

Consider
3. ...

What the platform already does well
- <contract rules it meets>
```

Every finding gets a location, a rule citation with the playbook section,
and a fix. Group repeated issues (ten workloads without resource bounds are
one finding with a list of files). Mark dated claims — Kubernetes version,
retirement dates, add-on maturity — with `(verify)` where the playbook does.

[`examples/review-infra.md`](../../examples/review-infra.md) is the
**canonical report shape**: mirror its section order (Verdict, Must fix,
Should fix, Consider, What the platform already does well) and its finding
anatomy (heading with `file:line` and the playbook sections, quoted
snippet, consequence, smallest fix).

Engine line numbers are **element-anchored**: the engine reports the line of
the offending element (the `image:`, `privileged:`, `stringData:`, or
`hostPath:` key), not just the document start. Remaining limitation: line
numbers inside single-line flow mappings (a `{ }` map written on one line)
fall back to the document start, and `.tf` findings anchor at regex line
granularity rather than full HCL parsing.

## 8. Anti-pattern cheat sheet (§13)

Reject in review: console changes in production; Ingress NGINX for new work;
public databases or buckets, shared admin credentials; one namespace and a
flat network; audit-only admission; secrets in Git, env files, images or
state; untested backups; multi-AZ without spread/PDBs; sandboxes on general
nodes with egress; unpinned add-ons and skipped upgrades; observability
without redaction; previews that never die; production applies from laptops.

See [`examples/review-infra.md`](../../examples/review-infra.md) for a full
worked report on a plausible flawed platform.
