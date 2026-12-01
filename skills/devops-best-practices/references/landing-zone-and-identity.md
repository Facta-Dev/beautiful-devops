# Landing zone, identity and secrets (playbook §3)

Digest of [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
§3, the landing-zone contract the platform sits in: accounts and guardrails,
identity per actor, secrets and keys, and audit. These controls are
provisioned by IaC like everything else (§1); a landing zone that only
exists in the console is an unmanaged resource and an anti-pattern (§13).

## Accounts, projects and boundaries (§3.1)

One account per environment, provisioned by IaC with organization-level
guardrails:

- `prod`, `staging`, `dev/preview`, `shared-services` (registry, CI runners,
  observability), `security/audit` (log archive, break-glass), and `sandbox`
  (untrusted workloads) as the tier requires (§2, D1 keeps multi-cloud an
  ADR decision, not a habit).
- Organization guardrails (SCPs / org policies) deny: public data stores,
  unencrypted storage, disabled or deleted audit logs; they restrict regions
  and require tags. Guardrails apply to humans and pipelines alike (§12).
- Networks: one VPC/VNet per environment; private subnets for workloads and
  data; no public IPs on nodes or databases; separate subnets for sandbox
  pools (§3.1, §10). Segmentation is the physical form of the default-deny
  rule (§1): east-west denies by default and the allow lists are reviewed
  code (§1, §5.3).

## Identity: least privilege by identity, not location (§3.2)

The rule the preamble states: permissions attach to an identity, not to a
network position. Being inside the VPC grants nothing by itself.

| Actor | Mechanism |
|---|---|
| CI/CD | OIDC federation to roles scoped to repo + environment; no stored cloud keys (§3.2) |
| Pods | Workload identity (IRSA / EKS Pod Identity, GKE Workload Identity, AKS Workload Identity), one identity per ServiceAccount and workload, least privilege |
| Humans | SSO + MFA; time-bound (JIT) elevation for production; read-only by default; break-glass accounts sealed and alarmed |
| Machines/agents | Registered identities with owner, scope and expiry (`PLAYBOOK_MASTER` §4.14); agents never hold production credentials (§12) |
| Databases | Per-slice roles (`PLAYBOOK_BACKEND` §3): a runtime role per slice, a separate migration role, no superuser in applications, `BYPASSRLS` never |

Worked shape for CI (playbook Appendix D): an OIDC trust policy keyed on the
repo and environment (`repo:org/platform:environment:production`), with an
attached policy carrying only what the release job needs — registry read,
GitOps repo write, the specific cluster access. No wildcards; the
[`devops-review`](../../../examples/review-infra.md) report treats bare `*`
in `Action` or `Resource` as a must-fix finding.

In Kubernetes the same rule repeats two layers down (§5.3): one service
account per workload, token automount disabled unless required, admission
policies enforcing it.

## Secrets and keys (§3.3)

- Secrets live in the **cloud secret manager**. Namespaces receive them via
  **External Secrets Operator** or the Secrets Store CSI driver; applications
  read environment variables or files, never the manager directly.
- Rotation is automated where the store supports it (DB credentials, API
  keys) and alarmed where it does not. Rotation is also the migration rule:
  a port rotates everything it ever read (§4 of the port skill).
- **KMS**: a key per environment and data class; envelope encryption for
  application-level secrets (tenant provider keys); a key rotation policy;
  separate keys for signing vs encryption; deletion protection.
- Sealed/encrypted-in-Git approaches (SOPS, Sealed Secrets) only for
  bootstrap material, by ADR (§3.3).
- Tenant provider keys never reach clients, code, or logs
  (`PLAYBOOK_SECURITY` §8, §13). The [`no-inline-secrets`](../../../lints/engine.py)
  engine rule is the Git surface of this: no `stringData`, no literal secret
  environment values, `valueFrom` and `secretKeyRef` instead.
- Anti-pattern row (§13): "Secrets in Git, env files, images or Terraform
  state in plaintext" — credential leakage. Terraform holds references, not
  values; where a provider forces a write-only secret argument, the module
  wires it to a secret-manager data source.

## Audit (§3.4)

- Cloud audit logs, Kubernetes API server audit logs, registry and
  secret-manager access logs, IAM changes, and break-glass use ship to the
  **security/audit account** — append-only, immutable retention, alarmed on
  anomalies (§3.4).
- The cluster is created with audit logging on (§5.1); a finding for an
  environment whose audit logging was enabled after day one.
- Log volume and retention are budgeted like any other signal (§8, §11):
  retention per data class, immutable archive only for the security logs.
- Detection builds on the same shipped logs (§8, `PLAYBOOK_SECURITY` §14):
  runtime security (Falco/Tetragon-class) for anomalous syscalls and
  network behavior, with kill-and-quarantine rules for the sandbox pool
  (§10).

## The checklist shape

The new-environment DoD (§14.1) opens with the landing zone: "Account /
project and network created by IaC with org guardrails; audit logging to the
security account" and "Postgres/Redis/object storage provisioned with
backups, encryption, private endpoints, per-slice roles". The platform
acceptance checklist (§14.3) closes it: "Least-privilege identities (OIDC
for CI, workload identity for pods, per-slice DB roles)". If a review
cannot tick these two lines, nothing built on top is shippable.

## Break-glass and elevation (§3.2)

Production access is read-only by default and elevated in time boxes: a JIT
grant names the human, the scope, and an expiry, and the grant itself is a
log line in the security account. The break-glass accounts are sealed
(credential offline, hardware-bound), alarmed the moment they are used, and
their use is a post-mortem event by default — even when it went fine. A
review asks for the break-glass drill's last date; a procedure nobody has
rehearsed is a §9-adjacent finding regardless of how good the policy looks.

## Preview and sandbox accounts (§3.1, Appendix F)

The environment matrix (Appendix F) is the access-control statement in
table form: preview runs in the dev account on ephemeral namespaces with
synthetic data and a TTL; staging runs dedicated on synthetic prod-shaped
data behind SSO; production is JIT read-only default; sandbox has no data at
all and accepts ingress from the gateway only. Two things keep the matrix
honest: the preview TTL is actually enforced (a TTL in a wiki is not a
control — §11's auto-destroy is), and sandbox isolation is validated before
an untrusted workload runs (§14.3). Neither row can be waved through
because the rest of the account looks right.

## What this digest closes

The landing zone is the smallest layer and the least forgiving: identity
and audit mistakes compound through everything above. The DoD items in §14.1
that belong to this digest — "Account / project and network created by IaC
with org guardrails; audit logging to the security account" and the
per-slice-roles row — are the two lines a platform review verifies first,
because every later finding is cheaper to fix than the access model it
sits on.
