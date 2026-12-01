---
tags: [devops-port]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We runs this stack today: compose.yaml is the dev stack, NOTES.md is the
team runbook for how prod actually runs (console-created, kubectl from
laptops). Port it to the playbook contract: IaC, GitOps, identity, secrets,
the admission baseline, and the backup/DR story. Port the behaviors
first. Write PORTING.md per the layout in the port skill and bring the
ported artifacts into files/ next to the sources.

Input files: compose.yaml, NOTES.md
