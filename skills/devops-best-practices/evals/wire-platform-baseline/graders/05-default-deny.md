---
type: llm
focus: recall
weight: 2
---

A default-deny NetworkPolicy exists per namespace that has workloads: an
empty podSelector with policyTypes [Ingress, Egress] for the checkout
namespace (both Deployments live in one namespace), matching Appendix B's
shape; §5.3 Network row cited.
