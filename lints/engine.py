#!/usr/bin/env python3
"""The beautiful-devops policy engine: a stdlib-only port of the playbook's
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
import os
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
        # Comment (and blank) lines between sibling keys must not end the map:
        # skip them before peeking, or the remaining deeper keys never parse.
        parser._skip_empty()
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
DEFAULT_ALLOWLIST: Tuple[str, ...] = (
    "ghcr.io/heimdall/",
    "registry.example.com/",
)
ENV_ALLOWLIST = "DEVOPS_ALLOWED_REGISTRIES"
PLATFORM_ALLOWLIST = Path("lints") / "platform.yaml"


def allowed_registries() -> Tuple[str, ...]:
    """The registry allowlist in force for this scan.

    A platform overrides the engine's default by setting
    DEVOPS_ALLOWED_REGISTRIES (comma-separated prefixes) or by committing a
    lints/platform.yaml declaring an allowed_registries list. The finding
    message names the allowlist that was applied.
    """
    env = os.environ.get(ENV_ALLOWLIST)
    if env:
        return tuple(prefix.strip() for prefix in env.split(",") if prefix.strip())
    platform = REPO_ROOT / PLATFORM_ALLOWLIST
    if platform.is_file():
        try:
            value, _ = parse_yaml(platform.read_text(encoding="utf-8"))
        except Exception:
            return DEFAULT_ALLOWLIST
        if isinstance(value, dict):
            entries = value.get("allowed_registries")
            if isinstance(entries, list):
                names = tuple(str(e).strip() for e in entries if str(e).strip())
                if names:
                    return names
    return DEFAULT_ALLOWLIST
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


def _pod_prefix(kind: str) -> Tuple[str, ...]:
    """Locs path from the document root to the pod spec."""
    if kind in ("Pod",):
        return ("spec",)
    return ("spec", "template", "spec")


def _containers(pod: Dict[str, Any]) -> List[Tuple[str, int]]:
    out: List[Tuple[str, int]] = []
    for key in ("containers", "initContainers"):
        value = pod.get(key)
        if not isinstance(value, list):
            continue
        for index, container in enumerate(value):
            if isinstance(container, dict):
                out.append((key, index))
    return out


def _lookup(pod: Dict[str, Any], key: str, index: int) -> Optional[Dict[str, Any]]:
    value = pod.get(key)
    if not isinstance(value, list):
        return None
    container = value[index] if 0 <= index < len(value) else None
    return container if isinstance(container, dict) else None


def _element_line(
    locs: Dict[Tuple[str, ...], int],
    doc_start: int,
    *path: str,
) -> int:
    """The parser locs line for an element, falling back to the doc start."""
    line_num = locs.get(tuple(path), 0)
    return line_num + doc_start - 1 if line_num else doc_start


def _workload_meta(doc: Any) -> Tuple[str, Optional[Dict[str, Any]]]:
    kind = doc.get("kind")
    meta = doc.get("metadata")
    return kind, (meta if isinstance(meta, dict) else {})


def _images_mutable_tag(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§5.3 No mutable tags: production references digest pins or immutable tags."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        image = container.get("image") if container else None
        line = _element_line(locs, doc_start, *(prefix + (key, str(index), "image")))
        if not isinstance(image, str) or not image:
            findings.append(Finding(rule_id, "container %s[%d] has no image" % (key, index), rel, line))
            continue
        if "@" in image:
            continue  # digest-pinned
        if ":" not in image:
            findings.append(
                Finding(rule_id, "container %s[%d] image %r is tag-only; pin a digest or immutable tag" % (key, index, image), rel, line)
            )
            continue
        if image.rsplit(":", 1)[1] in MUTABLE_TAGS:
            findings.append(
                Finding(rule_id, "container %s[%d] image %r uses the mutable tag latest" % (key, index, image), rel, line)
            )


def _images_registry_allowlist(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§5.3 Signed images: only images from the approved registries."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    applied = allowed_registries()
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        image = container.get("image") if container else None
        if not isinstance(image, str) or not image:
            continue
        if not any(image.startswith(prefix_) for prefix_ in applied):
            line = _element_line(locs, doc_start, *(prefix + (key, str(index), "image")))
            findings.append(
                Finding(rule_id, "container %s[%d] image %r is not on the approved registry allowlist (%s)" % (key, index, image, ", ".join(applied)), rel, line)
            )


def _resources_requests_limits(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§5.3 Resources: requests and limits required on every container."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        resources = container.get("resources") if container else None
        base = prefix + (key, str(index), "resources")
        if not isinstance(resources, dict):
            findings.append(Finding(rule_id, "container %s[%d] declares no resources" % (key, index), rel, _element_line(locs, doc_start, *base)))
            continue
        for side in ("requests", "limits"):
            block = resources.get(side)
            if not isinstance(block, dict):
                findings.append(Finding(rule_id, "container %s[%d] is missing resources.%s" % (key, index, side), rel, _element_line(locs, doc_start, *(base + (side,)))))
                continue
            for bound in ("cpu", "memory"):
                if bound not in block:
                    findings.append(Finding(rule_id, "container %s[%d] is missing resources.%s.%s" % (key, index, side, bound), rel, _element_line(locs, doc_start, *base)))


def _pod_security_restricted(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§5.3 Pod Security restricted: non-root, no escalation, read-only root FS."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    security = pod.get("securityContext")
    if not isinstance(security, dict):
        findings.append(Finding(rule_id, "pod declares no securityContext", rel, _element_line(locs, doc_start, *(prefix + ("securityContext",)))))
    elif security.get("runAsNonRoot") is not True:
        findings.append(Finding(rule_id, "pod securityContext.runAsNonRoot is not true", rel, _element_line(locs, doc_start, *(prefix + ("securityContext", "runAsNonRoot")))))
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        ctx = container.get("securityContext") if container else None
        for field, expect in (
            ("allowPrivilegeEscalation", False),
            ("readOnlyRootFilesystem", True),
        ):
            line = _element_line(locs, doc_start, *(prefix + (key, str(index), "securityContext", field)))
            if not isinstance(ctx, dict):
                findings.append(Finding(rule_id, "container %s[%d] declares no securityContext" % (key, index), rel, line))
            elif ctx.get(field) is not expect:
                verb = "does not set %s: %s" % (field, str(expect).lower() if expect is True else "false")
                findings.append(
                    Finding(rule_id, "container %s[%d] %s" % (key, index, verb), rel, line)
                )


def _host_isolation(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§5.3 Host access: deny hostNetwork/hostPID/hostPath/privileged."""
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    security = pod.get("securityContext") if isinstance(pod.get("securityContext"), dict) else {}
    for field in ("hostNetwork", "hostPID", "hostIPC"):
        if security.get(field) is True or pod.get(field) is True:
            findings.append(Finding(rule_id, "%s is true; host namespaces are denied" % field, rel, _element_line(locs, doc_start, *(prefix + (field,)))))
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        ctx = container.get("securityContext") if container else None
        if isinstance(ctx, dict) and ctx.get("privileged") is True:
            line = _element_line(locs, doc_start, *(prefix + (key, str(index), "securityContext", "privileged")))
            findings.append(Finding(rule_id, "container %s[%d] is privileged" % (key, index), rel, line))
    volumes = pod.get("volumes")
    if isinstance(volumes, list):
        for index, volume in enumerate(volumes):
            if isinstance(volume, dict) and "hostPath" in volume:
                line = _element_line(locs, doc_start, *(prefix + ("volumes", str(index), "hostPath")))
                findings.append(Finding(rule_id, "volume %s uses hostPath" % str(volume.get("name", index)), rel, line))


def _no_inline_secrets(rule_id: str, doc, locs, doc_start, rel: str, findings: List[Finding]) -> None:
    """§3.3 No secrets in Git: no stringData and no literal secret env values."""
    if not isinstance(doc, dict):
        return
    kind, meta = _workload_meta(doc)
    if kind == "Secret":
        string_data = doc.get("stringData")
        if isinstance(string_data, dict) and string_data:
            findings.append(
                Finding(rule_id, "Secret %r carries inline plaintext stringData; sync from the secret manager" % meta.get("name", "?"), rel, _element_line(locs, doc_start, "stringData"))
            )
    if not _is_workload(doc):
        return
    kind, _ = _workload_meta(doc)
    pod = _pod_spec(kind, doc)
    if pod is None:
        return
    prefix = _pod_prefix(kind)
    for key, index in _containers(pod):
        container = _lookup(pod, key, index)
        env = container.get("env") if container else None
        if not isinstance(env, list):
            continue
        for env_index, entry in enumerate(env):
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name", ""))
            value = entry.get("value")
            has_value_from = isinstance(entry.get("valueFrom"), dict)
            if not name or has_value_from:
                continue
            line = _element_line(locs, doc_start, *(prefix + (key, str(index), "env", str(env_index), "value")))
            if isinstance(value, str) and value and SECRET_KEY_RE.search(name):
                findings.append(Finding(rule_id, "container %s[%d] env %s holds an inline secret; use valueFrom secretKeyRef" % (key, index, name), rel, line))


def _is_workload(doc: Any) -> bool:
    return isinstance(doc, dict) and doc.get("kind") in WORKLOAD_KINDS


DOCUMENT_CHECKS: List[Tuple[str, Callable[[str, Any, Any, int, str, List[Finding]], None]]] = [
    ("images-mutable-tag", _images_mutable_tag),
    ("images-registry-allowlist", _images_registry_allowlist),
    ("resources-requests-limits", _resources_requests_limits),
    ("pod-security-restricted", _pod_security_restricted),
    ("host-access-denied", _host_isolation),
    ("no-inline-secrets", _no_inline_secrets),
]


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


def _tf_block(text: str, header_match: "reMatch") -> str:
    """The balanced-brace body of a `header { ... }` block."""
    open_brace = text.index("{", header_match.end() - 1)
    depth = 0
    cursor = open_brace
    while cursor < len(text):
        if text[cursor] == "{":
            depth += 1
        elif text[cursor] == "}":
            depth -= 1
            if depth == 0:
                break
        cursor += 1
    return text[open_brace : cursor + 1] if depth == 0 else ""


REQUIRED_PROVIDERS_RE = re.compile(r"(?m)^\s*required_providers\s*\{")


def _has_pinned_version(segment: str) -> bool:
    return re.search(r"(?m)^\s*version\s*=", segment) is not None


def _required_providers_body(text: str) -> str:
    match = REQUIRED_PROVIDERS_RE.search(text)
    if not match:
        return ""
    return _tf_block(text, match)


def _required_providers_entry(body: str, provider: str) -> str:
    """The required_providers entry for one provider local name."""
    match = re.search(
        r"(?m)^[ \t]*%s\s*=\s*\{" % re.escape(provider), body
    )
    if match:
        return _tf_block(body, match)
    return ""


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
        required_body = _required_providers_body(text)
        for match in PROVIDER_RE.finditer(text):
            provider = match.group(1)
            block = _tf_block(text, match)
            line = text[: match.start()].count("\n") + 1
            if _has_pinned_version(block):
                continue
            entry = _required_providers_entry(required_body, provider)
            if entry and _has_pinned_version(entry):
                continue
            findings.append(
                Finding("iac-pinned", "provider %r has no pinned version; pin it in the provider block or in required_providers" % provider, rel, line)
            )
    return findings


def _tf_policy_values(rhs: str) -> List[str]:
    """The quoted elements of an IAM Action/Resource assignment."""
    inner = rhs.strip()
    if inner.startswith("[") and inner.endswith("]"):
        inner = inner[1:-1]
    return re.findall(r'"([^"\n]*)"', inner)


def _parse_yaml_doc(text: str) -> Tuple[Any, Dict[Tuple[str, ...], int]]:
    return parse_yaml(text)


def _yaml_docs(text: str, rel: str) -> Tuple[List[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]], List[Finding]]:
    """Parse one file's YAML documents into (rel, start, value, locs) rows."""
    docs: List[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]] = []
    parse_errors: List[Finding] = []
    for doc_start, body in _iter_yaml_docs(text):
        if not body.strip():
            continue
        try:
            value, locs = _parse_yaml_doc(body)
        except Exception as exc:
            parse_errors.append(
                Finding("yaml-parse", "YAML: %s" % (getattr(exc, "message", str(exc))), rel, doc_start)
            )
            continue
        docs.append((rel, doc_start, value, locs))
    return docs, parse_errors


def _check_docs(
    docs: Sequence[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]],
) -> List[Finding]:
    findings: List[Finding] = []
    for rel, doc_start, doc, locs in docs:
        for rule_id, check in DOCUMENT_CHECKS:
            check(rule_id, doc, locs, doc_start, rel, findings)
    return findings


def _default_deny_networkpolicy(
    docs: Sequence[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]],
) -> List[Finding]:
    """§5.3 Network: a default-deny NetworkPolicy per namespace with workloads.

    Evaluated across the whole scanned tree, so a namespace's workloads in
    one file satisfy the rule with the policy in another.
    """
    rule_id = "networkpolicy-default-deny"
    namespaces: Dict[Tuple[str, str], int] = {}
    denied: set = set()
    for rel, doc_start, doc, _ in docs:
        if not isinstance(doc, dict):
            continue
        kind, meta = _workload_meta(doc)
        namespace = str(meta.get("namespace", "default"))
        if kind in WORKLOAD_KINDS:
            namespaces.setdefault((rel, namespace), doc_start)
        elif kind == "NetworkPolicy":
            spec = doc.get("spec") if isinstance(doc.get("spec"), dict) else doc
            policy_types = spec.get("policyTypes") if isinstance(spec.get("policyTypes"), list) else []
            selector = spec.get("podSelector")
            selector_dict = selector if isinstance(selector, dict) else None
            empty_selector = selector_dict is not None and len(selector_dict) == 0
            if empty_selector and "Ingress" in policy_types and "Egress" in policy_types:
                denied.add(namespace)
    findings: List[Finding] = []
    for (rel, namespace), line in sorted(namespaces.items(), key=lambda item: (item[0][0], item[1])):
        if namespace not in denied:
            findings.append(
                Finding(rule_id, "namespace %r has workloads but no default-deny NetworkPolicy in the scanned tree" % namespace, rel, line)
            )
    return findings


def _signed_image_admission(
    docs: Sequence[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]],
) -> List[Finding]:
    """§5.3 Signed images: enforcement (not audit) that verifies signatures.

    Per policy: only policies that declare verifyImages are judged, and a
    verifyImages rule must target images (carry imageReferences); a policy
    that does not target images at all, such as a deny-latest ClusterPolicy,
    stays silent. At tree level: any workload in the scan requires at least
    one enforcing, image-targeting signed-image policy somewhere in the tree.
    """
    rule_id = "images-signed-admission"
    findings: List[Finding] = []
    enforcing = False
    workload_line: Optional[Tuple[str, int]] = None
    for rel, doc_start, doc, locs in docs:
        if not isinstance(doc, dict):
            continue
        if _is_workload(doc) and workload_line is None:
            workload_line = (rel, doc_start)
        spec = doc.get("spec")
        api = str(doc.get("apiVersion") or "")
        is_policy = isinstance(spec, dict) and (
            doc.get("kind") == "ClusterPolicy" or api.startswith("kyverno.io/") or "gatekeeper.sh" in api
        )
        if not is_policy:
            continue
        rules = spec.get("rules") or []
        verify_rules = [r for r in rules if isinstance(r, dict) and r.get("verifyImages")]
        if not verify_rules:
            continue  # not an image policy (e.g. a deny-latest validate policy)
        name = (doc.get("metadata") or {}).get("name", "?") if isinstance(doc.get("metadata"), dict) else "?"
        relative = locs.get(("spec", "validationFailureAction"), 0)
        line = relative + doc_start - 1 if relative else doc_start
        targeted = any(
            isinstance(item, dict) and item.get("imageReferences")
            for verify_rule in verify_rules
            for item in (verify_rule.get("verifyImages") or [])
            if isinstance(verify_rule.get("verifyImages"), list)
        )
        if not targeted:
            findings.append(
                Finding(rule_id, "admission policy %r verifyImages does not target images (no imageReferences)" % name, rel, line)
            )
            continue
        action = spec.get("validationFailureAction")
        if action != "Enforce":
            findings.append(
                Finding(rule_id, "admission policy %r has validationFailureAction %r; enforcement is the requirement" % (name, action), rel, line)
            )
            continue
        enforcing = True
    if workload_line is not None and not enforcing:
        findings.append(
            Finding(rule_id, "no enforcing signed-image admission policy in the scanned tree", workload_line[0], workload_line[1])
        )
    return findings


def scan_text(text: str, rel: str) -> List[Finding]:
    """Scan YAML text (one fixture file or one example block)."""
    docs, findings = _yaml_docs(text, rel)
    findings.extend(_check_docs(docs))
    findings.extend(_default_deny_networkpolicy(docs))
    findings.extend(_signed_image_admission(docs))
    return findings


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


# Only these file types carry policy surface; everything else (.md, .sh,
# .json, .txt, generated state, editor noise) is ignored in directory scans.
YAML_SUFFIXES = (".yaml", ".yml")
TF_SUFFIXES = (".tf", ".hcl")
GENERATED_IGNORES = (".terraform.lock.hcl",)


def _policy_file(path: Path) -> bool:
    name = path.name
    if any(name.endswith(suffix) for suffix in GENERATED_IGNORES):
        return False
    return path.suffix in YAML_SUFFIXES or path.suffix in TF_SUFFIXES


def scan_paths(paths: Sequence[Path], rel_label: str = "scan") -> List[Finding]:
    """Scan one tree: per-document rules, then tree-scoped rules across every
    parsed YAML doc and Terraform findings per file."""
    docs: List[Tuple[str, int, Any, Dict[Tuple[str, ...], int]]] = []
    findings: List[Finding] = []
    for path in sorted(paths):
        if not path.is_file():
            continue
        rel = _fixture_rel(rel_label, path)
        text = path.read_text(encoding="utf-8")
        if path.suffix in TF_SUFFIXES:
            findings.extend(scan_tf(text, rel))
            continue
        file_docs, parse_errors = _yaml_docs(text, rel)
        docs.extend(file_docs)
        findings.extend(parse_errors)
    findings.extend(_check_docs(docs))
    findings.extend(_default_deny_networkpolicy(docs))
    findings.extend(_signed_image_admission(docs))
    return findings


def scan_path(path: Path, rel_label: str = "scan") -> List[Finding]:
    """Scan a file or directory. Directories only read policy files."""
    if path.is_dir():
        return scan_paths([p for p in sorted(path.rglob("*")) if _policy_file(p)], rel_label)
    if not _policy_file(path):
        return []
    return scan_paths([path], rel_label)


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
    parser = argparse.ArgumentParser(description="beautiful-devops policy engine")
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
