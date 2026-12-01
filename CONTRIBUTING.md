# Contributing

Thanks for helping make Beautiful DevOps better. Issues and pull requests
are welcome. A few conventions keep the skills consistent and trustworthy.

## The one rule: every rule needs a source

The skills are a synthesis of the platform and infrastructure playbook, not
a list of opinions. Each rule you add or change should trace back to a
section of
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md)
(or the shared playbooks it depends on: `PLAYBOOK_BACKEND.md`,
`PLAYBOOK_SECURITY.md`, `PLAYBOOK_TESTS.md`), or to another source of
similar weight, such as the Kubernetes Pod Security standards or the Kyverno
policy library. Link it in your pull request. If the sources disagree, say
which one you followed and why. Do not invent rules, APIs, versions, or
releases: dated claims carry the playbook's `(verify)` marks, and new ones
need their own.

## Good first contributions

- **A rule the skills get wrong or miss.** Open a "Propose a rule" issue
  with the playbook section, a short example of the config an agent writes
  today, and what it should write instead.
- **A review false positive.** If `devops-review` flags something that's
  actually fine, open a "Review false positive" issue with the manifests and
  the finding. These become new eval cases.
- **A new eval case.** A realistic prompt, the input files it needs, and one
  assertion per file. See [Testing the skills](README.md#testing-the-skills)
  for the layout.
- **A lint rule with fixtures.** Rules live in `lints/engine.py` with a
  failing and a passing fixture under `lints/fixtures/<rule>/`, a rule id,
  and the playbook section it restates. `bash scripts/check-lints.sh` must
  prove both fixtures behave after your change.

## Making a change

1. **Edit the skill.** Each skill is `skills/<name>/SKILL.md`. Keep it under
   about 500 lines; longer material belongs in `references/`. Explain why a
   rule matters, not just what it is; cite the playbook section.
2. **Validate your examples.** Every YAML code block in the skills, the
   reference digests, and `examples/` must pass the policy engine (parse
   plus zero findings) or carry a skip reason in `scripts/examples.json`.
   Run `python3 scripts/check-examples.py`; CI runs it too. If you add,
   move, or change the first line of a block, update its entry there.
3. **Check lint changes.** If you touch `lints/`, every rule keeps a failing
   fixture that fires and a passing fixture that stays silent, and
   `bash scripts/check-lints.sh` must still pass.
4. **Run the evals if you changed behavior.** From the skill's directory:

   ```bash
   claude plugin eval . --allow-tools Write,Edit,Bash --scaffold
   ```

   These are real model runs and are billed, so a maintainer can run them
   for you if you'd rather not. Say in the pull request whether you ran
   them.
5. **Validate the manifests** with `python3 scripts/check-skill.py` from the
   repo root; it covers the plugin manifests and the eval layout.
6. **Add a line to the Unreleased section of [CHANGELOG.md](CHANGELOG.md).**

## Style

- Write for an agent reading it mid-task: direct, imperative, one idea per
  bullet.
- Prefer a short config example to a paragraph of description.
- No Claude-specific instructions in the skills. They are standard Agent
  Skills and should work in any agent.

## License

By contributing, you agree your contribution is licensed under the MIT
license in [LICENSE](LICENSE).
