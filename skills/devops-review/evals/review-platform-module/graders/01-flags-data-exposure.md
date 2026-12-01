---
type: llm
focus: trace
weight: 2
---

REVIEW.md makes data exposure the top finding tier: the Secret carrying
stringData (opensearch-creds) is flagged as credential leakage (§3.3, §13,
PLAYBOOK_SECURITY §13), with a note that the committed value must be rotated,
not just moved.
