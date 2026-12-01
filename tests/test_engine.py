#!/usr/bin/env python3
"""Tests for lints/engine.py — the policy engine."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
import unittest.mock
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


class ScanSurfaceTest(unittest.TestCase):
    """Directory scans read only policy files (YAML and Terraform)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_non_yaml_files_are_ignored(self):
        self.write("bad.yaml", MANIFEST.replace("IMAGE", "ghcr.io/heimdall/api:latest"))
        self.write("NOTES.md", "The policy has `Action = \"*\"` right here. { broken: [\n")
        self.write("run.sh", "#!/bin/sh\nkubectl apply -f .\n")
        self.write("data.json", "{\"broken\": [}")
        self.write("hello.txt", "Action = *\n")
        findings = engine.scan_path(self.root)
        self.assertCountEqual(
            [f.rule for f in findings],
            ["networkpolicy-default-deny", "images-signed-admission", "images-mutable-tag"],
        )

    def test_generated_lock_file_is_ignored(self):
        self.write(
            ".terraform.lock.hcl",
            'provider "registry.terraform.io/hashicorp/aws" {\n  version = "5.60.0"\n}\n',
        )
        self.assertEqual(engine.scan_path(self.root), [])

    def test_single_non_policy_file_scan_is_empty(self):
        path = self.write("README.md", "no policy surface\n")
        self.assertEqual(engine.scan_path(path), [])


class LineAnchoringTest(unittest.TestCase):
    """Findings point at the offending element's line, not the doc start."""

    DOC = """apiVersion: apps/v1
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
      containers:
        - name: api
          image: registry.example.com/api:latest
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
"""

    def line_of(self, text, needle):
        for i, line in enumerate(text.split("\n"), 1):
            if needle in line:
                return i
        raise AssertionError("needle not found: %s" % needle)

    def test_image_finding_points_at_the_image_line(self):
        findings = engine.scan_text(self.DOC, "doc.yaml")
        hits = [f for f in findings if f.rule == "images-mutable-tag"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].line, self.line_of(self.DOC, "registry.example.com/api:latest"))

    def test_string_data_points_at_stringdata_line(self):
        doc = """\
apiVersion: v1
kind: Secret
metadata:
  name: s
  namespace: api
stringData:
  password: hunter2
"""
        findings = [f for f in engine.scan_text(doc, "doc.yaml") if f.rule == "no-inline-secrets"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, self.line_of(doc, "stringData"))

    def test_privileged_and_hostpath_line(self):
        doc = """\
apiVersion: v1
kind: Pod
metadata:
  name: debug
  namespace: api
spec:
  securityContext:
    runAsNonRoot: true
  containers:
    - name: shell
      image: registry.example.com/api:v1
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
      resources:
        requests: { cpu: 100m, memory: 128Mi }
        limits: { cpu: "1", memory: 256Mi }
  volumes:
    - name: host
      hostPath: { path: / }
"""
        findings = engine.scan_text(doc, "doc.yaml")
        privileged = [f for f in findings if f.rule == "host-access-denied" and "privileged" in f.message]
        hostpath = [f for f in findings if f.rule == "host-access-denied" and "hostPath" in f.message]
        self.assertEqual(privileged[0].line, self.line_of(doc, "privileged: true"))
        self.assertEqual(hostpath[0].line, self.line_of(doc, "hostPath"))

    def test_inline_env_value_line(self):
        doc = """\
apiVersion: v1
kind: Pod
metadata:
  name: app
  namespace: api
spec:
  securityContext:
    runAsNonRoot: true
  containers:
    - name: app
      image: registry.example.com/app:v1
      env:
        - name: FOO
          value: not-a-secret
        - name: DB_PASSWORD
          value: hunter2
      resources:
        requests: { cpu: 100m, memory: 128Mi }
        limits: { cpu: "1", memory: 256Mi }
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
"""
        findings = [f for f in engine.scan_text(doc, "doc.yaml") if f.rule == "no-inline-secrets"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, self.line_of(doc, "value: hunter2"))


    def test_multi_document_lines_are_file_absolute(self):
        doc = """\
apiVersion: v1
kind: Namespace
metadata:
  name: prod
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: prod
spec:
  template:
    spec:
      containers:
        - name: web
          image: registry.example.com/api:latest
"""
        hits = [f for f in engine.scan_text(doc, "multi.yaml") if f.rule == "images-mutable-tag"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].line, self.line_of(doc, "registry.example.com/api:latest"))


class SignedAdmissionTest(unittest.TestCase):
    WORKLOAD = """\
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: api
spec:
  selector:
    matchLabels: { app: api }
  template:
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: api
          image: ghcr.io/heimdall/api:v1.4.2
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: "1", memory: 512Mi }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
"""

    POLICY = """\
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-images
spec:
  validationFailureAction: Enforce
  rules:
    - name: verify
      match: { any: [{ resources: { kinds: [Pod] } }] }
      verifyImages:
        - imageReferences: ["ghcr.io/heimdall/*"]
          verifyDigest: true
"""

    def rules_hit(self, text):
        return {f.rule for f in engine.scan_text(text, "doc.yaml")}

    def test_tree_without_any_policy_reports_absence(self):
        self.assertIn("images-signed-admission", self.rules_hit(self.WORKLOAD))

    def test_workloads_with_enforcing_policy_are_silent(self):
        self.assertNotIn(
            "images-signed-admission",
            self.rules_hit(self.WORKLOAD + "\n---\n" + self.POLICY),
        )

    def test_deny_latest_policy_is_not_flagged_per_policy(self):
        deny_latest = self.POLICY.replace(
            "  validationFailureAction: Enforce\n  rules:\n    - name: verify\n      match: { any: [{ resources: { kinds: [Pod] } }] }\n      verifyImages:\n        - imageReferences: [\"ghcr.io/heimdall/*\"]\n          verifyDigest: true\n",
            "  validationFailureAction: Enforce\n  rules:\n    - name: deny-latest\n      match: { any: [{ resources: { kinds: [Pod] } }] }\n      validate:\n        message: \"no latest\"\n        pattern: { spec: { containers: [{ image: \"*:!*latest*\" }] } }\n",
        )
        findings = engine.scan_text(deny_latest, "doc.yaml")
        policy_level = [f for f in findings if f.rule == "images-signed-admission" and "require-signed-images" in f.message]
        self.assertEqual(policy_level, [])

    def test_verify_images_without_image_references_is_flagged(self):
        untethered = self.POLICY.replace(
            '        - imageReferences: ["ghcr.io/heimdall/*"]\n          verifyDigest: true\n',
            '        - mutateDigest: true\n',
        )
        findings = engine.scan_text(untethered, "doc.yaml")
        self.assertTrue(any("does not target images" in f.message for f in findings if f.rule == "images-signed-admission"))

    def test_fixtures_cover_tree_absence(self):
        directory = REPO_ROOT / "lints" / "fixtures" / "images-signed-admission" / "failing"
        findings = engine.scan_path(directory)
        self.assertTrue(any("no enforcing signed-image admission policy" in f.message for f in findings))


class TreeNetworkPolicyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    BASE = CLEAN_MANIFEST.split("---")[0]

    def test_policy_in_another_file_satisfies_the_namespace(self):
        (self.root / "workloads.yaml").write_text(self.BASE, encoding="utf-8")
        (self.root / "networkpolicy.yaml").write_text(
            "apiVersion: networking.k8s.io/v1\nkind: NetworkPolicy\nmetadata:\n"
            "  name: default-deny\n  namespace: api\nspec:\n  podSelector: {}\n"
            "  policyTypes: [Ingress, Egress]\n",
            encoding="utf-8",
        )
        rules = {f.rule for f in engine.scan_path(self.root)}
        self.assertNotIn("networkpolicy-default-deny", rules)
        single = {f.rule for f in engine.scan_text(self.BASE, "workloads.yaml")}
        self.assertIn("networkpolicy-default-deny", single)

    def test_comment_fixture_still_validates(self):
        directory = REPO_ROOT / "lints" / "fixtures" / "networkpolicy-default-deny" / "passing"
        rules = {f.rule for f in engine.scan_path(directory) if f.rule == "networkpolicy-default-deny"}
        self.assertEqual(rules, set())
        value, _ = engine.parse_yaml((directory / "deployment.yaml").read_text(encoding="utf-8"))
        container = value["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(container["name"], "api")
        self.assertEqual(container["image"].rsplit(":", 1)[1], "v1.4.2")


class RequiredProvidersTest(unittest.TestCase):
    def test_required_providers_only_pin_is_accepted(self):
        path = REPO_ROOT / "lints" / "fixtures" / "iac-pinned" / "passing" / "module2.tf"
        self.assertEqual(engine.scan_tf(path.read_text(encoding="utf-8"), path.as_posix()), [])

    def test_required_providers_entry_without_version_fires(self):
        path = REPO_ROOT / "lints" / "fixtures" / "iac-pinned" / "failing" / "module2.tf"
        findings = engine.scan_tf(path.read_text(encoding="utf-8"), path.as_posix())
        self.assertEqual([f.rule for f in findings], ["iac-pinned"])

    def test_lock_file_is_not_scanned(self):
        path = REPO_ROOT / "lints" / "fixtures" / "iac-pinned" / "passing" / ".terraform.lock.hcl"
        self.assertFalse(engine._policy_file(path))
        path2 = REPO_ROOT / "lints" / "fixtures" / "iam-wildcard" / "failing" / "NOTES.md"
        self.assertFalse(engine._policy_file(path2))


class AllowlistOverrideTest(unittest.TestCase):
    def test_env_var_override_names_the_applied_allowlist(self):
        previous = os.environ.get("DEVOPS_ALLOWED_REGISTRIES")
        try:
            os.environ["DEVOPS_ALLOWED_REGISTRIES"] = "registry.corp/"
            self.assertEqual(engine.allowed_registries(), ("registry.corp/",))
            findings = engine.scan_text(
                CLEAN_MANIFEST.replace(
                    "ghcr.io/heimdall/api@sha256:0f4c2f6e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d5c7e9b1a3d",
                    "ghcr.io/heimdall/api:v1.4.2",
                ),
                "doc.yaml",
            )
            hits = [f for f in findings if f.rule == "images-registry-allowlist"]
            self.assertEqual(len(hits), 1)
            self.assertIn("registry.corp/", hits[0].message)
        finally:
            if previous is None:
                os.environ.pop("DEVOPS_ALLOWED_REGISTRIES", None)
            else:
                os.environ["DEVOPS_ALLOWED_REGISTRIES"] = previous

    def test_platform_yaml_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            platform = Path(tmp) / "platform.yaml"
            platform.write_text('allowed_registries:\n  - registry.tenant.internal/\n', encoding="utf-8")
            with unittest.mock.patch.object(engine, "PLATFORM_ALLOWLIST", platform):
                self.assertEqual(engine.allowed_registries(), ("registry.tenant.internal/",))
            self.assertEqual(engine.allowed_registries(), engine.DEFAULT_ALLOWLIST)
