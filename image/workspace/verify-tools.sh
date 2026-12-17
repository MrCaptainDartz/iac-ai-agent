#!/bin/bash
# Smoke-checks every required SRE / GitOps tool installed in the sandbox image.
set -euo pipefail

check() {
  local name="$1"; shift
  local out
  out="$("$@" 2>&1)" || { echo "verify-tools: FAILED: $name" >&2; exit 1; }
  printf '%-12s %s\n' "$name" "${out%%$'\n'*}"
}

check kubectl     kubectl version --client
check kustomize   kustomize version
check helm        helm version --short
check kubeconform kubeconform -v
check yq          yq --version
check jq          jq --version
check git         git --version
check git-lfs     git-lfs version
check ssh         ssh -V
check curl        curl --version
check python3     python3 --version
check uv          uv --version
check tofu        tofu version
check gitleaks    gitleaks version
check yamllint    yamllint --version
check rg          rg --version
check fd          fd --version
