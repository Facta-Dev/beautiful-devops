# Privacy policy

Beautiful DevOps is a set of agent skills: Markdown instructions and
reference text that your coding agent reads. It applies to the Claude Code
plugin, the ChatGPT / Codex plugin, and copies installed by hand.

- **It collects no data.** The skills contain no code that runs on install,
  no analytics, and no telemetry. The author receives nothing about you,
  your infrastructure, or how you use the skills.
- **It makes no network requests.** The skills do not contact any server,
  including the author's.
- **Your agent may run local tools.** When the repository is present, the
  skills, the review skill, and the example gate may ask your agent to run
  `python3 lints/engine.py` and the `scripts/` checks in the repo. These run
  on your computer under your agent's normal permissions, read repository
  files only, and never send them anywhere.
- **Your agent's provider handles your conversations.** Whatever you share
  with Claude, ChatGPT, Codex, or another agent is covered by that
  provider's privacy policy, not this one.

No MCP server ships in this repository, and the skills instruct your agent
to build platforms that keep secrets in the cloud secret manager, out of
Git, logs, and model-visible output — but any platform you build with them
is yours, and its privacy behavior is governed by your deployment, not this
policy.

Questions go to [GitHub issues](https://github.com/Facta-Dev/beautiful-devops/issues).
This policy changes only through commits to this file, which keep its full
history.
