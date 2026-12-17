# SRE Agent Sandbox OCI image (pinned SRE/GitOps toolchain, non-root agent user).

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

# Base system, git/git-lfs, networking diagnostics, Python runtime, and non-root agent account.
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends \
      bash bind9-dnsutils ca-certificates coreutils curl fd-find file git \
      git-lfs iproute2 iputils-ping jq less nano openssh-client procps \
      python3 python3-venv ripgrep xz-utils \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/* \
 && ln -sf /usr/bin/fdfind /usr/local/bin/fd \
 && git lfs install --system --skip-repo \
 && groupadd -g 1000 agent \
 && useradd -u 1000 -g 1000 -m -d /home/agent -s /bin/bash agent \
 && mkdir -p /home/agent/.ssh /home/agent/.kube /workspace /etc/sre-skills \
 && chmod 700 /home/agent/.ssh /home/agent/.kube \
 && chown -R agent:agent /home/agent /workspace

# Pinned Kubernetes, GitOps, and IaC CLI toolchain (amd64).
RUN set -eu; cd /tmp; \
    curl -fsSL --retry 3 -o /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl"; \
    curl -fsSL --retry 3 "https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2Fv${KUSTOMIZE_VERSION}/kustomize_v${KUSTOMIZE_VERSION}_linux_amd64.tar.gz" | tar -xz -C /usr/local/bin kustomize; \
    curl -fsSL --retry 3 "https://get.helm.sh/helm-v${HELM_VERSION}-linux-amd64.tar.gz" | tar -xz --strip-components=1 -C /usr/local/bin linux-amd64/helm; \
    curl -fsSL --retry 3 "https://github.com/yannh/kubeconform/releases/download/v${KUBECONFORM_VERSION}/kubeconform-linux-amd64.tar.gz" | tar -xz -C /usr/local/bin kubeconform; \
    curl -fsSL --retry 3 -o /usr/local/bin/yq "https://github.com/mikefarah/yq/releases/download/v${YQ_VERSION}/yq_linux_amd64"; \
    curl -fsSL --retry 3 "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz" | tar -xz --strip-components=1 -C /usr/local/bin; \
    curl -fsSL --retry 3 "https://github.com/opentofu/opentofu/releases/download/v${TOFU_VERSION}/tofu_${TOFU_VERSION}_linux_amd64.tar.gz" | tar -xz -C /usr/local/bin tofu; \
    curl -fsSL --retry 3 "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" | tar -xz -C /usr/local/bin gitleaks; \
    chmod 0755 /usr/local/bin/kubectl /usr/local/bin/kustomize /usr/local/bin/helm \
      /usr/local/bin/kubeconform /usr/local/bin/yq /usr/local/bin/uv /usr/local/bin/uvx \
      /usr/local/bin/tofu /usr/local/bin/gitleaks

# Lightweight YAML linter in an isolated root-owned venv.
RUN uv venv /opt/lint-venv \
 && uv pip install --python /opt/lint-venv/bin/python --no-cache yamllint \
 && ln -sf /opt/lint-venv/bin/yamllint /usr/local/bin/yamllint

COPY verify-tools.sh /usr/local/bin/verify-tools
RUN chmod 0755 /usr/local/bin/verify-tools \
 && git config --system init.defaultBranch main \
 && git config --system pull.rebase false \
 && git config --system core.editor nano \
 && su -s /bin/bash agent -c /usr/local/bin/verify-tools

USER agent
WORKDIR /workspace
CMD ["/bin/bash"]
