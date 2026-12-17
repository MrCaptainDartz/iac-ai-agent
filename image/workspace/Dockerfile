# SRE Agent Sandbox OCI image (pinned, checksum-verified SRE/GitOps toolchain).

ARG BASE=debian:trixie-slim
FROM ${BASE}

ENV DEBIAN_FRONTEND=noninteractive

ARG KUBECTL_VERSION=v1.38.0
ARG KUSTOMIZE_VERSION=5.8.3
ARG HELM_VERSION=4.3.3
ARG KUBECONFORM_VERSION=0.8.0
ARG YQ_VERSION=4.55.1
ARG UV_VERSION=0.13.17
ARG TOFU_VERSION=1.13.12
ARG GITLEAKS_VERSION=8.30.1

# Base system, git/git-lfs, networking diagnostics, and Python runtime.
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends \
      bash bind9-dnsutils ca-certificates coreutils curl fd-find file git \
      git-lfs iproute2 iputils-ping jq less nano openssh-client procps \
      python3 python3-venv ripgrep xz-utils \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/* \
 && ln -sf /usr/bin/fdfind /usr/local/bin/fd \
 && git lfs install --system --skip-repo \
 && mkdir -p /root/.ssh /root/.kube /workspace /etc/sre-skills \
 && chmod 700 /root/.ssh /root/.kube

# Pinned, checksum-verified Kubernetes, GitOps, and IaC toolchain (amd64).
RUN set -eu; cd /tmp; \
    fetch_gh() { \
      repo="$1"; tag="$2"; asset="$3"; sums="$4"; out="$5"; \
      base="https://github.com/${repo}/releases/download/${tag}"; \
      sha="$(curl -fsSL --retry 3 "${base}/${sums}" | grep -E "([[:space:]]+(\./)?${asset}\$)" | head -n1 | awk '{print $1}')"; \
      [ -n "$sha" ] || { echo "missing checksum for ${repo} ${asset}" >&2; exit 1; }; \
      curl -fsSL --retry 3 -o "$out" "${base}/${asset}"; \
      echo "${sha}  ${out}" | sha256sum -c --quiet -; \
    }; \
    # kubectl
    ksha="$(curl -fsSL --retry 3 "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl.sha256")"; \
    curl -fsSL --retry 3 -o /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl"; \
    echo "${ksha}  /usr/local/bin/kubectl" | sha256sum -c --quiet -; \
    # kustomize
    fetch_gh "kubernetes-sigs/kustomize" "kustomize%2Fv${KUSTOMIZE_VERSION}" \
      "kustomize_v${KUSTOMIZE_VERSION}_linux_amd64.tar.gz" "checksums.txt" kustomize.tar.gz; \
    tar -xzf kustomize.tar.gz -C /usr/local/bin kustomize; \
    # helm
    hasset="helm-v${HELM_VERSION}-linux-amd64.tar.gz"; \
    hsha="$(curl -fsSL --retry 3 "https://get.helm.sh/${hasset}.sha256sum" | awk '{print $1}')"; \
    curl -fsSL --retry 3 -o helm.tar.gz "https://get.helm.sh/${hasset}"; \
    echo "${hsha}  helm.tar.gz" | sha256sum -c --quiet -; \
    tar -xzf helm.tar.gz --strip-components=1 -C /usr/local/bin linux-amd64/helm; \
    # kubeconform
    fetch_gh "yannh/kubeconform" "v${KUBECONFORM_VERSION}" \
      "kubeconform-linux-amd64.tar.gz" "CHECKSUMS" kubeconform.tar.gz; \
    tar -xzf kubeconform.tar.gz -C /usr/local/bin kubeconform; \
    # yq
    yq_base="https://github.com/mikefarah/yq/releases/download/v${YQ_VERSION}"; \
    yq_col="$(curl -fsSL --retry 3 "${yq_base}/checksums_hashes_order" | awk '$0 == "SHA-256" { print NR + 1; exit }')"; \
    [ -n "$yq_col" ] || { echo "missing SHA-256 entry in yq checksums_hashes_order" >&2; exit 1; }; \
    yq_sha="$(curl -fsSL --retry 3 "${yq_base}/checksums" | awk -v c="$yq_col" '$1 == "yq_linux_amd64" { print $c; exit }')"; \
    [ -n "$yq_sha" ] || { echo "missing sha256 checksum for yq" >&2; exit 1; }; \
    curl -fsSL --retry 3 -o /usr/local/bin/yq "${yq_base}/yq_linux_amd64"; \
    echo "${yq_sha}  /usr/local/bin/yq" | sha256sum -c --quiet -; \
    # uv
    uv_base="https://github.com/astral-sh/uv/releases/download/${UV_VERSION}"; \
    uv_sha="$(curl -fsSL --retry 3 "${uv_base}/uv-x86_64-unknown-linux-gnu.tar.gz.sha256" | awk '{print $1}')"; \
    curl -fsSL --retry 3 -o uv.tar.gz "${uv_base}/uv-x86_64-unknown-linux-gnu.tar.gz"; \
    echo "${uv_sha}  uv.tar.gz" | sha256sum -c --quiet -; \
    tar -xzf uv.tar.gz --strip-components=1 -C /usr/local/bin; \
    # OpenTofu & gitleaks
    fetch_gh "opentofu/opentofu" "v${TOFU_VERSION}" \
      "tofu_${TOFU_VERSION}_linux_amd64.tar.gz" "tofu_${TOFU_VERSION}_SHA256SUMS" tofu.tar.gz; \
    tar -xzf tofu.tar.gz -C /usr/local/bin tofu; \
    fetch_gh "gitleaks/gitleaks" "v${GITLEAKS_VERSION}" \
      "gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" "gitleaks_${GITLEAKS_VERSION}_checksums.txt" gitleaks.tar.gz; \
    tar -xzf gitleaks.tar.gz -C /usr/local/bin gitleaks; \
    chmod 0755 /usr/local/bin/kubectl /usr/local/bin/kustomize /usr/local/bin/helm \
      /usr/local/bin/kubeconform /usr/local/bin/yq /usr/local/bin/uv /usr/local/bin/uvx \
      /usr/local/bin/tofu /usr/local/bin/gitleaks; \
    rm -f kustomize.tar.gz helm.tar.gz kubeconform.tar.gz uv.tar.gz tofu.tar.gz gitleaks.tar.gz

# Lightweight YAML linter in an isolated venv.
RUN uv venv /opt/lint-venv \
 && uv pip install --python /opt/lint-venv/bin/python --no-cache yamllint \
 && ln -sf /opt/lint-venv/bin/yamllint /usr/local/bin/yamllint

COPY verify-tools.sh /usr/local/bin/verify-tools
RUN chmod 0755 /usr/local/bin/verify-tools \
 && git config --system init.defaultBranch main \
 && git config --system pull.rebase false \
 && git config --system core.editor nano \
 && /usr/local/bin/verify-tools

WORKDIR /workspace
CMD ["/bin/bash"]
