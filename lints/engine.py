#!/usr/bin/env python3
"""The beautifuldevops policy engine: a stdlib-only port of the playbook's
policy-as-code checks (PLAYBOOK_DEVOPS_INFRA.md §4.4, §5.3).

Each rule restates one playbook requirement, carries the section it comes
from, and is exercised by fixtures under lints/fixtures/<rule>/:

    lints/fixtures/<rule>/failing   must fire the rule (a finding with its id)
    lints/fixtures/<rule>/passing   must be silent for the rule

`python3 lints/engine.py --selftest` runs the matrix and prints the
rule-by-rule table; it exits non-zero when an expected rule does not fire.
The same scanner backs scripts/check-examples.py, which validates the YAML
example blocks in the docs. Every rule maps 1:1 to a playbook section and
can be ported to Conftest/OPA (Rego), Checkov/Trivy, or Kyverno; the Python
harness is the gate that proves the rules fire.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

ENGINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_DIR.parent


def _load_check_skill():
    """Import scripts/check-skill.py by path to reuse its YAML subset parser."""
    if _load_check_skill.module is not None:
        return _load_check_skill.module
    script = REPO_ROOT / "scripts" / "check-skill.py"
    spec = importlib.util.spec_from_file_location("check_skill", script)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % script)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _load_check_skill.module = module
    return module


_load_check_skill.module = None


_ENTRY_RE = re.compile(r"^([^:{}\s\"'][^:]*?)\s*:(\s|$)")


def parse_yaml(text: str) -> Tuple[Any, Dict[Tuple[str, ...], int]]:
    """Parse one YAML document, tolerating inline map sequence entries.

    The manifest surface of Kubernetes writes lists like `containers:` as
    `- key: value` items with sibling keys on deeper lines. The skill
    checker's subset parser reads those items as bare scalars, so the engine
    parses with a subclass whose sequence branch treats such an item as the
    first entry of a map and consumes the deeper sibling keys with it.
    """
    module = _load_check_skill()
    return _parser_class(module)(text).parse()


def _parser_class(module):
    YamlParser = module.YamlParser

    class Patched(YamlParser):
        def _parse_seq(self, indent, path):
            items: List[Any] = []
            index = 0
            while True:
                self._skip_empty()
                if self.i >= len(self.lines):
                    break
                line = self.lines[self.i]
                ind = self._indent(line)
                if ind < indent:
                    break
                if ind != indent:
                    raise module.YamlError(self.i + 1, "unexpected indent")
                content = line[ind:]
                if not (content.startswith("- ") or content == "-"):
                    break
                line_no = self.i + 1
                self.i += 1
                item_path = path + (str(index),)
                self.locs[item_path] = line_no
                rest = "" if content == "-" else content[2:].strip()
                if rest == "":
                    self._skip_empty()
                    if self.i < len(self.lines) and self._indent(self.lines[self.i]) > indent:
                        items.append(self._parse_value(self._indent(self.lines[self.i]), item_path))
                    else:
                        items.append(None)
                elif _ENTRY_RE.match(rest):
                    items.append(_parse_inline_map_item(self, rest, indent, item_path))
                else:
                    items.append(self._parse_scalar(rest, line_no))
                index += 1
            return items

    return Patched


def _parse_inline_map_item(parser, rest, seq_indent, path):
    """One sequence item `- key: value` plus its deeper sibling keys."""
    line_no = parser.i  # the sequence loop has already advanced past the line
    key, tail = parser._split_key(rest, line_no)
    result: Dict[str, Any] = {}
    parser.locs[path + (key,)] = line_no
    tail = tail.strip()

    def deeper_keys():
        if parser.i < len(parser.lines) and not parser._is_empty(parser.lines[parser.i]):
            indent = parser._indent(parser.lines[parser.i])
            if indent > seq_indent:
                result.update(parser._parse_map(indent, path))
                return True
        return False

    if tail in ("|", "|-", "|+", ">", ">-", ">+"):
        result[key] = parser._parse_block(seq_indent, tail)
    elif tail:
        result[key] = parser._parse_scalar(tail, line_no)
        deeper_keys()
    else:
        parser._skip_empty()
        if parser.i < len(parser.lines) and not parser._is_empty(parser.lines[parser.i]) and parser._indent(parser.lines[parser.i]) > seq_indent:
            result[key] = parser._parse_value(parser._indent(parser.lines[parser.i]), path + (key,))
            deeper_keys()
        else:
            result[key] = None
    return result


WORKLOAD_KINDS = {
    "Pod", "Deployment", "ReplicaSet", "StatefulSet", "DaemonSet", "Job", "CronJob",
}
MUTABLE_TAGS = ("latest",)
SECRET_KEY_RE = re.compile(
    r"(?i)(?:^|_)(?:passwo?rds?|passwd|secrets?|tokens?|api[_-]?keys?|"
    r"private[_-]?keys?|credentials?|client[_-]?secrets?)"
)
# The allowlist below is the repo's default; a platform pins its own set here
# (the playbook's registry decision D8: a private registry with tag
# immutability). Fixtures and doc examples use these prefixes.
ALLOWED_REGISTRIES: Tuple[str, ...] = (
    "ghcr.io/heimdall/",
    "registry.example.com/",
)
TF_ACTION_RE = re.compile(
    r"(?m)^[^\n]*?\b(Action|Actions|Resource|Resources)\s*=\s*(\[[^\]]*\]|\"[^\"]*\")"
)
REQUIRED_VERSION_RE = re.compile(r"(?m)^\s*required_version\s*=")
PROVIDER_RE = re.compile(r"(?m)^\s*provider\s+\"([^\"]+)\"\s*\{\s*$")


@dataclass(frozen=True)
class Finding:
    rule: str          # the rule id this finding belongs to
    message: str       # what failed
    path: str          # the file the finding came from
    line: int          # 1-based line, 1 when not tied to a line


@dataclass
class Rule:
    """One playbook requirement the engine enforces."""

    id: str                      # stable rule id, e.g. "images-mutable-tag"
    section: str                 # the playbook section it restates
    summary: str                 # one line for the rule table


def _pod_spec(kind: str, doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    spec = doc.get("spec")
    if not isinstance(spec, dict):
        return None
    if kind == "Pod":
        inner = spec.get("containers") or spec.get("initContainers")
        return spec if isinstance(inner, list) else None
    template = spec.get("template")
    if not isinstance(template, dict):
        return None
    pod = template.get("spec")
    return pod if isinstance(pod, dict) else None


def _containers(pod: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    for key in ("containers", "initContainers"):
        value = pod.get(key)
        if not isinstance(value, list):
            continue
        for i, container in enumerate(value):
            if isinstance(container, dict):
                out.append("%s[%d]" % (key, i))
    return out


def _lookup(pod: Dict[str, Any], entry: str) -> Optional[Dict[str, Any]]:
    key, _, index = entry.rpartition("[")
    value = pod.get(key)
    if not isinstance(value, list):
        return None
    i = int(index.rstrip("]"))
    container = value[i] if 0 <= i < len(value) else None
    return container if isinstance(container, dict) else None


def _container_images(doc: Dict[str, Any]) -> List[Tuple[str, str]]:
    kind = doc.get("kind")
    pod = _pod_spec(kind, doc)
    if pod is None:
        return []
    out = []
    for entry in _containers(pod):
        container = _lookup(pod, entry)
        image = container.get("image") if container else None
        if isinstance(image, str):
            out.append((entry, image))
        else:
            out.append((entry, ""))
    return out


def _workload_meta(doc: Any) -> Tuple[str, Optional[Dict[str, Any]]]:
    kind = doc.get("kind")
    meta = doc.get("metadata")
    return kind, (meta if isinstance(meta, dict) else {})


def _images_mutable_tag(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§5.3 No mutable tags: production references digest pins or immutable tags."""
    if not _is_workload(doc):
        return
    for entry, image in _container_images(doc):
        line = _container_line(doc, entry)
        if not image:
            findings.append(Finding(rule_id, "container %s has no image" % entry, rel, line))
            continue
        if "@" in image:
            continue  # digest-pinned
        if ":" not in image:
            findings.append(
                Finding(rule_id, "container %s image %r is tag-only; pin a digest or immutable tag" % (entry, image), rel, line)
            )
            continue
        if image.rsplit(":", 1)[1] in MUTABLE_TAGS:
            findings.append(
                Finding(rule_id, "container %s image %r uses the mutable tag latest" % (entry, image), rel, line)
            )


def _images_registry_allowlist(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§5.3 Signed images: only images from the approved registries."""
    if not _is_workload(doc):
        return
    for entry, image in _container_images(doc):
        if not image:
            continue
        if not any(image.startswith(prefix) for prefix in ALLOWED_REGISTRIES):
            findings.append(
                Finding(rule_id, "container %s image %r is not on the approved registry allowlist" % (entry, image), rel, _container_line(doc, entry))
            )


def _resources_requests_limits(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§5.3 Resources: requests and limits required on every container."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    for entry in _containers(pod):
        container = _lookup(pod, entry)
        resources = container.get("resources") if container else None
        if not isinstance(resources, dict):
            findings.append(Finding(rule_id, "container %s declares no resources" % entry, rel, _container_line(doc, entry)))
            continue
        for side in ("requests", "limits"):
            block = resources.get(side)
            if not isinstance(block, dict):
                findings.append(Finding(rule_id, "container %s is missing resources.%s" % (entry, side), rel, _container_line(doc, entry)))
                continue
            for key in ("cpu", "memory"):
                if key not in block:
                    findings.append(Finding(rule_id, "container %s is missing resources.%s.%s" % (entry, side, key), rel, _container_line(doc, entry)))


def _pod_security_restricted(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§5.3 Pod Security restricted: non-root, no escalation, read-only root FS."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    security = pod.get("securityContext")
    if not isinstance(security, dict):
        findings.append(Finding(rule_id, "pod declares no securityContext", rel, doc_line_for_doc(doc) or 1))
    elif security.get("runAsNonRoot") is not True:
        findings.append(Finding(rule_id, "pod securityContext.runAsNonRoot is not true", rel, doc_line_for_doc(doc) or 1))
    for entry in _containers(pod):
        container = _lookup(pod, entry)
        ctx = container.get("securityContext") if container else None
        if not isinstance(ctx, dict):
            findings.append(Finding(rule_id, "container %s declares no securityContext" % entry, rel, _container_line(doc, entry)))
            continue
        if ctx.get("allowPrivilegeEscalation") is not False:
            findings.append(Finding(rule_id, "container %s does not set allowPrivilegeEscalation: false" % entry, rel, _container_line(doc, entry)))
        if ctx.get("readOnlyRootFilesystem") is not True:
            findings.append(Finding(rule_id, "container %s does not set readOnlyRootFilesystem: true" % entry, rel, _container_line(doc, entry)))


def _host_isolation(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§5.3 Host access: deny hostNetwork/hostPID/hostPath/privileged."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    security = pod.get("securityContext") if isinstance(pod.get("securityContext"), dict) else {}
    for key in ("hostNetwork", "hostPID", "hostIPC"):
        if security.get(key) is True or pod.get(key) is True:
            findings.append(Finding(rule_id, "%s is true; host namespaces are denied" % key, rel, doc_line_for_doc(doc) or 1))
    for entry in _containers(pod):
        container = _lookup(pod, entry)
        ctx = container.get("securityContext") if container else None
        if isinstance(ctx, dict) and ctx.get("privileged") is True:
            findings.append(Finding(rule_id, "container %s is privileged" % entry, rel, _container_line(doc, entry)))
    volumes = pod.get("volumes")
    if isinstance(volumes, list):
        for i, volume in enumerate(volumes, 0):
            if isinstance(volume, dict) and "hostPath" in volume:
                findings.append(Finding(rule_id, "volume %s uses hostPath" % str(volume.get("name", i)), rel, doc_line_for_doc(doc) or 1))


def _is_workload(doc: Any) -> bool:
    return isinstance(doc, dict) and doc.get("kind") in WORKLOAD_KINDS


def _no_inline_secrets(rule_id: str, doc: Any, rel: str, findings: List[Finding]) -> None:
    """§3.3 No secrets in Git: no stringData and no literal secret env values."""
    if not isinstance(doc, dict):
        return
    kind, meta = _workload_meta(doc)
    line = doc_line_for_doc(doc) or 1
    if kind == "Secret":
        string_data = doc.get("stringData")
        if isinstance(string_data, dict) and string_data:
            findings.append(Finding(rule_id, "Secret %r carries inline plaintext stringData; sync from the secret manager" % meta.get("name", "?"), rel, line))
    if not _is_workload(doc):
        return
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    for entry in _containers(pod):
        container = _lookup(pod, entry)
        env = container.get("env") if container else None
        if not isinstance(env, list):
            continue
        for entry_env in env:
            if not isinstance(entry_env, dict):
                continue
            name = str(entry_env.get("name", ""))
            value = entry_env.get("value")
            has_value_from = isinstance(entry_env.get("valueFrom"), dict)
            if not name or has_value_from:
                continue
            if isinstance(value, str) and value and SECRET_KEY_RE.search(name):
                findings.append(Finding(rule_id, "container %s env %s holds an inline secret; use valueFrom secretKeyRef" % (entry, name), rel, _container_line(doc, entry)))


def _container_line(doc: Dict[str, Any], entry: str) -> int:
    line = doc_line_for_doc(doc)
    return line or 1


def doc_line_for_doc(doc: Any) -> int:
    if isinstance(doc, dict):
        line = doc.get("__line__")
        if isinstance(line, int):
            return line
    return 0


def _iter_yaml_docs(text: str) -> Iterator[Tuple[int, str]]:
    """Split a multi-document YAML file into (start line, body) pairs."""
    lines = text.splitlines()
    start: Optional[int] = None
    body: List[str] = []
    for number, line in enumerate(lines, 1):
        if re.fullmatch(r"---\s*", line) or re.fullmatch(r"\.\.\.\s*", line):
            if start is not None:
                yield start, "\n".join(body)
            start, body = None, []
            continue
        if start is None:
            if not line.strip():
                continue
            start = number
        body.append(line)
    if start is not None:
        yield start, "\n".join(body)


def scan_tf(text: str, rel: str) -> List[Finding]:
    """Rules over Terraform/OpenTofu text: wildcards and unpinned versions."""
    findings: List[Finding] = []
    for match in TF_ACTION_RE.finditer(text):
        line = text[: match.start()].count("\n") + 1
        key, rhs = match.group(1), match.group(2)
        for element in _tf_policy_values(rhs):
            if element == "*":
                findings.append(
                    Finding(
                        "iam-wildcard",
                        "IAM %s grants a bare wildcard %r; least privilege requires named actions and resources" % (key, element),
                        rel,
                        line,
                    )
                )
            elif "*" in element and key.startswith("Action"):
                findings.append(
                    Finding(
                        "iam-wildcard",
                        "IAM action %r grants every verb of a service; name the verbs the workload uses" % element,
                        rel,
                        line,
                    )
                )
    if PROVIDER_RE.search(text):
        if not REQUIRED_VERSION_RE.search(text):
            findings.append(Finding("iac-pinned", "the terraform block declares no pinned required_version", rel, 1))
        for match in PROVIDER_RE.finditer(text):
            depth = 0
            block_start = text.index("{", match.start())
            cursor = block_start
            while cursor < len(text):
                if text[cursor] == "{":
                    depth += 1
                elif text[cursor] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                cursor += 1
            block = text[block_start : cursor + 1] if depth == 0 else ""
            bare = re.sub(r"#.*", "", block)
            if "version" not in bare:
                line = text[: match.start()].count("\n") + 1
                findings.append(Finding("iac-pinned", "provider %r has no pinned version; providers and modules are versioned" % match.group(1), rel, line))
    return findings


def _tf_policy_values(rhs: str) -> List[str]:
    """The quoted elements of an IAM Action/Resource assignment."""
    inner = rhs.strip()
    if inner.startswith("[") and inner.endswith("]"):
        inner = inner[1:-1]
    return re.findall(r'"([^"\n]*)"', inner)


def scan_text(text: str, rel: str) -> List[Finding]:
    """Scan one fixture or example file (YAML multi-doc or Terraform text)."""
    findings: List[Finding] = []
    docs: List[Tuple[int, Any, Dict[Tuple[str, ...], int]]] = []
    for doc_start, body in _iter_yaml_docs(text):
        if not body.strip():
            continue
        try:
            value, locs = parse_yaml(body)
        except Exception as exc:
            findings.append(Finding("yaml-parse", "YAML: %s" % (getattr(exc, "message", str(exc))), rel, doc_start))
            continue
        docs.append((doc_start, _attach_line(value, doc_start), locs))
    for doc_start, doc, _ in docs:
        for rule_id, check in DOCUMENT_CHECKS:
            check(rule_id, doc, rel, findings)
    findings.extend(_default_deny_networkpolicy(docs, rel))
    findings.extend(_signed_image_admission(docs, rel))
    return findings


def _attach_line(value: Any, line: int) -> Any:
    if isinstance(value, dict):
        try:
            return {"__line__": line, **value}
        except TypeError:
            return value
    return value


def _default_deny_networkpolicy(docs: Sequence[Tuple[int, Any, Dict[Tuple[str, ...], int]]], rel: str) -> List[Finding]:
    """§5.3 Network: a default-deny NetworkPolicy is generated per namespace."""
    rule_id = "networkpolicy-default-deny"
    namespaces: Dict[str, int] = {}
    denied: set = set()
    for doc_start, doc, _ in docs:
        if not isinstance(doc, dict):
            continue
        kind, meta = _workload_meta(doc)
        namespace = str(meta.get("namespace", "default"))
        if kind in WORKLOAD_KINDS and kind != "Pod":
            namespaces.setdefault(namespace, doc_start)
        elif kind == "Pod":
            namespaces.setdefault(namespace, doc_start)
        if kind == "NetworkPolicy":
            spec = doc.get("spec") if isinstance(doc.get("spec"), dict) else doc
            policy_types = spec.get("policyTypes") if isinstance(spec.get("policyTypes"), list) else []
            selector = spec.get("podSelector")
            selector_dict = selector if isinstance(selector, dict) else None
            empty_selector = selector_dict is not None and len(selector_dict) == 0
            if empty_selector and "Ingress" in policy_types and "Egress" in policy_types:
                denied.add(namespace)
    findings: List[Finding] = []
    for namespace, line in sorted(namespaces.items()):
        if namespace not in denied:
            findings.append(Finding(rule_id, "namespace %r has workloads but no default-deny NetworkPolicy" % namespace, rel, line))
    return findings


def _signed_image_admission(docs: Sequence[Tuple[int, Any, Dict[Tuple[str, ...], int]]], rel: str) -> List[Finding]:
    """§5.3 Signed images: enforcement (not audit) that verifies signatures."""
    rule_id = "images-signed-admission"
    findings: List[Finding] = []
    for doc_start, doc, _ in docs:
        if not isinstance(doc, dict):
            continue
        spec = doc.get("spec")
        api = str(doc.get("apiVersion") or "")
        is_policy = isinstance(spec, dict) and (
            doc.get("kind") == "ClusterPolicy" or api.startswith("kyverno.io/") or "gatekeeper.sh" in api
        )
        if not is_policy:
            continue
        name = (doc.get("metadata") or {}).get("name", "?") if isinstance(doc.get("metadata"), dict) else "?"
        action = spec.get("validationFailureAction")
        if action != "Enforce":
            findings.append(Finding(rule_id, "admission policy %r has validationFailureAction %r; enforcement is the requirement" % (name, action), rel, doc_start))
            continue
        rules = spec.get("rules") or []
        verifies = any(isinstance(r, dict) and r.get("verifyImages") for r in rules if isinstance(r, dict))
        if not verifies:
            findings.append(Finding(rule_id, "admission policy %r does not verify image signatures" % name, rel, doc_start))
    return findings


DOCUMENT_CHECKS: List[Tuple[str, Callable[[str, Any, str, List[Finding]], None]]] = [
    ("images-mutable-tag", _images_mutable_tag),
    ("images-registry-allowlist", _images_registry_allowlist),
    ("resources-requests-limits", _resources_requests_limits),
    ("pod-security-restricted", _pod_security_restricted),
    ("host-access-denied", _host_isolation),
    ("no-inline-secrets", _no_inline_secrets),
]

RULES = [
    Rule(
        id="images-mutable-tag",
        section="DEVOPS_INFRA §5.3",
        summary="`latest` and tag-only image references are denied; pin digests or immutable tags",
    ),
    Rule(
        id="images-registry-allowlist",
        section="DEVOPS_INFRA §5.3",
        summary="images come from the approved registry allowlist",
    ),
    Rule(
        id="resources-requests-limits",
        section="DEVOPS_INFRA §5.3",
        summary="workloads declare CPU and memory requests and limits",
    ),
    Rule(
        id="pod-security-restricted",
        section="DEVOPS_INFRA §5.3",
        summary="containers run non-root, without privilege escalation, on a read-only root filesystem",
    ),
    Rule(
        id="host-access-denied",
        section="DEVOPS_INFRA §5.3",
        summary="no privileged containers, hostPath volumes, or host namespaces",
    ),
    Rule(
        id="networkpolicy-default-deny",
        section="DEVOPS_INFRA §5.3",
        summary="a default-deny NetworkPolicy exists for every namespace that has workloads",
    ),
    Rule(
        id="iam-wildcard",
        section="DEVOPS_INFRA §4.4",
        summary="no wildcard IAM actions or resources in a policy statement",
    ),
    Rule(
        id="iac-pinned",
        section="DEVOPS_INFRA §4.2",
        summary="Terraform/OpenTofu pins required_version and every provider version",
    ),
    Rule(
        id="no-inline-secrets",
        section="DEVOPS_INFRA §3.3",
        summary="no inline plaintext secrets; env secret values come from the secret manager",
    ),
    Rule(
        id="images-signed-admission",
        section="DEVOPS_INFRA §5.3",
        summary="an admission policy enforces signature verification for images",
    ),
]

RULE_BY_ID: Dict[str, Rule] = {rule.id: rule for rule in RULES}


def _fixture_rel(label: str, path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return "%s/%s" % (label, path.name)


def scan_path(path: Path, rel_label: str = "scan") -> List[Finding]:
    if path.is_dir():
        findings: List[Finding] = []
        for child in sorted(path.rglob("*")):
            if child.is_file():
                findings.extend(scan_path(child, rel_label))
        return findings
    rel = _fixture_rel(rel_label, path)
    text = path.read_text(encoding="utf-8")
    if path.suffix in (".tf", ".hcl"):
        return scan_tf(text, rel)
    return scan_text(text, rel)


def selftest(fixtures_root: Path) -> Tuple[List[str], List[str]]:
    """Run the fixture matrix. Return (table lines, failure messages)."""
    rows: List[Dict[str, str]] = []
    failures: List[str] = []
    for rule in RULES:
        for label, must_fire in (("failing", True), ("passing", False)):
            directory = fixtures_root / rule.id / label
            if not directory.is_dir():
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"})
                failures.append("%s/%s: fixtures missing" % (rule.id, label))
                continue
            findings = scan_path(directory, rule.id)
            bad = [f for f in findings if f.rule == "yaml-parse"]
            for f in bad:
                failures.append("%s/%s: %s" % (rule.id, label, format_finding(f)))
            hit = any(f.rule == rule.id for f in findings)
            if must_fire and not hit:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"})
                failures.append("%s/%s: rule did not fire" % (rule.id, label))
            elif not must_fire and hit:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "FIRED ON PASSING"})
                failures.append("%s/%s: rule fired on the passing fixture" % (rule.id, label))
            else:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "ok"})
    w_rule = max([10] + [len(r["rule"]) for r in rows])
    w_section = max([7] + [len(r["section"]) for r in rows])
    w_fixture = max([7] + [len(r["fixture"]) for r in rows])
    lines = [
        "%s  %s  %s  status" % ("rule".ljust(w_rule), "section".ljust(w_section), "fixture".ljust(w_fixture)),
        "%s  %s  %s  ------" % ("-" * w_rule, "-" * w_section, "-" * w_fixture),
    ]
    lines.extend(
        "%s  %s  %s  %s" % (r["rule"].ljust(w_rule), r["section"].ljust(w_section), r["fixture"].ljust(w_fixture), r["status"])
        for r in rows
    )
    return lines, failures


def format_finding(f: Finding) -> str:
    return "%s:%d: [%s] %s" % (f.path, f.line or 1, f.rule, f.message)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="beautifuldevops policy engine")
    parser.add_argument("paths", nargs="*", type=Path, help="files or directories to scan")
    parser.add_argument("--selftest", action="store_true", help="run the fixture matrix")
    args = parser.parse_args(argv)
    if args.selftest:
        lines, failures = selftest(REPO_ROOT / "lints" / "fixtures")
        sys.stdout.write("\n".join(lines) + "\n")
        if failures:
            for failure in failures:
                sys.stderr.write("check-lints: %s\n" % failure)
            return 1
        sys.stdout.write("\n%d rules fire on failing and stay silent on passing\n" % len(RULES))
        return 0
    findings: List[Finding] = []
    files: List[Path] = []
    for path in args.paths:
        if path.is_dir():
            files.extend(sorted(p for p in path.rglob("*") if p.is_file()))
        else:
            files.append(path)
    for path in files:
        findings.extend(scan_path(path))
    for f in findings:
        sys.stdout.write(format_finding(f) + "\n")
    sys.stdout.write("\n%d findings across %d files\n" % (len(findings), len(files)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
