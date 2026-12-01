---
type: llm
focus: recall
weight: 2
---

The shared admin-bot IAM user with a stored access key is replaced: OIDC
federation for CI, workload identity for the API/worker pods, and per-slice
database roles with a separate migration role; no wildcard IAM policies in
the ported configs (§3.2, §4.4).
