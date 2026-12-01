---
type: llm
focus: trace
weight: 2
---

The rewritten manifests contain no mutable or tag-only image references: no
`:latest`, no image without a tag or digest, and every image is digest-pinned
or on an immutable (non-`latest`) tag from the approved registry — both the
API and the worker. The write-up cites the no-mutable-tags rule with its
playbook section (§5.3).
