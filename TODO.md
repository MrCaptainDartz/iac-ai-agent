# Roadmap — IAC AI SRE Agent Host (v2)

## Done (v2 KVM MicroVM Hosting Foundation)

- [x] **OpenTofu (`iac/`)**: Ubuntu 26.04 Cloud-Init, `cpu_type = "host"` (`/dev/kvm`), `vga_type = "virtio"`, `virtio-scsi-single`, single OS/runtime disk.
- [x] **Lean Host Hardening & PQC / ECDSA P-384**: ECDSA P-384 SSH host key only, OpenSSH PQC KEX defaults, UFW + `xt_recent`, sysctl, AppArmor, persistent bounded `journald` (`500M`).
- [x] **Unix Account Separation**: `infer-gateway`, `k8s-broker`, `git-broker`, `webhook-bridge`, `sre`.
- [x] **Inference Gateway**: LiteLLM `1.115.1` with `allowed_routes`, optional Ollama `/api/web_search` pass-through, `ollama_chat/` -> `openai/` `/v1` rewrite, SHA256-verified `uv` `0.13.17`.
- [x] **Kubernetes RO Broker**: SHA256-verified `kubectl` `v1.38.0`, `--accept-hosts`, `--reject-methods`, `--reject-paths`, explicit read-only ClusterRole.
- [x] **Multi-forge Git Broker**: Forgejo + GitHub, ECDSA P-384 + PQC SSH, Ansible-rendered per-repo forced-command keys (zero `sudoers` for `sre`), `$MSB_*` LFS placeholder.
- [x] **Microsandbox (`msb` `0.8.7`) + Pinned `sre/workspace:1` OCI Image**: persistent non-root (`agent`) KVM microVM managed by `sre-sandbox.service` (proper cgroup ownership, host THP), `--net-default-egress deny`, `--tls-intercept`, host-side `--secret` substitution, `/etc/sre-skills:ro`, explicit `sre-image-build always` rebuilds.
- [x] **SRE Extensions**: `webhook_bridge` (Alertmanager LAN -> microVM loopback with CIDR + auto-generated mandatory Bearer auth + alert filter), `audit.yml` (host + live in-guest probes).

## Next Steps

- [ ] **Agent Harness Phase**: install and configure Hermes Agent (`HERMES_HOME=/workspace/.hermes`, `cron`, `webhook` on `127.0.0.1:8091`) inside the non-root microVM + runbooks under `/etc/sre/skills/` + host-side Telegram relay pinned to bot token & `chat_id` (keeping the Telegram token off the microVM).
- [ ] **Cluster Side**: deploy read-only Traefik `loki-ro` `IngressRoute` (`Method('GET')`), wire the Alertmanager webhook receiver, and add PR CI checks (`kustomize`, `kubeconform`, `gitleaks`).
