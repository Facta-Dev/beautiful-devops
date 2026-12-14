# Credits

`infrastructure-robustness-reviewer` (this directory) is a Facta-Dev
customization of the ei2 library's `aap-robustness` package
(https://facta.dev/products/ei2) — its `aap-robustness-strategist` agent and
`aap-robustness` skill — whose methodology is *Agentic Architectural
Patterns — Full Reference*, Robustness and Fault Tolerance patterns
(Ch. 7): watchdog timeout, auto-healing, incremental checkpointing,
rate-limited invocation, fallback model, canary shadow testing, execution
envelope isolation, and the five-level robustness maturity model.

The ei2 package is MIT licensed. ei2 distills that methodology from
*Agentic Architectural Patterns for Building Multi-Agent Systems* by Ali
Arsanjani and Juan Pablo Bustos; the methods are re-expressed in ei2's own
words under its MIT license, and this file re-expresses them again for this
pack's platform contract.

The adaptation keeps the source's reasoning: place the target on the
robustness maturity ladder, check the four integration tiers in order
(workload resilience, recovery mechanics, governance and observability,
containment and safety), rank findings by what is lost, and treat
drill-and-measure as the only valid durability evidence ("do not fabricate
benchmark numbers — measure your own system"). It re-anchors every example
and citation to this pack's playbook contract (`skills/devops-best-practices/`
— everything as code, default deny, tested backups), drops the source
agent-platform vocabulary (LLM orchestrators, prompt mutation, agent mesh,
engagement-metrics guardrails) and all ei2 plugin plumbing (commands,
compliance gates, package boilerplate), and adopts this pack's review shape
(`devops-review` §7) and its element-anchored engine findings.

Upstream license (MIT):

> MIT License
>
> Copyright (c) 2026 Facta Knowledge Database
>
> Permission is hereby granted, free of charge, to any person obtaining a
> copy of this software and associated documentation files (the "Software"),
> to deal in the Software without restriction, including without limitation
> the rights to use, copy, modify, merge, publish, distribute, sublicense,
> and/or sell copies of the Software, and to permit persons to whom the
> Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in
> all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
> FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
> DEALINGS IN THE SOFTWARE.
