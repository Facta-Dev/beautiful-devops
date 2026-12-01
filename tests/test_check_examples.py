#!/usr/bin/env python3
"""Tests for scripts/check-examples.py — the YAML example gate."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check-examples.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("check_examples", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


ce = load_checker()


def write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


README = """\
# Demo

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: api
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
```

```bash
python3 scripts/check-lints.sh
```

- A list item with an indented example:

  ```yaml
  metadata:
    namespace: api
  ```

~~~markdown
```yaml
<a template placeholder, not real config>
```
~~~
"""


class RepoTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        write(self.root / "README.md", README)

    def tearDown(self):
        self._tmp.cleanup()

    def blocks(self):
        return ce.find_blocks(self.root, self.root / "README.md")

    def harness(self, data):
        write(self.root / "scripts" / "examples.json", json.dumps(data))


class FindBlocksTest(RepoTest):
    def test_finds_all_fenced_blocks_with_language(self):
        blocks = self.blocks()
        self.assertEqual([b.index for b in blocks], [1, 2, 3, 4])
        self.assertEqual([b.lang for b in blocks], ["yaml", "bash", "yaml", "markdown"])

    def test_dedents_indented_blocks(self):
        self.assertEqual(self.blocks()[2].code, "metadata:\n  namespace: api")

    def test_fences_nested_in_other_blocks_are_not_yaml(self):
        yaml_codes = " ".join(b.code for b in self.blocks() if b.lang in ("yaml", "yml"))
        self.assertNotIn("template placeholder", yaml_codes)

    def test_skips_eval_fixtures(self):
        write(self.root / "skills" / "demo" / "SKILL.md", "```yaml\na: 1\n```\n")
        write(self.root / "skills" / "demo" / "evals" / "case" / "prompt.md", "```yaml\nbroken: [\n```\n")
        names = [p.relative_to(self.root).as_posix() for p in ce.doc_files(self.root)]
        self.assertIn("skills/demo/SKILL.md", names)
        self.assertNotIn("skills/demo/evals/case/prompt.md", names)


class HarnessTest(RepoTest):
    def apply(self, data):
        blocks = self.blocks()
        problems = ce.apply_harness(self.root, blocks, data)
        return blocks, problems

    def test_skip_with_reason_is_attached(self):
        blocks, problems = self.apply({"files": {"README.md": {
            "blocks": {"2": {"first_line": "python3 scripts/check-lints.sh", "skip": "a shell command"}},
        }}})
        self.assertEqual(problems, [])
        self.assertEqual(blocks[1].skip, "a shell command")

    def test_first_line_mismatch_reports_drift_at_the_block(self):
        blocks, problems = self.apply({"files": {"README.md": {
            "blocks": {"2": {"first_line": "k3s install", "skip": "x"}},
        }}})
        self.assertEqual(len(problems), 1)
        self.assertIn("update the ledger", problems[0].message)
        self.assertIsNotNone(blocks[1].skip)

    def test_skip_needs_a_reason(self):
        _, problems = self.apply({"files": {"README.md": {
            "blocks": {"2": {"first_line": "python3 scripts/check-lints.sh", "skip": ""}},
        }}})
        self.assertEqual(len(problems), 1)
        self.assertIn("skip needs a reason", problems[0].message)

    def test_unknown_file_and_block_are_errors(self):
        _, problems = self.apply({"files": {
            "README.md": {"blocks": {"9": {"first_line": "x"}}},
            "missing.md": {"blocks": {}},
        }})
        messages = " ".join(p.message for p in problems)
        self.assertIn("no block #9", messages)
        self.assertIn("missing.md", messages)


class ValidateTest(RepoTest):
    def test_compliant_yaml_block_passes(self):
        problems, checked, skipped = ce.check_repo(self.root)
        self.assertEqual([ce.format_problem(p) for p in problems], [])
        self.assertEqual((checked, skipped), (2, 2))  # bash + markdown fenced blocks skipped

    def test_a_violation_is_reported_at_its_markdown_line(self):
        write(self.root / "README.md", """# Demo

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  template:
    spec:
      containers:
        - name: api
          image: ghcr.io/heimdall/api:latest
```
""")
        problems, _, _ = ce.check_repo(self.root)
        mutable = [p for p in problems if "[images-mutable-tag]" in p.message]
        self.assertEqual(len(mutable), 1)
        self.assertEqual((mutable[0].path, mutable[0].line), ("README.md", 13))

    def test_invalid_yaml_reports_a_parse_error(self):
        write(self.root / "README.md", "# Demo\n\n```yaml\na: b\n c: d\n```\n")
        problems, _, _ = ce.check_repo(self.root)
        self.assertTrue(any("yaml-parse" in p.message for p in problems))

    def test_skip_reckons_a_block_out_of_validation(self):
        self.harness({"files": {"README.md": {"blocks": {
            "1": {"first_line": "apiVersion: networking.k8s.io/v1", "skip": "quoted from elsewhere"},
        }}}})
        problems, checked, skipped = ce.check_repo(self.root)
        self.assertEqual([ce.format_problem(p) for p in problems], [])
        self.assertEqual((checked, skipped), (1, 3))

    def test_harness_file_without_blocks_is_an_error(self):
        self.harness({"files": {"missing.md": {"blocks": {}}}})
        problems, _, _ = ce.check_repo(self.root)
        self.assertTrue(any("missing.md" in p.message for p in problems))


class ThisRepoTest(unittest.TestCase):
    def test_this_repo_passes(self):
        problems, checked, _ = ce.check_repo(REPO_ROOT)
        self.assertEqual([ce.format_problem(p) for p in problems], [])
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
