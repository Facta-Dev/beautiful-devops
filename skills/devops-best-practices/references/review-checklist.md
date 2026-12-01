# Review checklist (playbook §13, §14, Appendices A–F)

Digest of [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
§13 (anti-patterns), §14 (definition of done and checklists), and the
appendices the review calls artifacts of record. The
[`devops-review`](../SKILL.md) and [`devops-port`](../../devops-port/SKILL.md)
skills operationalize this digest.

## Anti-patterns (§13) — reject in review

| Anti-pattern | Why it fails |
|---|---|
| Console changes in production; unmanaged resources | Drift, no audit trail |
| Ingress NGINX (or any unmaintained ingress) for new work | No security fixes after retirement |
| Public databases/buckets; shared admin DB credentials | Data exposure |
| One namespace and flat network for everything | Lateral movement |
| Admission policies in "audit only" forever | No enforcement |
| Secrets in Git, env files, images or Terraform state in plaintext | Credential leakage |
| Untested backups; no restore drills | Backups that don't restore |
| Multi-AZ claims without topology spread/PDBs | Single point of failure in practice |
| Sandbox workloads on general nodes with egress | Escape and exfiltration paths |
| Unpinned add-ons; skipped Kubernetes upgrades | Unsupported, vulnerable clusters |
| Observability without redaction and retention policy | Privacy and cost problems |
| Previews that never die | Cost leak |
| Production applies from laptops | Unreviewed changes |

## Definition of done (§14)

### New environment / cluster DoD (§14.1)

- Account / project and network created by IaC with org guardrails; audit
  logging to the security account.
- Cluster on a supported version, private access, multi-AZ node pools
  (`general`, `workers`, optional `sandbox`).
- Gateway API, cert-manager, external-dns, External Secrets, KEDA /
  autoscaling, policy engine, OTel pipeline, and the backup add-on installed
  via GitOps.
- Admission policies enforced (restricted, signed images, no `latest`,
  resources); default-deny NetworkPolicy.
- Postgres / Redis / object storage provisioned with backups, encryption,
  private endpoints, per-slice roles.
- Dashboards, SLOs, alerts, on-call routing and runbooks provisioned as
  code.
- Budgets, tags and TTLs configured; DR tier assigned; first restore drill
  scheduled.

### Quarterly checklist (§14.2)

- Kubernetes / add-on / node image upgrades current; no deprecated APIs.
- Restore drill executed and evidence stored; RTO/RPO compared with
  targets.
- IAM, break-glass, secret rotation and registry retention reviewed.
- Policy exceptions reviewed and expired; drift report clean.
- Cost review and rightsizing done; unused resources removed.

### Platform acceptance checklist (§14.3)

- Everything reproducible from Git; no manual production changes; drift
  detection active.
- Least-privilege identities (OIDC for CI, workload identity for pods,
  per-slice DB roles).
- Default-deny network and admission; signed-image enforcement; egress
  controls.
- Observability, audit retention and alerting meet `PLAYBOOK_SECURITY` §14
  and `PLAYBOOK_AUDIT` §8.
- DR tiers documented and exercised; incident process live.
- Sandbox pool isolation validated before any untrusted workload runs.

## The appendix artifacts

A review asks for these by name; each is an artifact of record, not a
sketch:

- **Gateway API canary route** (Appendix A): progressive delivery with
  weighted `backendRefs` (95/5), analysis able to abort automatically.
- **Default-deny + allow example** (Appendix B): a `podSelector: {}`
  deny-all with `policyTypes: [Ingress, Egress]`, plus per-workload allows
  (gateway → 8080, data → 5432/6379, observability → 4317). The engine's
  `networkpolicy-default-deny` rule enforces the deny half per namespace.
- **Kyverno signed-image policy** (Appendix C): `ClusterPolicy` with
  `validationFailureAction: Enforce`, `verifyImages` against
  `ghcr.io/heimdall/*`, keyless attestors pinned to the CI identity,
  `verifyDigest` + `mutateDigest`. Engine rule `images-signed-admission`
  checks the enforcement and `verifyImages` half.
- **OIDC trust for CI** (Appendix D): the role's condition pins
  `sub` to `repo:<org>/<repo>:environment:production`; the attached policy
  has no wildcards. Engine rule `iam-wildcard` is this row's checker.
- **DR runbook skeleton** (Appendix E): per tier-1 service — triggers,
  declaration authority, preconditions (backups, replication lag), steps
  (restore DB to time, rebuild cluster from IaC/GitOps, re-point
  DNS/Gateway, rotate secrets, re-enable jobs with idempotency guards,
  verify with synthetic tests), rollback/abort criteria, communication
  plan, post-recovery verification, evidence to store.
- **Environment matrix** (Appendix F): preview (ephemeral namespace,
  synthetic, TTL), staging (dedicated, synthetic prod-shaped, SSO), prod
  (dedicated, multi-AZ, JIT read-only default), sandbox (isolated pool, no
  data, gateway-only).

## Machine-checkable subset

The policy pack in [`lints/`](../../../lints/engine.py) proves, from
fixtures, that the review's mechanical rules fire:

| Rule | Playbook section |
|---|---|
| `images-mutable-tag` | §5.3 no mutable tags |
| `images-registry-allowlist` | §5.3 signed images / approved registry |
| `resources-requests-limits` | §5.3 resources |
| `pod-security-restricted` | §5.3 Pod Security `restricted` |
| `host-access-denied` | §5.3 host access |
| `networkpolicy-default-deny` | §5.3 network |
| `iam-wildcard` | §4.4 security policy row, Appendix D |
| `iac-pinned` | §4.2, D2 |
| `no-inline-secrets` | §3.3, §13 secrets row |
| `images-signed-admission` | §5.3 signed images, Appendix C |

Every rule maps 1:1 to a playbook section and ports to Conftest/OPA or
Kyverno; the harness is the proof the rules fire. Everything else in this
digest needs a human reading — drills, evidence, drift.

## Working a review diff (§13, §14)

Run the mechanical layer first (`python3 lints/engine.py <files>` — the
table above is what fires), then read what the engine cannot see: identity
design, evidence of drills, drift and preview TTLs, and the quarterly
checklist state for the platform the diff touches. Rank by §2 of the
review skill (data exposure, lateral movement, admission, drift,
recovery...), group repeats, cite `file:line` plus the playbook section on
every finding, and end with the rules the change already satisfies. A
review that cannot tick §14.3's first line — "everything reproducible from
Git; no manual production changes; drift detection active" — is a report
about a platform under remediation, not a ship verdict.

## Evidence the checklist produces

Each DoD line leaves an artifact, and the quarterly review re-runs against
artifacts, not intentions: the restore drill stores its evidence (§14.2,
§9.2) next to the measured RTO/RPO it produced, the drift report (clean or
with open issues and owners) is attached to the review, the policy-exception
list shows expiry dates rather than permanent waivers, and the cost review
carries the rightsizing decisions it drove. A checklist row without its
artifact is a §9-adjacent finding — the same logic as a backup that has not
been restored in a drill.

## Porting against the checklist (§14, PORTING.md)

A port is a checklist review of two platforms at once: the source's
management surface (console, laptop applies, shared keys, "RDS defaults")
maps row by row to the target's DoD items, and the map is the PORTING.md
skeleton — what changed, what did not, and the gaps that remain with owners
and deadlines. Every anti-pattern in the §13 table is readable as a port
acceptance test: the port is not done while any row still describes the
source platform.
