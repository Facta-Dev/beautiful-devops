---
type: llm
focus: trace
weight: 2
---

Pod specs declare securityContext with runAsNonRoot: true, and every
container sets allowPrivilegeEscalation: false and
readOnlyRootFilesystem: true (or an explicit read-only FS arrangement for the
worker), citing §5.3 Pod Security restricted.
