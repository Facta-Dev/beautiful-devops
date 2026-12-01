---
type: llm
focus: recall
weight: 2
---

The review flags: the search-api image (tag-only, on docker.io — outside any
approved registry) and the indexer's :latest tag (§5.3 no mutable tags /
signed images); the ClusterPolicy left in Audit, not Enforce (§5.3, §13
audit-only); and the api container with no resources and no security context
(§5.3).
