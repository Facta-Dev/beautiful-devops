#!/usr/bin/env python3
"""Tests for lints/engine.py — the policy engine."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "lints" / "engine.py"


def load_engine():
    spec = importlib.util.spec_from_file_location("devops_engine", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


engine = load_engine()

MANIFEST = """\
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: api
spec:
  replicas: 3
  selector:
    matchLabels: { app: api }
  template:
    metadata:
      labels: { app: api }
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: api
          image: IMAGE
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef: { name: db, key: password }
"""

CLEAN_MANIFEST = MANIFEST.replace(
    "IMAGE",
    "ghcr.io/heimdall/api@sha256:0f4c2f6e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d",
)

BASELINE_RULES = {
    "images-mutable-tag",
    "images-registry-allowlist",
    "resources-requests-limits",
    "pod-security-restricted",
    "host-access-denied",
    "networkpolicy-default-deny",
    "iam-wildcard",
    "iac-pinned",
    "no-inline-secrets",
    "images-signed-admission",
}


def findings_for(text: str) -> list:
    return engine.scan_text(text, "test.yaml")


def rules_hit(text: str) -> set:
    return {f.rule for f in findings_for(text)}


class RuleTableTest(unittest.TestCase):
    def test_every_rule_has_id_section_and_fixtures(self):
        ids = [r.id for r in engine.RULES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), BASELINE_RULES)
        for rule in engine.RULES:
            self.assertTrue(rule.section.startswith("DEVOPS_INFRA"))
            self.assertTrue(rule.summary.strip())
            for label in ("failing", "passing"):
                fixtures = REPO_ROOT / "lints" / "fixtures" / rule.id / label
                self.assertTrue(
                    fixtures.is_dir(), "%s/%s missing" % (rule.id, label)
                )

    def test_findings_carry_rule_id_path_and_line(self):
        findings = findings_for("kind: Deployment\n" + CLEAN_MANIFEST + "  ")
        for finding in findings:
            self.assertIn(finding.rule, BASELINE_RULES | {"yaml-parse"})
            self.assertTrue(finding.path)
            self.assertGreaterEqual(finding.line, 1)


class WorkloadRulesTest(unittest.TestCase):
    def test_mutable_tag_fires_and_digest_does_not(self):
        self.assertIn("images-mutable-tag", rules_hit(MANIFEST.replace("IMAGE", "ghcr.io/heimdall/api:latest")))
        self.assertIn("images-mutable-tag", rules_hit(MANIFEST.replace("IMAGE", "ghcr.io/heimdall/api")))
        self.assertNotIn(
            "images-mutable-tag", rules_hit(CLEAN_MANIFEST)
        )

    def test_unapproved_registry_fires_and_allowlisted_passes(self):
        self.assertIn(
            "images-registry-allowlist", rules_hit(MANIFEST.replace("IMAGE", "docker.io/library/api:v1"))
        )
        self.assertNotIn(
            "images-registry-allowlist", rules_hit(MANIFEST.replace("IMAGE", "ghcr.io/heimdall/api:v1.4.2"))
        )

    def test_missing_resources_and_security_fire_clean_is_silent(self):
        bare = MANIFEST.replace("IMAGE", "ghcr.io/heimdall/api:v1").replace(
            """          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
""", "")
        self.assertIn("resources-requests-limits", rules_hit(bare))
        noctx = MANIFEST.replace("      securityContext:\n        runAsNonRoot: true\n", "")
        self.assertIn("pod-security-restricted", rules_hit(noctx))
        clean = rules_hit(CLEAN_MANIFEST)
        self.assertNotIn("resources-requests-limits", clean)
        self.assertNotIn("pod-security-restricted", clean)
        self.assertNotIn("host-access-denied", clean)

    def test_host_access_and_privileged(self):
        privileged = CLEAN_MANIFEST.replace(
            "readOnlyRootFilesystem: true", "readOnlyRootFilesystem: true\n            privileged: true"
        )
        self.assertIn("host-access-denied", rules_hit(privileged))

    def test_inline_secret_fires_and_secret_ref_is_clean(self):
        inline = CLEAN_MANIFEST.replace(
            "              valueFrom:\n                secretKeyRef: { name: db, key: password }",
            "              value: hunter2",
        )
        self.assertIn("no-inline-secrets", rules_hit(inline))
        self.assertNotIn("no-inline-secrets", rules_hit(CLEAN_MANIFEST))

    def test_string_data_fires(self):
        secret = "apiVersion: v1\nkind: Secret\nmetadata:\n  name: s\nstringData:\n  password: x\n"
        self.assertIn("no-inline-secrets", rules_hit(secret))


class PlatformRulesTest(unittest.TestCase):
    def test_default_deny_needed_and_satisfied(self):
        self.assertIn("networkpolicy-default-deny", rules_hit(CLEAN_MANIFEST))
        with_np = CLEAN_MANIFEST + """\
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: api
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
"""
        self.assertNotIn("networkpolicy-default-deny", rules_hit(with_np))

    def test_default_deny_partial_policy_is_not_enough(self):
        partial = CLEAN_MANIFEST + """\
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ingress-only
  namespace: api
spec:
  podSelector: {}
  policyTypes: [Ingress]
"""
        self.assertIn('networkpolicy-default-deny', {f.rule for f in findings_for(partial)})

    def test_signed_admission_audit_and_missing_verify_fire(self):
        audit = """\
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-images
spec:
  validationFailureAction: Audit
  rules:
    - name: verify
      match: { any: [{ resources: { kinds: [Pod] } }] }
      verifyImages:
        - imageReferences: ["ghcr.io/heimdall/*"]
"""
        self.assertIn("images-signed-admission", rules_hit(audit))
        enforced = audit.replace("validationFailureAction: Audit", "validationFailureAction: Enforce")
        self.assertNotIn("images-signed-admission", rules_hit(enforced))


class TerraformRulesTest(unittest.TestCase):
    def test_wildcard_iam_fires_scoped_does_not(self):
        findings = engine.scan_tf(
            'Action   = "*"\nResource = "*"\n', "role.tf"
        )
        self.assertEqual({f.rule for f in findings}, {"iam-wildcard"})
        self.assertFalse(engine.scan_tf(
            'Action = ["ecr:GetAuthorizationToken", "s3:GetObject"]\n'
            'Resource = ["arn:aws:s3:::artifacts-prod/*"]\n',
            "role.tf",
        ))

    def test_service_wide_action_fires(self):
        findings = engine.scan_tf('Action   = "s3:*"\n', "role.tf")
        self.assertEqual([f.rule for f in findings], ["iam-wildcard"])

    def test_unpinned_provider_fires(self):
        findings = engine.scan_tf('provider "aws" {\n}\n', "m.tf")
        rules = {f.rule for f in findings}
        self.assertIn("iac-pinned", rules)


class PinningTest(unittest.TestCase):
    def test_unpinned_providers_report_both_gaps(self):
        findings = engine.scan_tf('provider "aws" {\n  region = "eu-west-1"\n}\n', "m.tf")
        rules = {f.rule for f in findings}
        self.assertIn("iac-pinned", rules)
        self.assertEqual(len([f for f in findings if f.rule == "iac-pinned"]), 2)

    def test_pinned_module_is_silent(self):
        findings = engine.scan_tf(
            'terraform {\n  required_version = "~> 1.9.0"\n}\n\nprovider "aws" {\n  version = ">= 5.60.0"\n}\n',
            "m.tf",
        )
        self.assertEqual(findings, [])


class FixtureMatrixTest(unittest.TestCase):
    """The selftest table must be green for every rule in the pack."""

    def test_selftest_table_green(self):
        lines, failures = engine.selftest(REPO_ROOT / "lints" / "fixtures")
        self.assertEqual(failures, [])
        self.assertEqual(len(lines), 2 + 2 * len(engine.RULES))

    def test_scan_path_dispatches_tf_files(self):
        findings = engine.scan_path(
            REPO_ROOT / "lints" / "fixtures" / "iam-wildcard" / "failing"
        )
        self.assertTrue(any(f.rule == "iam-wildcard" for f in findings))


class ExitCodeTest(unittest.TestCase):
    def test_main_selftest_exits_zero(self):
        self.assertEqual(engine.main(["--selftest"]), 0)

    def test_main_scan_with_findings_exits_nonzero(self):
        self.assertEqual(engine.main([str(REPO_ROOT / "lints" / "fixtures" / "images-mutable-tag" / "failing")]), 1)

    def test_main_scan_clean_exits_zero(self):
        self.assertEqual(engine.main([str(REPO_ROOT / "lints" / "fixtures" / "iac-pinned" / "passing")]), 0)

    def test_main_with_no_paths_is_zero(self):
        self.assertEqual(engine.main([]), 0)


class YamlParseTest(unittest.TestCase):
    def test_inline_map_seq_entries_parse_as_maps(self):
        value, _ = engine.parse_yaml("containers:\n  - name: api\n      \n  - name: db\n")
        self.assertEqual(
            value,
            {"containers": [{"name": "api"}, {"name": "db"}]},
        )

    def test_multi_doc_splitter(self):
        docs = list(engine._iter_yaml_docs("a: 1\n---\nb: 2\n"))
        self.assertEqual(len(docs), 2)
        self.assertEqual(docs[0][0], 1)
        self.assertEqual(docs[1][0], 3)

    def test_invalid_yaml_is_a_parse_finding(self):
        findings = findings_for("apiVersion: v1\n b: 2\n")
        hit = [f for f in findings if f.rule == "yaml-parse"]
        self.assertTrue(hit)

    def test_non_workload_docs_are_untouched(self):
        self.assertEqual(rules_hit("apiVersion: v1\nkind: Service\nspec:\n  ports: [{ port: 80 }]\n"), set())


class EngineScanTextTest(unittest.TestCase):
    def test_engine_rules_table_is_complete(self):
        table, failures = engine.selftest(REPO_ROOT / "lints" / "fixtures")
        self.assertEqual(failures, [])
        for rule_id in BASELINE_RULES:
            self.assertTrue(any(rule_id in line.split()[0] for line in table[2:]))
    def test_rule_table_rendered(self):
        table, _ = engine.selftest(REPO_ROOT / "lints" / "fixtures")
        self.assertIn("rule", table[0])
        self.assertIn("section", table[0])


if __name__ == "__main__":
    unittest.main()
