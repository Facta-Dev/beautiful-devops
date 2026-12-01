# Isolated pools and FinOps (playbook §10, §11, §12, §14)

Digest of [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
§10 (isolated pools for untrusted workloads), §11 (cost management), §12
(working with Claude Code and automation) and the DoD lines that touch them.
The isolation doctrine serves one purpose: user-influenced code — MCP Code
Mode sandboxes, headless browsers, anything a tenant can steer — must not
share a blast radius with the data plane.

## The isolation contract (§10)

For sandboxed code execution (`PLAYBOOK_MCP_CODE_MODE_RUST` §5), headless
browsers, or any user-influenced code:

| Control | Requirement |
|---|---|
| Node pool | dedicated `sandbox` pool, taints/tolerations, **no shared nodes** with data-plane workloads, separate subnet / security group |
| Runtime isolation | `RuntimeClass` with gVisor/Kata/Firecracker-class isolation for high-risk tenants; hardened containers (seccomp/landlock, non-root, read-only FS) for the default tier |
| Network | **no egress**, no access to metadata endpoints or the cluster API; ingress only from the gateway over a restricted port/socket |
| Identity | **no workload identity, no secrets mounted**; execution requests carry only what is needed |
| Resources | CPU / memory / ephemeral-storage limits, PID limits, **short TTL pods** (one execution per pod, or strict reset), autoscaling on queue depth with ceilings |
| Detection | runtime security rules for unexpected syscalls/network; **kill-and-quarantine** on anomalies |
| Lifecycle | node image rotation frequent; pods recycled after N executions |

The Kubernetes **Agent Sandbox** project and peers may provide the
primitives for per-agent isolation — evaluate by ADR **(verify maturity)**
(§10, verification note).

Why the table is absolute: sandbox workloads on general nodes with egress
are listed as the escape-and-exfiltration anti-pattern (§13). A hardening
checklist that skips the network row has renamed the risk, not moved it.
The platform-acceptance checklist requires "Sandbox pool isolation
validated before any untrusted workload runs" (§14.3) — validation, not
intention.

## Tenancy recap (§5.4)

The sandbox pool is one of the standard pools (§5.1: `general`, `workers`,
`sandbox`, optional `system`). The `sandbox` **namespace** per environment
(§5.4) is the scheduling unit; the pool is the isolation unit. Keep the two
separate in review: a sandbox namespace on the general pool is the
anti-pattern, whatever the namespace is called.

## Cost management (§11, D15)

FinOps is a design input, not a report:

- **Mandatory tags** (§4.3) drive cost allocation by `service`, `slice`,
  `env`, `tenant` (where metering exists). Untagged spend has no owner and
  no alert.
- **Budgets and anomaly alerts** per account and per namespace; budget
  limits on preview environments specifically (§4.4 governance row).
- **Rightsizing reviews monthly**; autoscaling floors/ceilings reviewed —
  floors come from measured baselines, not defaults (§9.2).
- **Spot / preemptible** for stateless workers, with PodDisruptionBudgets
  and retry-safe jobs (§5.1, §11).
- **Scheduled scale-down for non-prod**; **TTL on preview environments**
  with auto-destroy (§11, Appendix F: preview retention is a TTL, e.g.
  72 h). Previews that never die are a cost leak (§13).
- **Storage lifecycle policies**; log/metric retention tiers; egress cost
  awareness (CDN, cross-region replication) (§11).
- Report **cost per accepted change**, per tenant and per slice in release
  reviews (`DEVOPS` §9). Agents may read cost data and drift reports and
  open PRs (§12) — the FinOps loop is agent-friendly, the apply is not.

## Working with Claude Code and automation (§12)

- Agents may **read** plans, drift reports and cost data and **open PRs**
  for IaC and manifests; they never run `apply`, never rotate production
  secrets, and never hold production credentials.
- The playbook names the skill set this repo ships: `infra-plan-review`
  (summarize a plan with risks: IAM, network, data, cost),
  `k8s-policy-check` (run Conftest/Kyverno tests locally — here: the
  engine), `dr-drill-report` (compile restore-drill evidence); a read-only
  `incident-diagnosis` flow (`PLAYBOOK_MASTER` §6.3).
- IaC and policy changes ride the feature-delivery graph with a **security
  fan-out review** (`PLAYBOOK_MASTER` §6.1–§6.2) for security-boundary
  changes; CODEOWNERS require platform + security approval.

## DoD lines that close this digest (§14)

- **New environment DoD** (§14.1): "Budgets, tags and TTLs configured; DR
  tier assigned; first restore drill scheduled."
- **Quarterly** (§14.2): cost review and rightsizing done; unused resources
  removed; policy exceptions reviewed and expired.
- **Acceptance** (§14.3): everything reproducible from Git with drift
  detection active; sandbox isolation validated before any untrusted
  workload runs.

## Sandbox admission and namespace policy (§5.3, §5.4, §10)

The sandbox pool is protected twice: at scheduling, by taints that only
sandbox tolerations accept, and at admission, by the §5.3 policy set — a
sandbox Pod is doubly non-routable (no egress policy) and doubly
unprivileged (no identity, no secrets, hardened or gVisor/Kata
RuntimeClass). The namespace policy set (§5.4) adds a ResourceQuota so a
runaway sandbox cannot consume a shared pool, and PID/ephemeral-storage
limits land in the execution request, not just the pool defaults (§10).
Review both layers: a pool with tainted nodes but an untainted namespace
binding is the anti-pattern with an extra step.

## Cost signals an agent can act on (§11, §12)

Agents read cost data and open PRs (§12), so the FinOps artifacts should be
PR-shaped: budgets and anomaly alerts as code, TTL on previews enforced by
automation, lifecycle rules in the storage module, and a monthly
rightsizing review that opens issues with owners. The number the playbook
asks release reviews to carry — cost per accepted change, per tenant and
per slice (§11, `DEVOPS` §9) — lives where the release workflow already
runs, not in a spreadsheet. Anything an agent reports must be a number the
tags can attribute (§4.3); an untagged resource has no cost story at all.

## A worked sandbox manifest (the shape, not the copy)

The contract above compiles to these review-visible properties:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sandbox-exec
  namespace: sandbox
spec:
  selector:
    matchLabels: { app: sandbox-exec }
  template:
    metadata:
      labels: { app: sandbox-exec }
    spec:
      runtimeClassName: gvisor-class
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
      containers:
        - name: exec
          image: ghcr.io/heimdall/sandbox-exec@sha256:0f4c2f6e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
---

apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sandbox-egress-deny
  namespace: sandbox
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
```

Taints and tolerations live on the pool (§10); the namespace-scoped
NetworkPolicy closes egress for the whole sandbox namespace rather than
per-pod, so one misconfigured pod cannot open its own path (§13). The
digest pin and resource bounds are §5.3 requirements, unchanged for the
sandbox: the isolated pool is a *stricter* layer on top of the baseline,
never a substitute for it.
