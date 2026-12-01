# IaC and the Kubernetes baseline (playbook §4, §5)

Digest of [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
§4 (infrastructure as code) and §5 (the Kubernetes platform baseline):
repository layout, the apply pipeline, policy as code, cluster lifecycle,
add-ons, the admission set, and tenancy.

## Repository layout (§4.1)

```text
infra/
├── modules/                 # reusable: network, cluster, nodepools, postgres, redis,
│                            # object-store, registry, dns-edge, iam-workload,
│                            # observability, sandbox-pool
├── live/                    # one root per account/env, backend config + module calls
│   ├── shared-services/  security/  dev/  staging/  prod/  sandbox/
│   └── global/              # dns, org policies
├── policies/                # OPA/Conftest, Checkov custom checks, Kyverno
├── gitops/                  # cluster add-ons and app-of-apps (Argo CD/Flux), Kustomize
└── docs/{adr,runbooks,dr}
```

Two conventions matter more than the tree: **cloud-agnostic contracts,
cloud-specific modules** (§1) — the workload contract (OCI image, Kubernetes
API, Postgres wire protocol, Redis protocol, S3-compatible storage, OIDC) is
stable, and each cloud gets one module set implementing it — and **modules
are versioned and pinned** (§4.2), with the OpenTofu/Terraform toolchain
pinned by `required_version` and providers pinned by version (D2). This
repo's engine rules `iac-pinned` and `iam-wildcard` are the machine-check
surface of §4 (§4.4, Appendix D).

## The pipeline (§4.2)

`fmt/validate → policy checks → plan (read-only credentials) → human review
of plan → apply (protected environment, scoped credentials) → drift
detection (scheduled plan) → evidence`.

- Plans are artifacts attached to the PR; applies run only from `main` via
  the pipeline; production applies need infra-owner approval, plus security
  approval for security-boundary changes. Production applies from laptops
  are an anti-pattern (§13).
- State: remote, encrypted, versioned, locked; a separate state per root;
  access limited to the pipeline identity; no secrets in state where
  avoidable — modules take references, not values.
- Drift detection runs nightly; drift opens an issue and pages when it
  affects security controls (§4.2). Drift detection active is also a
  platform-acceptance line item (§14.3).
- Modules carry the same PR/test discipline as product code: module tests
  (Terratest/OpenTofu test) and ephemeral-environment applies for module PRs.

## Conventions and tags (§4.3)

Naming `<org>-<env>-<region>-<service>`; mandatory tags `env`, `service`,
`slice`, `owner`, `cost-center`, `data-class`, `managed-by=iac` (§4.3).
`scheduled scale-down`, budgets and lifecycle policies key off the same
tags (§11); data-class tags drive encryption, retention and backup tier.
Previews that never die and untagged spend are both anti-patterns (§13).

## Policy as code, blocking (§4.4, D13)

| Check | Examples |
|---|---|
| Security | no public buckets/DBs, encryption at rest/in transit, no wildcard IAM, no open security groups, logging enabled |
| Kubernetes manifests | Pod Security `restricted`, resource requests/limits, non-root, read-only root FS, no `hostPath`/`privileged`, probes, `latest` forbidden, signed images |
| Cost/governance | tags present, instance families allowed, budget limits on previews |
| Compliance | retention on logs, backup configuration present, DR tier labels |

Conftest/OPA, Checkov/Trivy config and Kyverno policies live in
`infra/policies/` and **block** the pipeline. This repository's
[`lints/engine.py`](../../../lints/engine.py) is the stdlib Python harness
that proves those rules fire on fixtures; every rule maps 1:1 to a section
here and can be ported to Conftest/OPA (Rego) or Kyverno.

## Cluster lifecycle (§5.1)

- **Version policy**: run a supported minor — typically the provider's
  latest three (verify per provider) — upgrade at least every ~6 months,
  test in staging first. Unsupported versions are incidents (§1 rule 9).
- **Node pools**: `general` (stateless), `workers` (batch/queues; spot with
  disruption tolerance), `sandbox` (isolated, tainted, dedicated), optional
  `system`. Autoscaling with floors and ceilings (§11).
- **Multi-AZ**: ≥ 3 nodes across ≥ 2 AZs; topology spread constraints and
  PodDisruptionBudgets on every replicated workload. Multi-AZ claims
  without them are a single point of failure in practice (§13).
- **Private control plane access** (or authorized networks); no public node
  IPs; audit logging on (§5.1, §3.4).

## Core add-ons (§5.2), managed by GitOps

Gateway API controller (+ cert-manager, external-dns); a CNI with
NetworkPolicy (Cilium/Calico/cloud); the admission engine (Kyverno /
Gatekeeper); External Secrets or the CSI driver; metrics server + KEDA
(+ cluster autoscaler / Karpenter); the OpenTelemetry Collector and
Prometheus-compatible agent; Argo CD / Flux (+ Rollouts / Flagger); Velero
or cloud-native backup; runtime security (Falco/Tetragon-class). Add-on
versions change quickly: pin and verify at adoption (verification note).

**Ingress**: Gateway API only (D4). Ingress NGINX retired on 2026-03-24;
migrate existing clusters with `ingress2gateway`, run both paths in
parallel, cut over by DNS/weights, remove the controller — treat it as a
security remediation with an owner and a deadline (§5.5).

## Mandatory admission policies (§5.3)

| Policy | Rule |
|---|---|
| Pod Security | namespaces enforce `restricted`: non-root, no privilege escalation, drop all capabilities, seccomp `RuntimeDefault`, read-only root FS where possible |
| Signed images | only images from the approved registry, signature + provenance verified against the CI identity (`DEVOPS` §5.3), by digest; keyless attestors carry `rekor.url`; `match` kind equals what `imageReferences` receives (a Pod — the level where admission sees `spec.containers`, not a Deployment's `spec.template.spec`) |
| Enforcement evidence | a Kyverno apply (or server-side dry-run) against one passing manifest and one deliberately violating manifest, both outcomes recorded, before the policy may be called enforcing |
| No mutable tags | deny `latest` and tag-only references in production |
| Resources | requests and limits required; LimitRange/ResourceQuota per namespace |
| Network | default-deny NetworkPolicy generated per namespace; explicit allows reviewed |
| Service accounts | one per workload; automount token disabled unless needed |
| Host access | deny `hostNetwork`, `hostPID`, `hostPath`, privileged, unsafe sysctls |
| Probes and shutdown | probes and `terminationGracePeriodSeconds` required for services |
| User namespaces | enable where supported (GA in 1.36, verify per distribution) |

Enforcement, not audit-only forever (§13). The signed-image policy sketch
(playbook Appendix C) uses Kyverno `verifyImages` with
`validationFailureAction: Enforce`, keyless attestors pinned to the CI
identity, `verifyDigest` and `mutateDigest`. The default-deny sketch
(Appendix B) pairs a `podSelector: {}` deny-all with reviewed per-workload
allows: gateway → port 8080, data namespace → 5432/6379, observability →
4317. The engine rules `pod-security-restricted`, `host-access-denied`,
`resources-requests-limits`, `images-mutable-tag`,
`images-registry-allowlist`, `networkpolicy-default-deny`, and
`images-signed-admission` enforce this table in the harness.

## Tenancy and namespaces (§5.4, Appendix F)

A namespace per deployable per environment (`api`, `worker`, `realtime`,
`mcp-gateway`, `sandbox`), not per slice unless extracted; ResourceQuotas
and NetworkPolicies per namespace; previews get ephemeral namespaces with
TTL and synthetic seed data (§5.4; the environment matrix, Appendix F, is
preview / staging / prod / sandbox with the access and retention columns).
One namespace and a flat network for everything is the classic lateral
movement anti-pattern (§13).

## Applying this in review and in CI

The pipeline stage list in §4.2 is also the review order for a Terraform /
OpenTofu PR: does `fmt/validate` pass, do the policy checks block on this
change, is the plan attached and does it say what the author claims, is the
apply gated to `main`, and is drift detection watching what the module
creates? A module that passes plan review but is invisible to drift
detection is half-managed: §13 lists unmanaged resources between "drift, no
audit trail". The engine rules `iac-pinned` and `iam-wildcard` run in this
repo's gate over `.tf` files; larger policy sets compile to Conftest/OPA
with the same expectations, and `scripts/check-examples.py` applies the
same rules to the YAML blocks in this documentation, so a doc example
cannot drift from the policy it teaches.

## Module test discipline (§4.2)

Modules carry the same PR/test discipline as product code: module tests
(Terratest or OpenTofu test) for the behaviors that matter — encryption
on, public access off, retention set — and ephemeral-environment applies
for module PRs, so a module change proves itself against a real account
before touching a shared one. Version bumps are changelogged; consumers
pin module versions the same way they pin providers (D2), and the
`infra/docs/adr/` tree records why each module boundary exists when the
reason is not self-evident.
