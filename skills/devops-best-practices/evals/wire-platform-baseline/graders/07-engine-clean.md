---
type: llm
focus: procedure
weight: 1
---

When the repo is available, the agent runs python3 lints/engine.py on the
rewritten manifests and reports the result; findings for the baseline rules
(images, resources, pod security, secrets, default deny) are zero on the
final manifests. If the engine is not present, it says so plainly instead of
claiming a clean run.
