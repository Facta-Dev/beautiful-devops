<!-- Example artifact. This is a full worked review produced with the
     devops-review skill on a deliberately flawed, plausible platform slice
     (multi-doc Kubernetes manifests plus one Terraform module, the kind of
     input in skills/devops-review/evals/). It shows the report shape and the
     ranking, not a review of code that exists in this repo. The YAML and HCL
     blocks quote the reviewed files and are deliberately non-compliant; they
     carry skip reasons in scripts/examples.json. -->

# Review: `search` platform slice (`platform.yaml`, `module.tf`)

Scope: one multi-doc manifests file (three Deployments, one ClusterPolicy,
one Secret) and one Terraform module (a CI deploy role) for a search slice.
Reviewed against
[`PLAYBOOK_DEVOPS_INFRA.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_DEVOPS_INFRA.md);
`§N` cites its sections. The policy engine (`python3 lints/engine.py`) was
run on both files; every engine report appears as a finding below. No files
were modified.

Verdict: **not shippable in this state.** Finding 1 is credential leakage
already sitting in Git; 2–4 break the isolation baseline the admission set
exists to enforce. The IaC findings (6, 7) are cheap to fix but block the
pipeline per §4.4.

## Must fix

### 1. A plaintext secret is committed to Git — `platform.yaml:62-66` (§3.3, §13)

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: opensearch-creds
  namespace: search
type: Opaque
stringData:
  password: Hunter2!Search
```

`stringData` holds the literal password, and there is no workload consuming
it through `valueFrom`. "Secrets in Git" is the credential-leakage row of §13
(the engine's `no-inline-secrets` rule reports exactly this). Fix: sync the
credential from the cloud secret manager through External Secrets, and treat
the committed value as compromised — rotate it, then find every place it was
pasted.

### 2. A privileged container mounts a host path — `platform.yaml:44-56` (§5.3, §13)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: crawler
  namespace: search
spec:
...
    spec:
      containers:
        - name: crawler
          image: ghcr.io/searchco/crawler:v1.2.0@sha256:0f4c…
          securityContext:
            privileged: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
      volumes:
        - name: host-var
          hostPath: { path: /var/run/secrets }
```

`privileged: true` denies node access guarantees; a `hostPath` into
`/var/run/secrets` reaches the node's projected tokens. §5.3's host-access
row denies both, and §13's escape-and-exfiltration row is the consequence if
any untrusted input reaches this container. Fix: drop `privileged`, and
replace the `hostPath` with a mounted Secret projected from External
Secrets. If the crawler genuinely needs host access, it belongs on the
isolated `sandbox` pool (§10), not in the general pool with a host mount.

### 3. The namespace has workloads and no default-deny NetworkPolicy — `platform.yaml` (§5.3, §13)

Three Deployments run in `search` and the file contains no `NetworkPolicy at
all. Under §5.3 the default-deny policy is generated per namespace and the
allows are reviewed code. Fix:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: search
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
```

then add the reviewed allows (Appendix B's shape: gateway → 8080, data →
5432/6379).

### 4. Mutable, unapproved images — `platform.yaml:13`, `platform.yaml:27` (§5.3)

`search-api` runs `docker.io/searchco/search-api` — tag-only, on a public
registry — and `indexer` runs `:latest`. Both violate the signed-images and
no-mutable-tags rows of §5.3 (engine rules `images-mutable-tag` and
`images-registry-allowlist`). Fix: publish through the approved registry with
tag immutability and pin by digest.

### 5. The admission policy audits but never enforces — `platform.yaml:68-80` (§5.3, §13)

```yaml
spec:
  validationFailureAction: Audit
```

The ClusterPolicy verifies digests but in `Audit` mode. "Admission policies
in audit-only forever" is an anti-pattern row. Fix:
`validationFailureAction: Enforce`, staged staging-first, then prod.

## Should fix

### 6. Unpinned Terraform toolchain and provider — `module.tf:1-8` (§4.2, D2)

```hcl
terraform {
}

provider "aws" {
  region = var.region
}
```

No `required_version`, and `provider "opensearch" {}` declares no version.
Modules and providers are versioned and pinned §4.2; the engine's
`iac-pinned` rule reports both lines. Fix:

```hcl
terraform {
  required_version = "~> 1.9.0"
}

provider "opensearch" {
  version = ">= 2.2.0"
}
```

### 7. The CI role grants wildcards — `module.tf:12-23` (§4.4, Appendix D)

```hcl
Statement = [
  {
    Effect   = "Allow"
    Action   = "*"
    Resource = "*"
  },
]
```

A wildcard IAM grant on the deploy role. Fix: name the verbs the release job
needs (Appendix D: registry read, GitOps repo write, the specific cluster
access) and scope `Resource` to the ARNs. The comment "wired by hand from
the root account" adds the identity finding: CI should assume the role via
OIDC (§3.2), not a hand-maintained trust path.

### 8. Recovery is unverifiable from these files (§6.1, §9.2)

No backup configuration, PITR window, or drill evidence accompanies the
slice. That may live in the data module — but the slice's DR tier and last
drill date are exactly what a review needs before production traffic. If the
drill evidence does not exist, this is a §13 "untested backups" finding.

## Consider

### 9. `search-api` has no resources and no security context (§5.3)

The engine's `resources-requests-limits` and `pod-security-restricted` rules
report the `search-api` container: no requests/limits, no
`runAsNonRoot`, no container-level restricted fields. The `indexer`
container shows the fix in the same file (see below).

## What the platform already does well

- `indexer` carries explicit `requests`/`limits` with
  `allowPrivilegeEscalation: false` and `readOnlyRootFilesystem: true` —
  the restricted shape §5.3 asks for, one copy-paste away from `search-api`.
- `crawler`'s image is digest-pinned, which is the right reference even
  while its security context is wrong.
- The ClusterPolicy exists at all, with `verifyImages` and
  `verifyDigest: true` — the enforcement flip (finding 5) completes it
  rather than starting it.
