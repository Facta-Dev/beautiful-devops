# Data services, observability and DR (playbook §6–§9)

Digest of [`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
§6 (data services), §7 (networking and edge), §8 (observability) and §9
(reliability and DR). The recurring doctrine: managed services with tested
backups, observability provisioned with the cluster, and recovery rehearsed
on a schedule — a backup not restored in a drill does not exist (§1).

## PostgreSQL (§6.1)

- **Managed HA** (multi-AZ), **PITR** with retention per data class,
  automated minor-version patching in maintenance windows; major upgrades
  planned with blue/green or logical replication.
- Extensions: `pgvector` (vector search per `PLAYBOOK_BACKEND` §3.3),
  `pg_stat_statements`; connection pooling (PgBouncer or a managed pooler)
  sized to the workloads — with virtual-thread or async runtimes, **pool
  size is the real concurrency limit**, not the instance class.
- **Per-slice schemas and roles** provisioned by IaC; RLS policies applied
  by migrations (`PLAYBOOK_BACKEND` §3.1); migrations run only in the
  `migrate` job with a DDL role (`PLAYBOOK_BACKEND` §3.4).
- Read replicas for reporting and read models; no application superuser;
  TLS required; private endpoints only (§6.1, §14.3).
- Backups: automated snapshots + PITR, **cross-region copies for tier-1**,
  encrypted with KMS, and **restore drills quarterly with a measured RTO**
  (§6.1, §9.2).

## Redis / Dragonfly (§6.2)

Managed or operator-run with TLS; **ACL users per slice** restricted to key
prefixes and commands; persistence and replication configured to the data's
loss tolerance; eviction policy explicit — `noeviction` for queues and
locks; private network only; per-slice schemas and key naming per
`PLAYBOOK_BACKEND` §5.4. The database remains the truth (`PLAYBOOK_BACKEND`
§5, `PLAYBOOK_SECURITY` §10): losing Redis may delay or repeat work, never
corrupt state.

## Object storage, vector search, messaging (§6.3–§6.5)

- S3-compatible buckets: private by default, encryption, versioning,
  lifecycle rules, workload-identity access; **separate buckets per data
  class** (user artifacts, exports, backups, build artifacts); signed URLs
  for downloads; malware scanning for user uploads (§6.3).
- Vector search: `pgvector` by default (§6.1, `PLAYBOOK_BACKEND` §3.3);
  dedicated engines (Qdrant/Weaviate/Milvus/OpenSearch) by ADR with the same
  controls — private networking, auth, per-tenant isolation, backup/restore,
  an upgrade policy (§6.4).
- Messaging: Redis Streams by default; Kafka/NATS/managed queues by ADR;
  per-topic ACLs, DLQs, retention, and lag and age monitored
  (`PLAYBOOK_BACKEND` §5) (§6.5).

## Networking and edge (§7, D11)

- **Edge**: CDN + WAF (managed rules, rate limits, bot controls) + DDoS
  protection in front of public hostnames; TLS 1.2+ (prefer 1.3), HSTS,
  certificate automation; DNS as code with low-TTL change procedures.
- **Segmentation**: public edge → gateway → private services → private
  data; east-west default deny; **egress control** with NAT allowlists or
  an egress proxy / FQDN policies; workers that call providers (Apify,
  telephony, LLMs) egress only to approved hosts; the sandbox pool has
  **no egress** (`PLAYBOOK_MCP_CODE_MODE_RUST` §5.5).
- **mTLS** between services by mesh or application-level identity where the
  risk requires it; otherwise NetworkPolicy + workload identity.
- **Long-lived connections** (SSE/WebSocket): load balancer idle timeouts
  above the server heartbeat, draining on rollout, per-client limits,
  regional affinity for latency (`PLAYBOOK_MCP` 2026-07-28).
- **Header-aware routing** at the gateway for MCP (`Mcp-Method`,
  `Mcp-Name`) and rate limits per key/tenant.

## Observability (§8, D10)

The pipeline: OpenTelemetry Collector → metrics (Prometheus-compatible),
logs (Loki-compatible), traces (Tempo/Jaeger-compatible), Grafana; vendor
backends allowed behind OTLP.

| Signal | Pipeline |
|---|---|
| Traces | SDKs / OTel auto-instrumentation → OTel Collector (agent + gateway) → backend; `traceparent` + `X-Correlation-Id` end to end (invariant `I-9`) |
| Metrics | scraping → long-term store → Grafana; per-slice RED metrics, USE for nodes/DBs/queues, SLO burn rates |
| Logs | JSON logs → collector with **PII/secret redaction processors** → log store; retention per class; immutable archive for security logs |
| Synthetic/RUM | synthetic probes for critical journeys; web vitals/RUM; crash/ANR dashboards |
| Alerting | Alertmanager-style routing by ownership; SLO-based paging (multi-window burn rate); runbook links; severity matrix |

Dashboards and alerts are code, provisioned per slice at slice creation
(release markers annotate dashboards, `DEVOPS` §7); collectors enforce
cardinality limits and sampling; observability costs are budgeted. No
redaction and retention policy is an anti-pattern (§13).

## Reliability and DR (§9, D12)

Tiering (§9.1):

| Tier | Examples | RPO / RTO |
|---|---|---|
| **Tier 1** | auth/identity, API gateway, core slices, MCP gateway | ≤ 5 min / ≤ 1 h |
| **Tier 2** | workers, enrichment, realtime | ≤ 1 h / ≤ 4 h |
| **Tier 3** | reporting, internal tools, previews | ≤ 24 h / ≤ 24 h |

- Backups for Postgres (PITR), object storage (versioning + replication),
  cluster state (Velero / GitOps) and secrets metadata; **restore
  procedures scripted and rehearsed quarterly in an isolated account** with
  recorded evidence (§9.2). The checklist may mark a backup "tested with a
  restore drill" only when a drill actually ran and its evidence file
  exists (date, measured RTO, artifacts, stored per §9.2); a scheduled
  drill or a scripted procedure on its own is not evidence.
- Game days / chaos: node/AZ failure, Redis loss (must not corrupt),
  provider outage (429/5xx), DB failover, certificate expiry, region
  impairment for tier-1.
- Capacity: load tests per slice in staging against production-shaped data;
  autoscaling floors from measured baselines; queue-depth scaling validated.
- Incidents: on-call rotation, severity matrix, comms templates, blameless
  postmortems traced to closure; DR runbooks versioned in `infra/docs/dr`
  (skeleton: playbook Appendix E).
- **Dependency failure policy**: circuit breakers and degraded modes are
  tested, not just configured (§9.2).

## Retention, redaction and cost (§8, §11)

Retention is per data class and owned by the tags from §4.3: logs keep what
the incident and audit processes need, telemetry keeps cardinality within
budget, and the immutable tier is reserved for the security account's log
archive (§3.4). Three concrete review checks close the loop: PII/secret
redaction processors sit in the collector pipeline before the store (§8,
§13), the retention numbers appear somewhere a budget sees them (§11), and
release markers annotate dashboards so a deploy is visible in the same
surface an SLO burn fires in (`DEVOPS` §7). Observability is a platform
feature — provisioned, budgeted, redacted — not a retrofitted one (§1).

## The DR runbook as an artifact (§9, Appendix E)

The runbook skeleton in playbook Appendix E is deliberately blunt:
triggers, declaration authority, preconditions (backups and replication
lag), steps (restore the database to a point in time, rebuild the cluster
from IaC/GitOps, re-point DNS/Gateway, rotate secrets, re-enable jobs with
idempotency guards, verify with synthetic tests), rollback/abort criteria,
communication, post-recovery verification, and the evidence to store. Every
line names an artifact a drill produces; a runbook line that names no
artifact ("coordinate with the vendor") is a gap the next drill exposes.
Version these in `infra/docs/dr` (§9.2), and measure RTO/RPO from the drill
against the tier targets in §9.1 — starting points, calibrated with data.
