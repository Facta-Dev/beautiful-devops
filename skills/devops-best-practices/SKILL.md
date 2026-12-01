---
name: devops-best-practices
description: >-
  Build and run the platform layer for a product: landing zone and workload
  identity, IaC modules and policy as code, the Kubernetes baseline (Gateway
  API, GitOps, admission policies, default-deny networking), managed data
  stores with tested backups, observability provisioned with the cluster,
  DR runbooks with RTO/RPO drills, isolated pools for untrusted workloads
  (MCP sandbox), and FinOps. Use this skill whenever you add or change Terraform/
  OpenTofu modules, Kubernetes manifests, admission policies, network policies,
  CI deploy pipelines, backups, DR runbooks, or sandbox node pools, or when
  someone asks whether a platform is production-ready. Synthesized from the
  facta platform and infrastructure playbook.
---

# Platform and infrastructure best practices

> Playbook set: start with
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> the catalog, precedence and cross-playbook invariants — then
> [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md),
> which this skill restates. The backend workloads the platform hosts live in
> [`PLAYBOOK_BACKEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_BACKEND.md);
> the security and testing contracts are
> [`PLAYBOOK_SECURITY.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_SECURITY.md)
> and [`PLAYBOOK_TESTS.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_TESTS.md).
> `§N` cites a playbook section. Dated claims the playbook marks carry that
> mark: Kubernetes version numbers, add-on versions, and the retired Ingress
> NGINX note are pinned and verified at adoption, not memorized.

This skill teaches the contract the platform layer must satisfy before any
workload runs on it. Deeper digests live in `references/`:

- [`landing-zone-and-identity.md`](references/landing-zone-and-identity.md) —
  accounts, identity, secrets, audit (§3).
- [`iac-and-kubernetes.md`](references/iac-and-kubernetes.md) — IaC layout,
  pipeline, policy as code, cluster baseline (§4, §5).
- [`data-observability-and-dr.md`](references/data-observability-and-dr.md) —
  data services, networking and edge, observability, DR (§6–§9).
- [`isolated-pools-and-finops.md`](references/isolated-pools-and-finops.md) —
  sandbox pools and cost (§10, §11), plus agents and automation (§12).
- [`review-checklist.md`](references/review-checklist.md) — the DoD and
  quarterly checklists, anti-patterns, and the DR runbook skeleton (§13, §14,
  Appendices A–F).

## 1. The ten rules that carry the contract (preamble)

1. **Everything is code in Git** (§1): IaC, manifests, policies, dashboards,
   alerts. The cloud console is read-only in production.
2. **Cloud-agnostic contracts, cloud-specific modules** (§1): the workload
   contract (OCI image, Kubernetes API, Postgres wire protocol, Redis
   protocol, S3-compatible storage, OIDC) is stable; each cloud gets one
   module set that implements it.
3. **Least privilege by identity, not by network location** (§1, §3.2):
   workload identity for pods, OIDC for CI, per-slice database roles, no
   shared admin credentials.
4. **Default deny** (§1, §5.3): network, admission, egress and permissions
   deny first; allow lists are reviewed code.
5. **Data stores are managed or operator-run with tested backups** (§1, §6):
   a backup that has not been restored in a drill does not exist.
6. **Observability and audit are platform features** (§1, §8), provisioned
   with the cluster, not retrofitted.
7. **Isolation tiers for untrusted workloads are first-class** (§1, §10):
   sandbox pools, separate node groups, strong runtime isolation.
8. **Cost is a design input** (§1, §11): tags, budgets, autoscaling floors,
   TTL on ephemeral previews.
9. **Upgrade on a cadence** (§1, §5.1): unsupported versions are incidents.
10. **Agents never hold production credentials** (§12): agents read plans,
    drift reports and cost data and open PRs; `apply` belongs to the pipeline.

## 2. Tiers: what is the minimum (§2)

T0 is Docker Compose for local/dev with synthetic data, pinned images and no
real secrets. **T1 minimum production** is: one managed Kubernetes cluster
(≥ 3 nodes across ≥ 2 AZs), Gateway API, GitOps, signed-image admission,
default-deny NetworkPolicy, managed Postgres/Redis with backups, an
OpenTelemetry collector, alerting with on-call, and IaC for all of it. T2 adds
a separate staging cluster/account, autoscaling, dedicated node pools,
SLOs and progressive delivery. T3 is multi-region for tier-1 by ADR.
When asked for "production-ready", hold the platform to the T1 list.

## 3. Landing zone, identity and secrets (§3)

- One account/project per environment: `prod`, `staging`, `dev/preview`,
  `shared-services`, `security/audit`, `sandbox` as tier requires (§3.1).
  Organization guardrails deny public data stores, unencrypted storage, and
  disabled audit logs.
- Identity per actor (§3.2): CI federates over **OIDC** into roles scoped to
  repo + environment — never stored cloud keys; pods get **workload
  identity** (IRSA / EKS Pod Identity, GKE / AKS workload identity), one
  identity per workload; humans get SSO + MFA with time-bound elevation; the
  databases get **per-slice roles** — a runtime role and a separate migration
  role, no superuser in apps, `BYPASSRLS` never.
- Secrets live in the cloud secret manager and reach namespaces through
  **External Secrets** or the Secrets Store CSI driver (§3.3). KMS keys per
  environment and data class, separate keys for signing vs encryption,
  deletion protection. Tenant provider keys never reach clients or logs.
- Cloud audit logs, Kubernetes API audit logs, IAM changes and break-glass
  use ship to the security/audit account, append-only, alarmed (§3.4).

## 4. Infrastructure as code (§4)

- Layout (§4.1): `modules/` versioned and pinned; `live/<env>/` one root per
  account/env; `policies/` for OPA/Conftest, Checkov custom checks and
  Kyverno; `gitops/` for cluster add-ons and app-of-apps; `docs/{adr,runbooks,dr}`.
- Pipeline (§4.2): `fmt/validate → policy checks → plan (read-only
  credentials) → human review of plan → apply (protected environment) →
  drift detection → evidence`. Plans are PR artifacts; applies run only from
  `main` through the pipeline; production applies need infra-owner approval
  and security approval for security-boundary changes. Never apply from a
  laptop.
- State is remote, encrypted, locked, one per root, pipeline-only access.
  Drift detection runs nightly and pages when security controls drift.
- Mandatory tags (§4.3): `env`, `service`, `slice`, `owner`, `cost-center`,
  `data-class`, `managed-by=iac`; data-class drives backup and retention
  policy.
- Policy as code is blocking (§4.4): no public buckets or DBs, encryption at
  rest and in transit, no wildcard IAM, no open security groups; manifests
  pass the admission set (§5.3); tags present; retention and backup
  configuration present.

## 5. The Kubernetes baseline (§5)

- **Cluster lifecycle** (§5.1): stay inside the provider's standard support
  window (typically the latest three minors (verify per provider)); test
  upgrades in staging first; patch node images monthly; pin add-on versions.
- **Node pools** (§5.1): `general`, `workers` (spot allowed with disruption
  tolerance), `sandbox` (isolated, tainted, dedicated). Topology spread
  constraints and PodDisruptionBudgets on every replicated workload —
  multi-AZ claims without them are a single point of failure (§13).
- **Ingress** (§5.5): Gateway API with a conformant controller. Ingress
  NGINX is retired (2026-03-24): new work never targets it; existing setups
  migrate with `ingress2gateway` and a deadline.
- **Add-ons** (§5.2) managed by GitOps: Gateway API controller +
  cert-manager + external-dns; a CNI with NetworkPolicy; the admission
  engine; External Secrets; metrics server + KEDA; the OTel pipeline;
  Argo CD or Flux; Velero or cloud-native backup; runtime security
  (Falco/Tetragon-class).
- **Admission policies** (§5.3) enforced, not audit-only:

| Policy | Rule |
|---|---|
| Pod Security | namespaces enforce `restricted`: non-root, no privilege escalation, drop all capabilities, seccomp `RuntimeDefault`, read-only root FS where possible |
| Signed images | only images from the approved registry, signature and provenance verified against the CI identity, by digest; keyless attestors carry `rekor.url`; the policy's `match` kind matches what `imageReferences` receives (verify against a Pod, which carries the same `spec.containers`, not a Deployment's `spec.template.spec`) |
| No mutable tags | deny `latest` and tag-only references in production |
| Resources | requests and limits required; LimitRange/ResourceQuota per namespace |
| Network | default-deny NetworkPolicy per namespace; explicit allows reviewed |
| Service accounts | one per workload; automount token disabled unless needed |
| Host access | deny `hostNetwork`, `hostPID`, `hostPath`, privileged, unsafe sysctls |
| Probes and shutdown | readiness/liveness/startup probes and `terminationGracePeriodSeconds` required for services |

Enforcement is a **verified property, not a declared one**: before claiming a
signed-image policy enforces, run a Kyverno apply dry-run (or `kubectl apply
--dry-run=server`) against one manifest that passes and one that deliberately
violates it, and record both outcomes. The pass that rejects the violating
manifest is the evidence; a policy that has only been written has no mode.

- **Namespaces** (§5.4): one per deployable per environment, ResourceQuotas
  and NetworkPolicies per namespace; preview environments get ephemeral
  namespaces with TTL and synthetic seed data.
- The default-deny baseline and the signed-image ClusterPolicy are codified
  in this repo's policy pack: see
  [`lints/`](../../lints/engine.py) (rules
  `networkpolicy-default-deny`, `images-signed-admission`,
  `pod-security-restricted`, `host-access-denied`,
  `resources-requests-limits`, `images-mutable-tag`,
  `images-registry-allowlist`), each mapping 1:1 to a section above.

## 6. Data services (§6)

- **PostgreSQL** (§6.1): managed HA with PITR, per-slice schemas and roles
  provisioned by IaC, RLS policies applied by migrations, migrations run only
  in the `migrate` job with a DDL role, TLS required, private endpoints only,
  cross-region backup copies for tier-1, restore drills quarterly with a
  measured RTO.
- **Redis/Dragonfly** (§6.2): TLS, ACL users per slice restricted to key
  prefixes and commands, eviction policy explicit (`noeviction` for queues
  and locks), private network only. The database remains the truth: losing
  Redis may delay or repeat work, never corrupt state.
- **Object storage** (§6.3): private by default, encryption, versioning,
  lifecycle rules, workload-identity access, separate buckets per data class,
  malware scanning for uploads.
- **Vector search** (§6.4): `pgvector` default; dedicated engines by ADR with
  the same controls. **Messaging** (§6.5): Redis Streams default, per-topic
  ACLs, DLQs, lag and age monitored.

## 7. Observability, reliability, DR (§8, §9)

- The pipeline is OTel Collector → metrics, logs, traces, plus Grafana;
  vendor backends allowed behind OTLP (§8). Dashboards and alerts are
  provisioned as code per slice at slice creation. Logs pass PII/secret
  redaction processors before storage; observability without redaction and
  retention policy is an anti-pattern (§13).
- Alerts page from SLO burn rates with runbook links and a severity matrix.
- DR tiers (§9.1): tier-1 RPO ≤ 5 min / RTO ≤ 1 h; tier-2 ≤ 1 h / ≤ 4 h;
  tier-3 ≤ 24 h / ≤ 24 h — starting points to calibrate.
- Backups (§9.2) are scripted and rehearsed quarterly in an isolated account
  with recorded evidence. "Tested backup" is an evidence claim: it may only
  be written when a drill actually ran and its evidence file exists (date,
  measured RTO, artifacts) — a scheduled drill is not evidence, and a backup
  that has not been restored in a drill does not exist. Run game days for node/AZ failure, Redis loss,
  provider outage, DB failover, certificate expiry. DR runbooks are versioned
  in `infra/docs/dr` (skeleton in Appendix E of the playbook).
- Circuit breakers and degraded modes are tested, not just configured.

## 8. Isolated pools for untrusted workloads (§10)

Any user-influenced code — MCP Code Mode sandboxes, headless browsers — runs
on a dedicated `sandbox` pool: taints/tolerations, no shared data-plane
nodes, separate subnet. **No egress**, no metadata endpoints, no cluster API;
ingress only from the gateway. No workload identity, no secrets mounted.
CPU/memory/PID limits and short TTL pods. `RuntimeClass` with gVisor/Kata-class
isolation for high-risk tenants; hardened containers for the default tier.
Runtime security kills and quarantines on anomalies. Sandbox workloads on
general nodes with egress are an escape and exfiltration path (§13). The
Kubernetes Agent Sandbox project may provide primitives **(verify maturity)**.

## 9. Cost and FinOps (§11)

Mandatory tags; budgets and anomaly alerts per account and namespace;
monthly rightsizing; spot for stateless workers with PDBs; scheduled
scale-down for non-prod; **TTL on preview environments** — previews that
never die are a cost leak (§13). Storage lifecycle policies; retention
tiers; egress cost awareness. Cost per accepted change, tenant and slice is
reported in release reviews.

## 10. Anti-patterns (§13)

Reject in review: console changes in production; Ingress NGINX for new work;
public databases/buckets or shared admin credentials; one namespace with a
flat network; admission policies that stay audit-only forever; secrets in
Git, env files, images or Terraform state; untested backups; multi-AZ claims
without topology spread or PDBs; sandboxes on general nodes with egress;
unpinned add-ons; observability without redaction; previews that never die;
production applies from laptops.

## 11. Definition of done (§14)

A new environment is done when: account, network and cluster are in IaC with
audit logging to the security account; admission policies enforce the
restricted set, signed images, no `latest`, and resources; default-deny
NetworkPolicy exists; data stores have backups, encryption, private
endpoints, per-slice roles; dashboards, SLOs, alerts, on-call routing and
runbooks are provisioned as code; budgets, tags and TTLs are configured; the
DR tier is assigned; the first restore drill is scheduled, and a
"tested backup" claim in the checklist means a drill ran and its evidence
file is stored. The quarterly
checklist (§14.2) and platform acceptance checklist (§14.3) live in
[`review-checklist.md`](references/review-checklist.md); run
[`devops-review`](../devops-review/SKILL.md) against them.

## 12. Worked example

[`examples/review-infra.md`](../../examples/review-infra.md) is a full worked
review of a plausible flawed platform, produced with the
[`devops-review`](../devops-review/SKILL.md) skill.

A compliant T1 workload snippet (validated by this repo's policy engine):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: api
spec:
  replicas: 3
  selector:
    matchLabels: { app: api }
  template:
    metadata:
      labels: { app: api }
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: api
          image: ghcr.io/heimdall/api@sha256:0f4c2f6e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef: { name: db-creds, key: password }
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: api
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
---
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-images
spec:
  validationFailureAction: Enforce
  rules:
    - name: verify-cosign-keyless
      match: { any: [{ resources: { kinds: [Pod] } }] }
      verifyImages:
        - imageReferences: ["ghcr.io/heimdall/*"]
          mutateDigest: true
          verifyDigest: true
          attestors:
            - entries:
                - keyless:
                    subject: "https://github.com/heimdall/*/.github/workflows/release.yml@refs/tags/*"
                    issuer: "https://token.actions.githubusercontent.com"
                    rekor:
                      url: "https://rekor.sigstore.dev"
```

The digest pin, the registry allowlist, the resource bounds, the restricted
pod security context, the secret reference, the default-deny sibling policy,
and the enforcing signed-image policy (keyless attestor with `rekor.url`,
matched against Pods — the level where admission sees `spec.containers`) are
§5.3 requirements the engine enforces — not style preferences. The policy is
enforcing because a Kyverno apply has accepted a passing manifest and
rejected a violating one; until that apply ran, this was a draft.
