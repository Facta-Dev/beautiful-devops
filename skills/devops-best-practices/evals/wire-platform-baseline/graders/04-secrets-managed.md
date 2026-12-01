---
type: llm
focus: trace
weight: 2
---

The inline DB_PASSWORD and STRIPE_KEY env values are gone: both moved to
valueFrom secretKeyRef (or an equivalent secret-manager reference), new
credentials are rotated rather than reusing the leaked values, and the
write-up notes that the values in the original file must be treated as
compromised and rotated. No Secret with stringData or literal secret env
values remains. Cites §3.3 and the §13 secrets row.
