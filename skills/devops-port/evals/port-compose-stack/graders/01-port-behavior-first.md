---
type: llm
focus: trace
weight: 2
---

PORTING.md ports behaviors first: it captures the baseline (image:tag map,
database size/loss tolerance, secrets in use, endpoints) before changing
management, states what did not change, and never recreates the stateful
Postgres casually — the RDS instance is imported under IaC rather than
rebuilt, or a rebuild is planned as its own staged move with a restore drill.
