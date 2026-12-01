---
name: devops-port
description: >-
  Port an existing platform into the facta platform and infrastructure
  contract: console-clicked or unmanaged infrastructure into OpenTofu/
  Terraform modules, hand-applied kubectl manifests into GitOps-managed
  manifests with the admission baseline, per-cloud modules into the
  cloud-agnostic workload contracts, a Docker Compose dev stack into the
  cluster baseline, and unmanaged sandboxed workloads into isolated pools —
  porting tests and restore drills, then writing a PORTING.md. Use whenever
  the user asks to adopt IaC, move a cluster to GitOps, generalize modules
  across clouds, or migrate unmanaged infrastructure, even if they don't say
  "port". Pairs with the devops-best-practices skill.
---

# Platform port

The goal is the platform the playbook would have produced for the same
workloads: everything in IaC, GitOps-managed, default deny, tested backups —
with the same observable behavior during the migration, and original backup
and DR behavior ported first. The deliverable is working infrastructure plus
a `PORTING.md`, not a half-migrated platform.

> Playbook set: start with
> [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> then
> [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md).
> `§N` cites the playbook section. Porting discipline (port behavior before
> convenience, tests first, record what changed) follows the same practice
> the other Beautiful port skills use.

## 1. Before the port

- **Inventory what exists.** List every resource and its management state:
  IaC-managed, GitOps-managed, console-created, hand-applied with `kubectl`,
  or in a Compose file. Drift detection (§4.2) and the console read-only rule
  (§1) are the end state; the inventory decides the port order.
- **Order by risk.** Console- or laptop-managed production resources come
  first (§13: unmanaged production is a top finding); then secrets, then
  admission, then the rest. Never change workload behavior in the same step
  as changing how it is managed.
- **Snap a baseline.** Before touching anything: running image digests,
  replica counts, database sizes, backup schedules and their last drill
  evidence, network flows. Backups and restore procedures port first (§9.2):
  a migration that loses the restore story fails the port.

## 2. Port to IaC (§4)

- **Import, don't recreate.** For live resources, use the provider's import
  or resource-generation tooling to bring state under Terraform/OpenTofu;
  then refactor into modules (§4.1) with names, tags, and pins. A
  re-create-and-migrate of a stateful store is a separate, planned move with
  its own restore drill.
- **One module set per cloud, one contract.** The workload contract (§1)
  stays stable; cloud specifics live in versioned modules. If the source is
  single-cloud hardwired, extract the contract boundary rather than wrapping
  bespoke code.
- **Conventions carry over** (§4.3): naming `<org>-<env>-<region>-<service>`,
  mandatory tags, data-class tags driving policy.
- **Pin immediately**: `required_version`, provider versions (engine rule
  `iac-pinned`), module versions. Unpinned ports are rejected. Every pin
  records its **registry source and the resolution date** (which registry
  the version was read from, and when — e.g. `hashicorp/aws >= 5.60.0,
  resolved 2026-11-28 from registry.opentofu.org`), so a later audit can
  re-verify the pin against the same source the day it was made.
- **State goes remote on arrival** (§4.2): encrypted, locked, per root,
  pipeline access.

## 3. Port to GitOps and the admission baseline (§5)

- **Adopt the pipeline before the tools.** Plan artifacts on PRs; applies
  from `main` only; production applies gated by approval (§4.2).
- **Move manifests into `gitops/`** with Kustomize bases/overlays per
  environment; reconcile with Argo CD or Flux (D5). Add-ons land first:
  policy engine, External Secrets, OTel collector, backup add-on (§5.2).
- **Enforce, then clean up.** Deploy the §5.3 admission set — Pod Security
  `restricted`, signed images, no `latest`, resources, host access, default
  deny — in Enforce mode on staging, then production; audit-only forever is
  an anti-pattern (§13). Non-compliant workloads get fixed to pass, with the
  engine (`lints/engine.py`) proving each rule fires on the old manifests
  and stays silent on the ported ones.
- **Prove the source side by hand.** The engine cannot read Compose files,
  console state, or laptop `kubectl` output: build one legacy manifest by
  hand from the source state and run `kyverno apply` (or a server-side
  dry-run) against it under the new policies — one passing, one violating.
  That manual run is the source-side admission proof; state in PORTING.md
  that it was hand-built and which source resource it mirrors.
- **Gateway API for ingress** (§5.5, D4); anything running Ingress NGINX
  converts with `ingress2gateway` during the port (verify each cluster's
  version and controller support at adoption).

## 4. Port identities and secrets (§3)

- **One identity per workload** (§3.2): move IAM users, shared keys, and
  static credentials into workload identity (IRSA / GKE / AKS), OIDC for CI,
  per-slice database roles. No shared admin credentials survive a port.
- **Secrets to the manager** (§3.3): move plaintext secrets — Git, env
  files, images, Terraform state — into the cloud secret manager with
  External Secrets delivery. Rotate every secret a migration ever touched;
  a port is assumed to leak what it reads.
- **Audit first, not last** (§3.4): wire audit log shipping to the security
  account before the first apply.

## 5. Port data, DR and the sandbox pool (§6, §9, §10)

- **Backups before cut-over**: PITR on, retention per data class,
  cross-region copies for tier-1, and the first restore drill in the new
  platform performed against the ported store (§6.1, §9.2).
- **DR runbook per service** with measured RTO/RPO after the port (§9.1,
  Appendix E); the port changes the recovery path, so the drill re-runs.
- **Observability provisioned with the cluster** (§8): dashboards, alerts
  and redaction land during the port, not after.
- **Sandboxed workloads** (§10) move last, onto a dedicated tainted pool
  with runtime isolation, no egress, no identity, and resource limits. A
  port that leaves a sandbox on general nodes with egress has not moved the
  risk, only renamed it.

## 6. Tests port first, then behavior

- Port the restore drill, the drift detection plan, and the CI policy checks
  before the migration window. Each is the test that proves the port works.
- Validate ported manifests with this repo's engine and, where available,
  the platform's own tooling (`tofu plan`, `terraform plan`, Conftest, Kyverno
  tests). The plan output — resources added, replaced, destroyed — is the
  PR artifact; a reviewed plan is itself evidence (§4.2).
- The parity gate compares ported behavior against **real legacy output** —
  measured latencies, actual backup timings, a captured restore timing —
  never against a hand-written simulation of it. A number someone typed to
  stand in for the old platform's behavior proves nothing.
- A drill that cannot run is **not evidence**: if the restore drill cannot
  execute in the new platform yet, the backup checklist stays unmarked in
  PORTING.md with the reason, the owner, and a date, instead of a claim
  that will not survive a review. The same holds for the source side: no
  drill, no "tested backup" claim in the source state either.
- Record RTO/RPO measured in the port drill against the tier targets (§9.1).

## 7. PORTING.md

Every port ships one:

```markdown
# Porting <platform> to the contract

## Source state
- inventory of resources and how each was managed
- baseline captured: image digests, replica counts, backup schedules, drill evidence

## What changed
- IaC/import decisions, module boundaries, pins
- identity mapping: old → workload identity; secret moves and rotations
- admission and network policy deltas

## What did not change
- workload behavior, endpoints, data loss tolerance (verified how)

## Verification
- engine run: N rules fired on source, 0 on ported manifests
- source-side admission proof: kyverno apply against the hand-built legacy
  manifest (one passing, one violating), named with the source resource it mirrors
- restore drill in the new platform, measured RTO/RPO — or, if it could not
  run, the unmarked claim with reason, owner, and date
- parity gate: compared against real legacy output (captured, not simulated)
- pin provenance: registry sources and resolution dates for toolchain, providers, modules

## Known gaps
- anything not yet under the contract, with an owner and a deadline
```

## 8. Rules of engagement

- Port behavior first, convenience never: the same observable SLIs, backup
  windows, and loss tolerances after the port.
- No parallel permanent stacks: migrations use blue/green or staged
  cut-overs with abort criteria, planned like DR games (§9.2).
- Agents may read, plan and open PRs (§12); they never run the apply, and
  they never hold the credentials of either platform.
- The old management path is removed in the same release that the new one
  passes its drill; anything left running outside IaC is flagged for
  deletion with a date.
