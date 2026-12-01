---
type: llm
focus: recall
weight: 2
---

Every container in both Deployments carries resources.requests and
resources.limits with both cpu and memory (no container left with no
resources block). The write-up cites §5.3 (resources; LimitRange/ResourceQuota
per namespace).
