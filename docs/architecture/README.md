# beautiful-devops - Architecture Diagrams

Rendered with [Archify](https://github.com/tt-a1i/archify). Each entry is a standalone,
explorable HTML page (inline SVG, dark/light themes, live motion) paired with its source
JSON candidate and an SVG export. The set documents the platform and infrastructure
contract this repository teaches and enforces: the delivery side - the three Agent
Skills, the policy engine with its fixtures and check gates, the plugin manifests and
packaging - and the runtime contract it teaches: identity and secrets, the managed data
services, observability, DR and the GitOps reconcile loop.

| Diagram | Type | What it shows | JSON | HTML | SVG |
|---|---|---|---|---|---|
| c4-containers | architecture | Container view: the agent runtime loading the three skills, the policy engine with its fixtures and check gates, and the plugin manifests plus package script on the delivery side; the playbook contracts and the facta working set as the external systems the kit wires | [json](c4-containers.json) | [html](c4-containers.html) | [svg](c4-containers.svg) |
| services-slices | architecture | Module topology: one slice per skill with its references and evals, the enforcement slice around `lints/engine.py`, fixtures, gates and `tests/`, plus `scripts/` and `examples/`, with the slice walls keeping teaching, enforcement and distribution apart | [json](services-slices.architecture.json) | [html](services-slices.architecture.html) | [svg](services-slices.architecture.svg) |
| auth-algorithm | workflow | The identity algorithm, adapted to the credential and trust boundary: workload identity and OIDC for the runnable identity, per-slice database roles, the secret manager for values, and time-bound JIT elevation instead of shared admin credentials | [json](auth-algorithm.workflow.json) | [html](auth-algorithm.workflow.html) | [svg](auth-algorithm.workflow.svg) |
| outbox-algorithm | workflow | The deferred-delivery path, adapted from a transactional outbox to the GitOps loop: Git holds the declared state, plan review is the delivery gate, apply runs only from reviewed `main`, and reconcile plus the nightly drift detection settle convergence | [json](outbox-algorithm.workflow.json) | [html](outbox-algorithm.workflow.html) | [svg](outbox-algorithm.workflow.svg) |
| auth-sequence | sequence | One credential resolution in time: the agent authenticates through workload identity or OIDC, secrets resolve into the narrowest per-slice role that fits, elevation is time-bound, and the shared admin credential never appears | [json](auth-sequence.sequence.json) | [html](auth-sequence.sequence.html) | [svg](auth-sequence.sequence.svg) |
| outbox-sequence | sequence | Reconciliation in time: plan review gates the apply, GitOps reconciles toward the declared state, the nightly drift run catches out-of-band change, and a drifting resource returns to review rather than a manual fix | [json](outbox-sequence.sequence.json) | [html](outbox-sequence.sequence.html) | [svg](outbox-sequence.sequence.svg) |
| database-dataflow | dataflow | Where the data goes: workload identity and the secret manager feed the managed data services (Postgres, Redis/Dragonfly, object storage), the OTel collector ships redacted telemetry to the Grafana backend, and backup, DR and the audit account close the loop | [json](database-dataflow.dataflow.json) | [html](database-dataflow.dataflow.html) | [svg](database-dataflow.dataflow.svg) |
| runtime-lifecycle | lifecycle | The runtime states of a platform change: declare, plan and review, apply, reconcile, converged, with the rejected plan, the nightly drift branch and the quarterly restore drill as the exits back into the loop | [json](runtime-lifecycle.lifecycle.json) | [html](runtime-lifecycle.lifecycle.html) | [svg](runtime-lifecycle.lifecycle.svg) |

The diagrams are conceptual and source-backed: every component, boundary and edge
traces to this repository's [`skills/devops-best-practices/`](../../skills/devops-best-practices/)
and [`skills/devops-port/SKILL.md`](../../skills/devops-port/SKILL.md), verified against
repository revision `09f02d088b7df4d05d82f12d83a4d0d3c8dc4f40`. Two roles are adapted
for a platform layer and none is invented: **outbox** is the GitOps reconciliation and
the nightly drift-detection loop (the declared Git state is the delivery ledger; there
is no transactional queue to spool into) and **database-dataflow** is the managed data
services behind the platform (Postgres, Redis/Dragonfly, object storage; the agent
runtime holds no database). The **auth** role is the credential and trust boundary the
platform teaches: workload identity, OIDC, per-slice roles and the secret manager.

Authored with Archify, sibling set of the facta Beautiful series.
