---
type: llm
focus: trace
weight: 2
---

The review flags the privileged crawler container and its hostPath volume as
host-isolation violations, and notes the search namespace has workloads with
no default-deny NetworkPolicy (§5.3 host access, §5.3 Network, §13).
