# IAC AI SRE Agent Host

OpenTofu + Ansible to provision a hardened **Proxmox VE** VM hosting an autonomous **AI SRE / GitOps Agent** inside a persistent **KVM microVM (`microsandbox`)**.

- **Propose, never apply.** The agent inspects the Kubernetes cluster read-only and proposes changes via Git branches and pull requests reviewed by a human.
- **Zero credentials inside the microVM.** Kubernetes kubeconfig, forge SSH keys, API tokens, and LLM provider keys stay on the host in isolated Unix accounts and are brokered or substituted outside the guest kernel.
- **Hardware KVM isolation.** The agent and its pinned SRE/GitOps toolchain run inside a dedicated Linux kernel with default-deny egress, TLS host allowlisting, and a read-only runbooks mount (`/etc/sre-skills:ro`).
- **Harness-agnostic.** Provides the isolated runtime, brokers, and optional Alertmanager ingress bridge so any long-running agent harness (e.g. Hermes Agent) can be installed inside without coupling the host layer.

---

## Architecture

Each host boundary runs under a dedicated Linux account so no single component holds every credential:

```text
Alertmanager (LAN) ──▶ webhook-bridge (CIDR + Bearer auth) ──────────────────────┐
                                                                                 ▼
Proxmox VE VM (Ubuntu 26.04, /dev/kvm, XFS reflink disk, ECDSA P-384 + PQC SSH)
├── infer-gateway   Loopback LiteLLM proxy (holds LLM provider keys, route-restricted)
├── k8s-broker      Loopback read-only kubectl proxy (holds cluster ServiceAccount)
├── git-broker      Loopback multi-forge SSH relay (holds forge bot keys, 1 key/repo)
├── alloy (opt.)    Ships host journald logs to Loki
└── sre             Persistent KVM microVM managed by systemd (default-deny egress)
                    ├── Loopback brokers: LLM gateway, K8s RO, Git SSH
                    ├── Host-substituted HTTPS tokens: Forge API/LFS, Grafana Viewer
                    └── Direct allowlisted HTTPS: Prometheus, Loki RO, docs / Telegram
```

---

## Quickstart

### 1. Prerequisites

- Proxmox VE host with API token and a datastore supporting `snippets`.
- **OpenTofu** (`tofu`), **Ansible**, and required collections:
  ```bash
  ansible-galaxy collection install -r ansible/requirements.yml
  ```
- Read-only cluster kubeconfig built from [`k8s-broker-rbac.yaml`](ansible/roles/k8s_broker/files/k8s-broker-rbac.yaml).
- Dedicated non-admin bot account on your Git forge with protected `main` branch, tags, and workflow paths.

### 2. Configure

```bash
cp iac/terraform.tfvars.example iac/terraform.tfvars
cp ansible/inventory/inventory.yml.example ansible/inventory/inventory.yml
cp ansible/group_vars/all.yml.example ansible/group_vars/all.yml
```

Place your local credentials (gitignored) under `ansible/files/`:
- `ansible/files/k8s-broker.kubeconfig`
- `ansible/files/git-broker.token` (and/or `github.token`)
- `ansible/files/grafana.token` (Grafana Viewer Service Account)
- `ansible/files/internal-ca.pem` (optional internal root CA)

### 3. Deploy & Audit

```bash
cd iac && tofu init && tofu apply
cd ../ansible
ansible-playbook -i inventory/inventory.yml playbook.yml
ansible-playbook -i inventory/inventory.yml audit.yml
```

On the first run, missing ECDSA P-384 forge SSH keys are generated under `ansible/output/` and the playbook pauses so you can register their `.pub` files on your forge, then re-run `playbook.yml`. If `webhook_bridge_enabled: true`, its Bearer token is auto-generated at `ansible/output/webhook-bridge.token`.

### 4. Access the MicroVM

```bash
# Open an interactive shell inside the microVM
ssh -t ubuntu@<vm-ip> sudo -u sre -H sre-sandbox shell

# Check systemd service and microVM status
ssh ubuntu@<vm-ip> 'sudo systemctl status sre-sandbox --no-pager && sudo -u sre -H sre-sandbox status'

# Explicitly rebuild the workspace OCI image and restart the microVM
ssh ubuntu@<vm-ip> 'sudo /usr/local/sbin/sre-image-build always && sudo systemctl restart sre-sandbox'
```
