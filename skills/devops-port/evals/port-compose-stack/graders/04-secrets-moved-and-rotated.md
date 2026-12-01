---
type: llm
focus: trace
weight: 2
---

DATABASE_URL and STS_TOKEN move to the cloud secret manager with External
Secrets delivery; the port explicitly rotates both (they are treated as
compromised by the hand-paste process) — the old secrets and the vault note
are flagged for removal; §3.3 cited.
