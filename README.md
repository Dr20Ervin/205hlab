<div align="center">

# 205hlab

**Production Homelab Infrastructure & Engineering Portfolio**

[![CI: Validate Compose](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-compose.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-compose.yml)
[![CI: Validate Dashboards](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml)
[![CI: Validate Alerts](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-alerts.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-alerts.yml)
[![Security: Gitleaks](https://github.com/Dr20Ervin/205hlab/actions/workflows/security-gitleaks.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/security-gitleaks.yml)
[![Docs: Link Checker](https://github.com/Dr20Ervin/205hlab/actions/workflows/link-checker.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/link-checker.yml)

<br/>

[![Release](https://img.shields.io/badge/Release-2026--12--09-0d1117?style=for-the-badge&labelColor=238636&color=238636)](https://github.com/Dr20Ervin/205hlab/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-0d1117?style=for-the-badge&labelColor=1f6feb&color=1f6feb)](LICENSE)
[![Host OS](https://img.shields.io/badge/Ubuntu%20Server%20LTS-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://ubuntu.com)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose%20v2-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Traefik v3](https://img.shields.io/badge/Traefik%20v3-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://traefik.io)
[![Authentik SSO](https://img.shields.io/badge/Authentik%20SSO-fd4b2d?style=for-the-badge)](https://goauthentik.io)
[![Cloudflare](https://img.shields.io/badge/Cloudflare%20Proxy-F38020?style=for-the-badge&logo=cloudflare&logoColor=white)](https://www.cloudflare.com)
[![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL%2018-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Grafana](https://img.shields.io/badge/Grafana%2013-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com)
[![Mimir](https://img.shields.io/badge/Grafana%20Mimir-3.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](compose/mimir/README.md)
[![Tempo](https://img.shields.io/badge/Grafana%20Tempo-3.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](compose/tempo/README.md)

<br/>

**[🖥️ Hardware](#-physical-infrastructure) · [🏗️ Architecture](#-system-architecture) · [📜 ADRs](docs/adr/README.md) · [🚨 Runbooks](docs/runbooks/README.md) · [📦 Services & DNS](#-services-routing--dns) · [🔒 Security](#-security-posture) · [🚀 Operations & Backups](#-operations-cicd--backups) · [👤 Author](#-author)**

<br/>

> *Snapshot Release `2026-12-09` — Production architecture baseline, running 24/7 at home.*

</div>

---

> [!NOTE]
> **On AI-Assisted Documentation**
> All code, configurations, and infrastructure design in this repository were **written and engineered by me**. AI tooling was used exclusively for repetitive, non-creative tasks — such as standardizing formatting across compose files, cross-checking for missing environment variables, and drafting documentation from my own notes and descriptions. Every architectural decision, service selection, security design, and line of configuration reflects my own work and understanding. This README and accompanying docs were written with AI assistance to accelerate documentation — the production infrastructure itself was not.

---

## 📌 About This Repository

This repository is both my **live home production environment** and my **systems engineering portfolio**. Everything documented here runs 24/7 in my apartment—handling DNS, identity management, document archival, task tracking, network monitoring, and media automation for my household.

Because my household relies on these services daily, I treat the setup like a real production environment rather than a sandbox. Changes go through GitHub Actions syntax and variable linting, deployments sync via GitOps, databases are backed up and automatically restore-tested every night, and major design trade-offs are recorded in [Architecture Decision Records (`docs/adr/`)](docs/adr/README.md) paired with [Operational Runbooks (`docs/runbooks/`)](docs/runbooks/README.md).

---

## 🖥️ Physical Infrastructure

### Primary Server — Fujitsu ESPRIMO P710

| Component | Specification |
| :--- | :--- |
| **System** | Fujitsu ESPRIMO P710 Tower · Ubuntu Server LTS |
| **CPU & RAM** | Intel Core i7-3770 (4C/8T, 3.2–3.6 GHz) · 32 GB DDR3 |
| **iGPU** | Intel HD Graphics 4000 (`/dev/dri` passed to Jellyfin for VAAPI transcoding) |
| **OS & App SSDs** | 240 GB Kingston A400 (OS) + 480 GB ADATA SU630 (`/srv` Docker volumes & app data) |
| **ZFS Pool (`BinPool`)** | 2× 4 TB Hitachi Enterprise HDDs (OpenZFS mirror — backups, documents & bulk media) |
| **Network** | TP-Link TG-3468 Gigabit PCIe NIC |

### HAOS / Smart Home + Auxiliary DNS — ASUS X540SA

| Component | Specification |
| :--- | :--- |
| **System** | Repurposed ASUS X540SA Laptop · Home Assistant OS (HAOS) |
| **CPU, RAM & Storage** | Intel Celeron N3060 (2C/2T) · 4 GB DDR3 · 240 GB Kingston A400 SSD |
| **USB Peripherals** | SONOFF Zigbee 3.0 Dongle Plus · APC Back-UPS XS 950U (NUT server) |
| **Role** | Smart home automation, UPS power telemetry, **Auxiliary Technitium DNS** (`technitium-aux`), and **Auxiliary Uptime Kuma** (`uptime-kuma-aux`) |
| **Remote Access** | Isolated **Cloudflare Tunnel** (HAOS add-on) strictly for the Home Assistant Web UI & `uptime-kuma-aux` — fully independent of Traefik/Authentik on the primary server |

### Network Gear & Edge

| Component | Role |
| :--- | :--- |
| **Xiaomi Redmi Router AX6S** | Flashed with custom-compiled **OpenWrt** — VLAN isolation, firewall zones, hardware NAT, Cloudflare CIDR port-forwarding |
| **TP-Link 5-Port GbE Switch** | Wired gigabit LAN switching |
| **Cloudflare** | Edge reverse proxy, WAF, DDoS mitigation, and DNS-01 ACME certificate validation for the primary server, plus an isolated **Cloudflare Tunnel** strictly for HAOS web access |

### Why This Hardware?

- **Apartment-Friendly Repurposed E-Waste:** Running a loud, power-hungry rack server in an apartment makes no sense financially or acoustically. Both the Fujitsu tower and ASUS laptop were rescued from discarded hardware. The i7-3770 has a low idle power draw, stays quiet, and its built-in QuickSync iGPU handles video transcoding without needing a discrete GPU.
- **Fault Isolation (Two-Node Split):** I used to run Home Assistant inside a VM on my main server, which meant every host reboot or maintenance window took down the smart lights and Zigbee network. Moving HAOS and the secondary DNS server onto the dedicated ASUS laptop (which also has its own built-in battery alongside the APC UPS) keeps smart home automation and LAN DNS resolution online even if the main Ubuntu server is powered off.
- **Production vs. Lab Separation:** This hardware strictly runs stable household services. Whenever I test new tooling—like multi-node K3s clusters, HashiCorp Vault, or Proxmox SDN setups—I spin them up in isolated VMs on separate test hardware so I don't break production.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph WAN["🌐 Public Internet & Cloudflare Edge"]
        RemoteUser["Remote Clients"]
        CF["Cloudflare Proxy\n• CDN / WAF / DDoS Protection\n• DNS-01 ACME TLS\n• Trusted Proxy Headers"]
        RemoteUser --> CF
    end

    subgraph Network["🛡️ Perimeter — OpenWrt Router"]
        OWrt["Xiaomi AX6S — OpenWrt\n• VLAN Isolation\n• iptables: Cloudflare CIDRs only\n• Port Forward 80/443 → Server"]
        Switch["TP-Link Gigabit Switch"]
        CF -->|443 / 80| OWrt
        OWrt --> Switch
    end

    subgraph HAOS["🏠 ASUS X540SA — Home Assistant OS"]
        HA["Home Assistant OS\n• Zigbee (SONOFF Dongle)\n• NUT Server (apc-950va)\n• Uptime Kuma AUX + Isolated CF Tunnel"]
        AuxDNS["Technitium DNS — AUX\n• Zone Replica via Catalog\n• DNS Redundancy"]
        Switch -.->|LAN| HA
        Switch -.->|LAN| AuxDNS
    end

    subgraph Server["🖥️ Fujitsu ESPRIMO P710 — Ubuntu Server LTS"]
        subgraph Ingress["Ingress, Identity & DNS"]
            Traefik["Traefik v3\n• TLS Termination (ACME / CF)\n• ForwardAuth Middleware\n• HTTP→HTTPS Redirect"]
            Authentik["Authentik SSO\n• Gates all WAN routes\n• OIDC / OAuth2 / ForwardAuth\n• Group RBAC"]
            DNS["Technitium DNS — PRIMARY\n• Split-Horizon DNS (8 Zones)\n• DNSSEC on dns.205hlab.com"]
        end

        subgraph Data["Data Tier"]
            PG[("PostgreSQL 18\n--data-checksums\n10 Isolated App DBs")]
            TSB[("TimescaleDB pg18\nTracearr TSDB")]
            VLK[("Valkey 9\nIn-Memory Queues")]
        end

        subgraph InternalApps["🔒 Internal Only — *.internal.205hlab.com"]
            IntGroup["Adminer · Databasus · Dockhand · Vaultwarden\nRustFS Console · Alloy UI · Technitium UI · Traefik Manager\nPeaNUT · ChangeDetection · OpenSpeedTest · MyIP"]
        end

        subgraph PublicApps["🌍 Public Static — me.205hlab.com"]
            PublicGroup["whoami (Nginx 101:101 · Read-Only · ADR-008)"]
        end

        subgraph ExternalApps["🌐 Productivity & Monitoring — *.205hlab.com"]
            ExtGroup["Paperless-ngx · Mealie · FreshRSS\nReactive Resume · Vikunja · SearXNG\nGrafana 13 · Speedtest Tracker · Web Tools"]
        end

        subgraph Media["🎬 Media Stack — *.205hlab.com"]
            MediaGroup["Jellyfin · Kavita · Seerr · Tracearr\nSonarr · Radarr · Lidarr · Chaptarr\nBazarr · Prowlarr · Profilarr · qui · MeTube"]
        end
    end

    Switch -->|LAN ingress| Traefik
    Traefik <-->|ForwardAuth| Authentik
    Authentik -->|Protected| ExternalApps
    Authentik -->|Protected| Media
    Traefik -->|Public| PublicApps
    Traefik --> InternalApps
    Traefik --> DNS
    ExternalApps --> PG & VLK
    Media --> PG & TSB
    DNS -.->|Catalog replication| AuxDNS
    CF -.->|Isolated CF Tunnel · HAOS Web UI| HA
```

### 📜 Architecture Decision Records (ADRs) & Runbooks

Key architectural trade-offs and the alternatives I rejected are documented in [`docs/adr/`](docs/adr/README.md), each paired with a recovery procedure in [`docs/runbooks/`](docs/runbooks/README.md):

| ADR | Decision | Why I Built It This Way | Operational Runbook |
| :--- | :--- | :--- | :--- |
| **[ADR-001](docs/adr/ADR-001-centralized-postgresql-18.md)** | Centralized PostgreSQL 18 (`--data-checksums`) | Running 1 shared Postgres container instead of 9 separate DB instances saves ~2.5 GB of idle RAM on a 32 GB host and simplifies nightly backups. | [**`disaster-recovery.md`**](docs/runbooks/disaster-recovery.md) |
| **[ADR-002](docs/adr/ADR-002-authentik-unified-iam.md)** | Unified Authentik SSO & ForwardAuth | Puts a single login and RBAC layer in front of all 35 services (native OIDC where supported, Traefik ForwardAuth everywhere else). | [**`iam-and-ingress-recovery.md`**](docs/runbooks/iam-and-ingress-recovery.md) |
| **[ADR-003](docs/adr/ADR-003-split-horizon-technitium-dns.md)** | Split-Horizon Technitium DNS + Catalog HA | Keeps admin UIs (`*.internal.205hlab.com`) completely off public DNS while automatically syncing zones to the HAOS backup node. | [**`dns-failover-and-sync.md`**](docs/runbooks/dns-failover-and-sync.md) |
| **[ADR-004](docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)** | Dockhand GitOps & Runtime Secrets | Syncs compose stacks from GitHub and injects secrets from an encrypted DB at container startup so plaintext `.env` files never sit on disk. | [**`stack-upgrade-and-rollback.md`**](docs/runbooks/stack-upgrade-and-rollback.md) |
| **[ADR-005](docs/adr/ADR-005-decouple-smart-home-haos-appliance.md)** | Decoupled HAOS Appliance (ASUS X540SA) | Isolates Zigbee, UPS monitoring (NUT), and backup DNS onto low-power battery-backed hardware so server maintenance doesn't impact the house. | [**`power-outage-and-storage-health.md`**](docs/runbooks/power-outage-and-storage-health.md) |
| **[ADR-006](docs/adr/ADR-006-dual-instance-uptime-kuma-monitoring.md)** | Dual-Instance Uptime Kuma + MariaDB | Pairs primary Uptime Kuma v2 (MariaDB 11.6) with a decoupled HAOS watchdog on the ASUS X540SA for out-of-band outage alerts and a slug-restricted public status page. | [**`power-outage-and-storage-health.md`**](docs/runbooks/power-outage-and-storage-health.md) |
| **[ADR-007](docs/adr/ADR-007-replace-flaresolverr-with-byparr.md)** | Replace FlareSolverr with Byparr (Camoufox) | Swaps Chromium/Selenium FlareSolverr for stateless Camoufox-based Byparr (`http://byparr:8191`) to restore reliable Cloudflare Turnstile bypass for Prowlarr indexers. | [**`stack-upgrade-and-rollback.md`**](docs/runbooks/stack-upgrade-and-rollback.md) |
| **[ADR-008](docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md)** | Self-Hosted Public Portfolio (`whoami`) | Hosts the zero-app-JS portfolio (`me.205hlab.com`) in a read-only `101:101` Nginx container with Traefik HSTS/rate-limiting as a bounded exception to ADR-002. | [**`iam-and-ingress-recovery.md`**](docs/runbooks/iam-and-ingress-recovery.md) |
| **[ADR-009](docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md)** | Centralized RustFS S3 Object Storage | Deploys RustFS (SNSD on `BinPool/rustfs`) with isolated `s3_network`, LAN-only OIDC console, SigV4 S3 API, and native Prometheus OTLP metrics for Databasus & Dockhand backups. | [**`disaster-recovery.md`**](docs/runbooks/disaster-recovery.md) · [**`zfs-pool-recovery.md`**](docs/runbooks/zfs-pool-recovery.md) |
| **[ADR-010](docs/adr/ADR-010-centralized-loki-alloy-logging.md)** | Lean, Silent Centralized Logging (Loki + Alloy) | Deploys local-SSD Loki 3.7 (RAM `tmpfs` WAL, 14-day compactor) + opt-in Alloy (`loki.enable=true`, Traefik JSON, curated `journald`) keeping `BinPool` HDDs silent. | [**`power-outage-and-storage-health.md`**](docs/runbooks/power-outage-and-storage-health.md) |
| **[ADR-011](docs/adr/ADR-011-long-term-mimir-s3-metrics.md)** | Long-Term Mimir S3 Metrics (Full LGTM) | Replaces local-SSD Prometheus with monolithic Mimir 3.2 backed by RustFS S3 (`mimir-blocks`, `365d`, 6h compactor) and unifies 20 metric scrapes into Grafana Alloy. | [**`disaster-recovery.md`**](docs/runbooks/disaster-recovery.md) |
| **[ADR-012](docs/adr/ADR-012-lightweight-tempo-otel-tracing.md)** | Lightweight Tempo & OTel Tracing (Full LGTM) | Deploys zero-Kafka monolithic Tempo 3.1 on local SSD (`7d`) fed by Alloy tail-sampling (`100%` error/`>500ms`, `10%` OK) from Traefik v3.8.0 & Authentik 2026.11 for end-to-end distributed waterfalls & clickable Logs ↔ Traces correlation. | [**`power-outage-and-storage-health.md`**](docs/runbooks/power-outage-and-storage-health.md) |
| **[ADR-013](docs/adr/ADR-013-defer-continuous-profiling-pyroscope.md)** | Defer Continuous Profiling (Grafana Pyroscope) | Intentionally caps production observability at full LGTM (`Loki + Grafana + Tempo + Mimir + Alloy`), avoiding eBPF host privilege expansion (`CAP_BPF`/`pid: host`) and compaction overhead for third-party containers. | *— (Non-deployment boundary)* |

---

## 📦 Services, Routing & DNS

### 🧭 Technitium DNS — Dual-Instance Architecture

Services are split into two routing tiers enforced by **Technitium DNS** and **Traefik v3**:

| Subdomain Pattern | Scope | Access Policy |
| :--- | :--- | :--- |
| `*.205hlab.com` | **WAN + LAN** | Routed through Cloudflare Proxy and gated by **Authentik** (native OIDC or Traefik `ForwardAuth` middleware). |
| `*.internal.205hlab.com` | **LAN Only** | Authoritative only inside the local `internal.205hlab.com` Technitium zone. These records do not exist in public Cloudflare DNS. |

To prevent LAN DNS outages when rebooting the primary Ubuntu server, **Technitium DNS** runs in an active/secondary pair. The primary instance on Ubuntu Server is authoritative for 8 zones (`205hlab.com` forwarder, `internal`, `dns` with DNSSEC, `lan`, `mngt`, reverse PTR zones for LAN and `MNGT_VLAN`, and `cluster-catalog.dns.205hlab.com`). Any zone update automatically replicates to the auxiliary Technitium instance on the HAOS appliance via RFC Catalog Zones, with `1.1.1.1` and `9.9.9.9` as upstream resolvers and network-wide ad/malware blocklists.

---

### Service Catalog (34 Compose Stacks)

> Full stack configurations, environment templates, and per-service documentation live in **[`compose/`](compose/README.md)**.

#### 🔀 Ingress, Identity, Data & Management

| Stack | Services & Role | Route | Auth / Access |
| :--- | :--- | :--- | :--- |
| [`traefik`](compose/traefik/) | **Traefik v3.8** — Reverse proxy, Cloudflare DNS-01 ACME TLS, ForwardAuth chaining, Prometheus metrics (`:9090`), OTLP tracing (`→ Alloy`). | — | Edge Ingress |
| [`traefik-manager`](compose/traefik-manager/) | **Traefik Manager 1.16** — LAN-only Traefik web UI, route map, dynamic YAML editor, and JSON access log analytics. | `traefik.internal.205hlab.com` | LAN + OIDC |
| [`crowdsec`](compose/crowdsec/) | **CrowdSec v1.7.8** — Behavioral IPS tailing Traefik JSON logs, PostgreSQL 18 (`pgx`), Traefik stream bouncer (`v1.8.2`), Prometheus metrics (`:6060`). | Internal LAPI (`:8080`) | Internal IPS / Bouncer |
| [`authentik`](compose/authentik/) | **Authentik 2026.11** — Central IdP providing OIDC, OAuth2, Traefik ForwardAuth outpost, group RBAC, and local-only OTLP tracing (`→ Alloy`). | `authentik.205hlab.com` | IdP Root |
| [`technitium`](compose/technitium/) | **Technitium DNS 15.6** — Primary split-horizon resolver, DNSSEC, Catalog sync to HAOS `technitium-aux`. | `technitium.internal.205hlab.com` | LAN-only (`:5380` mngt) |
| [`postgres`](compose/postgres/) | **PostgreSQL 18.3** (`--data-checksums`, per-app DBs provisioned via `db-init.sql`) + **Adminer** web UI. | `adminer.internal.205hlab.com` | LAN-only |
| [`databasus`](compose/databasus/) | **Databasus** + **`databasus-verifier`** — Nightly `pg_dump` backups with automated test restores into ephemeral PG18 containers. | `databasus.internal.205hlab.com` | LAN + ForwardAuth |
| [`rustfs`](compose/rustfs/) | **RustFS 1.0.5** — Centralized S3-compatible object storage (SNSD on OpenZFS `BinPool/rustfs`) for Databasus, Dockhand Restic, and future app backups. | `s3-console.internal.205hlab.com`<br>`s3.internal.205hlab.com` | LAN + OIDC<br>LAN + SigV4 |
| [`vaultwarden`](compose/vaultwarden/) | **Vaultwarden 1.37.5** — Bitwarden-compatible internal password & API key vault backed by PostgreSQL 18. | `vault.internal.205hlab.com` | LAN + OIDC |
| — (Host) | **Dockhand** — GitOps engine on Ubuntu Server + remote **Hawser agent (v0.2.52)** observing HAOS containers. | `dockhand.internal.205hlab.com` | LAN + ForwardAuth |

#### 📊 Observability & Network Diagnostics

| Stack | Services & Role | Route | Auth / Access |
| :--- | :--- | :--- | :--- |
| [`mimir`](compose/mimir/) | **Grafana Mimir 3.2** — Monolithic TSDB (`24h` SSD + `365d` RustFS S3 `mimir-blocks`, 6h compactor). *(Legacy Prometheus archived in [`archived/compose/prometheus/`](archived/compose/prometheus/).)* | Internal (`:9009`) | `monitoring_network` + `s3_network` |
| [`loki`](compose/loki/) | **Grafana Loki 3.7** — Single-binary TSDB `v13` log store on SSD with RAM `tmpfs` WAL and 14-day compactor retention. | Internal (`:3100`) | `monitoring_network` only |
| [`tempo`](compose/tempo/) | **Grafana Tempo 3.1** — Zero-Kafka monolithic trace backend on SSD (`/srv/tempo-data`, `7d` retention, zero `BinPool` HDD I/O). | Internal (`:3200`) | `monitoring_network` only |
| [`alloy`](compose/alloy/) | **Grafana Alloy v1.22** — Unified LGTM collector (`alloy.d/`): 21 metric scrapes (`→ Mimir`), Traefik/Docker/`journald` logs (`→ Loki`), and tail-sampled OTel traces (`→ Tempo`). | `alloy.internal.205hlab.com` | LAN + ForwardAuth |
| [`grafana`](compose/grafana/) | **Grafana 13.3** — Dashboards with Authentik OIDC role mapping (`Admin`, `Editor`, `Viewer`), Git Sync (`grafana-dashboards/`), and Mimir + Loki + Tempo datasources. | `grafana.205hlab.com` | OIDC |
| [`prom-exporters`](compose/prom-exporters/) | **6 Metric Exporters** — `node-exporter`, `cadvisor`, `postgres`, `technitium`, `zfs`, `smartctl` (+ OpenWrt & NUT scrapes). | Internal scrape network | Internal |
| [`network-mon`](compose/network-mon/) | **Speedtest Tracker** (3-hour WAN tests on PG18), **OpenSpeedTest** (LAN throughput on `:3000`), and **MyIP** (leak diagnostics on `:18966`). | `speedtest.205hlab.com`<br>`openspeed.internal.205hlab.com`<br>`myip.internal.205hlab.com` | ForwardAuth<br>LAN-only<br>LAN + ForwardAuth |
| [`uptime-kuma`](compose/uptime-kuma/) | **Uptime Kuma v2** + **MariaDB 11.6** — Blackbox service sentinel, container healthchecks, and slug-whitelisted public status page. Probed out-of-band by HAOS watchdog. | `uptime.205hlab.com`<br>`uptime.205hlab.com/status/public` | ForwardAuth<br>Public (`/status/public`) |
| [`umami`](compose/umami/) | **Umami v3** — Self-hosted, privacy-first web analytics backed by PostgreSQL 18 (stealth collector + Traefik `umami-feeder` plugin). | `umami.internal.205hlab.com`<br>`analytics.205hlab.com` | LAN + ForwardAuth<br>Public Stealth (`/pulse.js`, `/api/collect`) |
| [`peanut`](compose/peanut/) | **PeaNUT** — Real-time Network UPS Tools (NUT) dashboard for live `apc-950va` telemetry and instant UPS test commands (`instcmds`). | `nut.internal.205hlab.com` | LAN + ForwardAuth |

<details>
<summary><strong>📈 Version-Controlled Grafana Dashboards (<code>grafana-dashboards/</code>)</strong></summary>
<br/>

18 declarative JSON dashboards are stored in [`grafana-dashboards/`](grafana-dashboards/README.md) across five standardized Git Sync folders (each with a deterministic `hlab-folder-*` `_folder.json` and inline `README.md`):
- [**`Core Platform`**](grafana-dashboards/core/README.md) (`core/`): `Authentik — Identity & Access` · `CrowdSec — Intrusion Prevention` · `PostgreSQL — Database Performance` · `Speedtest Tracker — WAN Telemetry` · `Technitium — DNS Resolution` · `Traefik — Edge Ingress` · `cAdvisor — Container Resources`
- [**`Hardware & Infrastructure`**](grafana-dashboards/hardware/README.md) (`hardware/`): `APC UPS — Power & Battery` · `Linux Host — System Resources` · `OpenWrt — Edge Router & Wi-Fi` · `PeaNUT — NUT UPS Telemetry` · `OpenZFS — Pools & ARC Storage`
- [**`Self-Hosted Services`**](grafana-dashboards/saas/README.md) (`saas/`): `qui — qBittorrent Transfer & Yield` · `RustFS — S3 Object Storage`
- [**`Logs (Loki)`**](grafana-dashboards/logs/README.md) (`logs/`): `Loki — Security & Ingress Logs` · `Loki — Platform & Host Logs`
- [**`Traces (Tempo)`**](grafana-dashboards/traces/README.md) (`traces/`): `Tempo — Traefik Distributed Traces` · `Tempo — Authentik Distributed Traces`

</details>

#### 🏠 Household SaaS & Utilities

| Stack | Services & Engineering Notes | Route | Auth |
| :--- | :--- | :--- | :--- |
| [`paperless`](compose/paperless/) | **Paperless-ngx** + **Gotenberg 9** + **Apache Tika** + **Valkey 9** — OCR document archive stored on `BinPool`. | `paperless.205hlab.com` | OIDC |
| [`mealie`](compose/mealie/) | **Mealie** — Household recipe manager and meal planner backed by PostgreSQL 18. | `mealie.205hlab.com` | OIDC |
| [`freshrss`](compose/freshrss/) | **FreshRSS 1.30** — News reader + **Release Sentinel** tracking GitHub releases for all 34 stacks via versioned OPML ([`rss-feeds/`](compose/freshrss/rss-feeds/)). | `freshrss.205hlab.com` | OIDC |
| [`reactive-resume`](compose/reactive-resume/) | **Reactive Resume v6** + **Valkey 9** — Self-hosted CV builder backed by PostgreSQL 18. | `resume.205hlab.com` | OIDC |
| [`vikunja`](compose/vikunja/) | **Vikunja** — Task manager & recurring homelab maintenance reminders (CalDAV sync, PG18 backend). | `vikunja.205hlab.com` | OIDC |
| [`searxng`](compose/searxng/) | **SearXNG** + **Gluetun (WireGuard/AirVPN)** + **Valkey 9** — Privacy metasearch routing outbound queries over VPN to avoid ISP rate limits. | `search.205hlab.com` | ForwardAuth |
| [`changedetection`](compose/changedetection/) | **ChangeDetection.io** + **SockpuppetBrowser** (Playwright Chrome) — Web page change & price monitor. | `changedetection.internal.205hlab.com` | LAN-only |
| [`web-tools`](compose/web-tools/) | **IT-Tools**, **Omni-Tools**, **Draw.io**, **BentoPDF** — Client-side browser/WASM utilities running on read-only root filesystems. | `it-tools` · `omni` · `draw` · `pdf`<br>`(.205hlab.com)` | ForwardAuth |
| [`wyoming`](compose/wyoming/) | **Wyoming Whisper** (`base-int8` STT on `:10300`) + **Wyoming Piper** (`jarvis-medium` TTS on `:10200`) + **openWakeWord** (`hey_jarvis` on `:10400`) — Local CPU Jarvis voice pipeline offloaded from the HAOS appliance. | `${MNGT_IP}:10300`<br>`${MNGT_IP}:10200`<br>`${MNGT_IP}:10400` | MNGT VLAN TCP Only |
| [`whoami`](compose/whoami/) | **whoami** — Hardened, zero-app-JS static personal portfolio (`nginx-unprivileged`, `read_only: true`, UID `101:101`, stealth Umami telemetry). | `me.205hlab.com` | Public ([ADR-008](docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md)) |

#### 🎬 Media Automation & Delivery

| Stack | Services & Engineering Notes | Route | Auth |
| :--- | :--- | :--- | :--- |
| [`jelly`](compose/jelly/) | **Jellyfin** (Intel HD 4000 `/dev/dri` VAAPI hardware transcoding) + **Seerr** media request portal. | `jellyfin.205hlab.com`<br>`seer.205hlab.com` | OIDC (Plugin)<br>ForwardAuth |
| [`kavita`](compose/kavita/) | **Kavita** — Digital reader for eBooks, manga, and comics mounted read-only from `BinPool`. | `kavita.205hlab.com` | OIDC |
| [`servarr`](compose/servarr/) | **Sonarr** (TV) · **Radarr** (Movies) · **Lidarr** (Music) · **Chaptarr** (Books/Audiobooks) · **Bazarr** (Subtitles) · **Prowlarr** (Indexers) · **Profilarr** (Quality profiles) · **Byparr**. Migrated to PostgreSQL 18. | `sonarr` · `radarr` · `lidarr`<br>`chaptarr` · `bazarr` · `prowlarr`<br>`profilarr` `(.205hlab.com)` | ForwardAuth<br>(Profilarr: OIDC) |
| [`downloaderr`](compose/downloaderr/) | **qBittorrent** bound inside **Gluetun WireGuard VPN** (`network_mode: service:gluetun` with kill-switch) + **qui** web UI + **MeTube** downloader. | `qui.205hlab.com`<br>`metube.205hlab.com` | OIDC<br>ForwardAuth |
| [`tracearr`](compose/tracearr/) | **Tracearr** + **TimescaleDB (PG18)** + **Valkey 9** — Playback analytics and streaming telemetry. | `tracearr.205hlab.com` | ForwardAuth |

---

## 🔒 Security Posture

Security is handled in layers from the Cloudflare edge down to individual container definitions:

```text
[ Cloudflare Edge WAF & DDoS Protection ]
                   ↓
[ OpenWrt Firewall: Allows only Cloudflare IPs & LAN CIDRs on 80/443 ]
                   ↓
[ Traefik v3: DNS-01 ACME TLS + Security Headers + ForwardAuth ]
                   ↓
[ Authentik SSO: OIDC or ForwardAuth required on every WAN route ]
                   ↓
[ Scoped Docker Bridge Networks + Hardened Containers + Runtime Secrets ]
```

| Layer | Implementation |
| :--- | :--- |
| **Perimeter Firewall** | OpenWrt `iptables` and Ubuntu host rules drop all inbound WAN packets unless they originate from official **Cloudflare IP ranges**. Direct-to-IP scans on ports 80/443 are silently dropped. |
| **Zero-Port-80 TLS** | Traefik obtains wildcard certificates via Let's Encrypt **DNS-01 ACME** (Cloudflare API token), avoiding HTTP-01 port 80 exposure. |
| **Mandatory WAN SSO** | Every `*.205hlab.com` route requires **Authentik** authentication—either via native OIDC with JWT entitlement claims or Traefik's `authentik@docker` ForwardAuth middleware (with strict bounded public exceptions for `me.205hlab.com` under [ADR-008](docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md), `uptime.205hlab.com/status/public`, and `analytics.205hlab.com`). |
| **Decoupled HAOS Tunnel** | Remote access to the **Home Assistant Web UI** (and `uptime-kuma-aux`) uses a dedicated, isolated **Cloudflare Tunnel** on the ASUS X540SA appliance with native auth/2FA rather than routing through Traefik/Authentik on the primary server. |
| **Network Microsegmentation** | Stacks communicate over scoped bridge networks (`traefik_network`, `postgres_network`, `db_backup`, `s3_network`, `monitoring_network`, `servarr_backend`). Database and S3 storage ports are never published to the host. |
| **Container Hardening** | Containers run with `no-new-privileges:true`, non-root `PUID`/`PGID` mappings, read-only Docker sockets (`:ro`), and explicit CPU/RAM limits (`deploy.resources.limits`) so a runaway process cannot starve the host. |
| **No Plaintext `.env` Files** | Production credentials live encrypted inside **Dockhand's** database and are injected into container memory at deploy time. No production `.env` files sit on the host SSD, and repository `example.env` files use strict `${VAR:?error}` validation guards with dummy placeholders. |

---

## 📁 Repository Structure

```text
205hlab/
├── .github/
│   ├── scripts/                          # CI helpers (prepare-test-env.py, validate-dashboards.py, validate-alerts.py)
│   ├── workflows/                        # GitHub Actions CI (validate-compose, validate-dashboards, validate-alerts, link-checker, gitleaks)
│   ├── DISCUSSION_TEMPLATE/              # GitHub Discussions forms (Q&A, Ideas, General, Show & Tell)
│   └── ISSUE_TEMPLATE/ & PR_TEMPLATE     # Issue forms, Discussions chooser config & PR template
├── archived/                             # Retired stacks preserved for reference (compose/prometheus/, compose/scrutiny/)
├── assets/                               # Custom SVG/PNG icons & branding for Authentik/dashboards
├── compose/                              # 34 Docker Compose stacks (compose.yaml, example.env, db-init.sql)
├── docs/
│   ├── adr/                              # Architecture Decision Records (ADR-001 .. ADR-013)
│   └── runbooks/                         # Disaster recovery & operational SOPs
├── grafana-dashboards/                   # 18 versioned JSON dashboards (core, hardware, saas, logs, traces)
└── README.md
```

---

## 🚀 Operations, CI/CD & Backups

### 🔄 Production CI/CD Pipeline (GitHub Actions & Dockhand GitOps)

```mermaid
flowchart LR
    subgraph CI["1. GitHub Actions CI"]
        Push["Git Push / PR"] --> Lint["validate-compose.yml & validate-dashboards.yml\nCompose stack lint &\nGrafana Git Sync validation"]
    end

    subgraph CD["2. Dockhand GitOps (Ubuntu Server)"]
        Lint -->|Merge to main| Sync["Scheduled Git Sync"]
        Sync --> Secrets["Inject Encrypted Secrets"]
        Secrets --> Deploy["Recreate Changed Containers"]
    end

    subgraph Aux["3. HAOS Node (ASUS X540SA)"]
        Hawser["Hawser Agent (v0.2.52)\nRead-only health & log inspection"]
    end

    CD <-.->|Telemetry only| Aux
```

1. **Continuous Integration ([`validate-compose.yml`](.github/workflows/validate-compose.yml), [`validate-dashboards.yml`](.github/workflows/validate-dashboards.yml), [`validate-alerts.yml`](.github/workflows/validate-alerts.yml)):** On every push or PR touching `compose/**`, GitHub Actions discovers all stack folders, generates mock environment variables from each stack's `example.env`, and runs `docker compose config --quiet` to catch YAML syntax errors or missing variable references before merge. Changes under `grafana-dashboards/**` run [`validate-dashboards.py`](.github/scripts/validate-dashboards.py) to enforce Git Sync schema and taxonomy rules, and changes under `compose/grafana/provisioning/alerting/**` run [`validate-alerts.py`](.github/scripts/validate-alerts.py) plus `mimirtool rules check` to validate all 21 Mimir/Loki alert rules and Discord routing policies.
2. **GitOps Deployment (Dockhand):** Dockhand on the primary Ubuntu server polls `main`, injects encrypted credentials from its internal vault, and updates modified stacks. The auxiliary HAOS laptop is linked via a **Hawser agent** strictly for container status/log monitoring (HAOS manages its own add-on lifecycle natively).

<a id="-manual-cli-deployment-fallback--disaster-recovery"></a>
<a id="recommended-stack-startup-order"></a>
<details>
<summary><strong>🛠️ Manual CLI Bootstrap & Startup Order (Disaster Recovery Fallback)</strong></summary>
<br/>

If bootstrapping from a fresh Ubuntu Server install without Dockhand:

```bash
# 1. Create shared external Docker networks
for net in traefik_network postgres_network s3_network monitoring_network servarr_backend; do
  docker network create "$net"
done

# 2. Configure and start a stack
cd /opt/205hlab/compose/<stack-name>
cp example.env .env && bash setup_secrets.sh
nano .env && docker compose up -d
```

**Dependency Startup Sequence:**
1. `traefik` → 2. `postgres` → 3. `rustfs` → 4. `databasus` → 5. `authentik` → 6. `technitium`, `crowdsec`, & `traefik-manager` → 7. `vaultwarden` → 8. `mimir`, `loki`, `tempo`, & `prom-exporters` → 9. `alloy`, `grafana`, `uptime-kuma`, `umami`, & `peanut` → 10. Application & Media stacks (`paperless`, `mealie`, `freshrss`, `reactive-resume`, `vikunja`, `changedetection`, `searxng`, `jelly`, `kavita`, `servarr`, `downloaderr`, `tracearr`, `network-mon`, `web-tools`, `wyoming`, `whoami`).

</details>

---

### 💾 Backup Strategy & Power Resilience

> Step-by-step restore commands and RPO/RTO targets are maintained in [**`docs/runbooks/disaster-recovery.md`**](docs/runbooks/disaster-recovery.md), [**`power-outage-and-storage-health.md`**](docs/runbooks/power-outage-and-storage-health.md), and [**`zfs-pool-recovery.md`**](docs/runbooks/zfs-pool-recovery.md).

- **Automated Database Backups & Restore Verification (`24h RPO`):** **Databasus** runs nightly encrypted backups across **PostgreSQL 18** (`postgres_network`), **MariaDB 11.6** (`uptime-kuma-db`), and **TimescaleDB** (`tracearr-db`, via the `db_backup` plane), writing directly to the versioned `databasus-backups` bucket on **RustFS** (`BinPool/rustfs` over `s3_network`). Immediately after each PostgreSQL dump, the **`databasus-verifier`** agent spins up a temporary PostgreSQL 18 container, restores the backup, and verifies schemas and row counts.
- **Automated Volume & State Backups (Dockhand Restic → RustFS S3):** **19 scheduled, encrypted Restic backup jobs** (`Keep 7d/4w/6m`, staggered 03:30–05:15 AM with monthly prune and integrity checks) snapshot critical non-database state — including `dockhand-data`, `vaultwarden-data`, `paperless` PDF originals (`/media`), `mealie`, `vikunja`, `authentik`, `technitium`, `databasus`, `kavita`, `seerr`, `grafana`, and `uptime-kuma` — into the isolated `dockhand-backups` bucket on **RustFS** ([ADR-009](docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md)).
- **Appliance Exports & UPS Graceful Shutdown (NUT):** OpenWrt `.tar.gz` configs, HAOS `.tar` snapshots, and Technitium `.zip` exports are archived alongside offline copies. The **APC Back-UPS XS 950U** is monitored by the NUT server on the ASUS X540SA laptop; if battery charge drops below 65% (or runtime below 5 minutes) during a blackout, the Ubuntu Server NUT client cleanly stops Docker containers, checkpoints PostgreSQL, and exports `BinPool` before power loss, while the laptop's internal battery keeps HAOS and secondary DNS alive.
- **Roadmap to Full 3-2-1 Backups:** With all database and stateful volume backups now standardized onto encrypted **RustFS S3** buckets on `BinPool`, the final step to full 3-2-1 resilience is adding scheduled offsite bucket replication (`rclone` / RustFS Bucket Replication) to immutable cloud object storage (Backblaze B2 / Cloudflare R2).

---

## 👤 Author

<div align="center">

**Vajda Ervin-Olivér**  
*Aspiring DevOps & Infrastructure Engineer · Telecommunications Engineering Student @ UTCN*

[![Portfolio](https://img.shields.io/badge/Portfolio-me.205hlab.com-0d1117?style=for-the-badge&labelColor=238636&color=238636)](https://me.205hlab.com)
[![GitHub](https://img.shields.io/badge/GitHub-Dr20Ervin-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Dr20Ervin)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-ervin--vajda-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/ervin-vajda-970436152)
[![Email](https://img.shields.io/badge/Email-dr20ervin%40outlook.com-0078D4?style=for-the-badge&logo=microsoftoutlook&logoColor=white)](mailto:dr20ervin@outlook.com)

<br>

*Undergraduate ETTI student at the Technical University of Cluj-Napoca specializing in Communications. Focused on designing, deploying, and managing on-premises infrastructure.*

**Core Competencies:** Bare-Metal Administration (Ubuntu, ZFS) • Container Orchestration (Docker Compose) • Edge Routing & Security (Traefik, Cloudflare) • Identity Management (Authentik) • Network Architecture (OpenWrt, WireGuard)

</div>

<br>

### 🎓 About Me

I am an undergraduate engineering student at the **Technical University of Cluj-Napoca (UTCN)** in the Faculty of Electronics, Telecommunications and Information Technology (**ETTI**), specializing in **Communications**. My coursework covers physical-layer communications, signal processing, networking protocols, and telecommunications systems.

Outside of university, I spend my time building and operating **real Linux, networking, and container infrastructure**. For me, running a 24/7 production homelab is the best way to bridge academic theory with hands-on systems engineering—dealing with real constraints like RAM budgeting, silent disk corruption, DNS failover, TLS lifecycle automation, and disaster recovery drills.

### 🧠 My Homelab Evolution (3–4 Years of Iteration)

While `205hlab` represents my current bare-metal Ubuntu Server baseline, it is the result of 3–4 years of building, breaking, and iterating through different stacks in my homelab and virtualized test environments (documented in detail across [`docs/adr/`](docs/adr/README.md)):

- **Virtualization & Hypervisors (`Proxmox VE` & `PBS`):** Built and operated **Proxmox VE** clusters—working with KVM virtual machines, unprivileged LXC containers, PCIe/GPU passthrough, Software-Defined Networking (SDN with VLANs and VNet overlays), HA cluster fencing, live migration, and automated backups via **Proxmox Backup Server (PBS)**.
- **Enterprise Storage (`TrueNAS` & `OpenZFS`):** Designed and managed ZFS storage pools on **TrueNAS (Core & SCALE)** and Linux—testing RAID-Z1/Z2/Z3 and mirrored vdev topologies, tuning dataset `recordsize` per workload, configuring L2ARC/ZIL SSD caching, setting up SSH snapshot replication, and running scheduled bit-rot scrubs.
- **OS & Container Orchestration (`CLI` → `Portainer` → `Dockge & Unraid` → `Ubuntu + Dockhand`):** Progressed from raw Docker CLI to **Portainer**, and then to **Dockge on Unraid** (monitored alongside **Beszel**). While Unraid was convenient as a consumer NAS, it abstracted away too much of the underlying OS—limiting direct control over `systemd`, raw OpenZFS, kernel tuning, and `iptables`. I moved back to **bare-metal Ubuntu Server LTS** paired with **Dockhand GitOps** and encrypted deploy-time secret injection ([ADR-004](docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)).
- **Databases (`SQLite / phpMyAdmin / pgAdmin` → `Centralized PostgreSQL 18`):** Earlier lab generations mixed default **SQLite** files with scattered SQL/PostgreSQL instances managed first through **phpMyAdmin** and later via a desktop **pgAdmin** client on my laptop. Consolidating onto a single **PostgreSQL 18** (`--data-checksums`) cluster solved SQLite concurrency lock errors, saved gigabytes of idle RAM, enabled browser-based inspection via **Adminer**, and unified nightly backups and restore verification under **Databasus** ([ADR-001](docs/adr/ADR-001-centralized-postgresql-18.md)).
- **Directory Services & IAM (`Windows AD DS` → `OpenLDAP` → `FreeIPA` → `Authentik`):** Started with **Windows Server Active Directory (AD DS)** in a VM (GPO, Kerberos, DNS, DHCP), migrated to **OpenLDAP**, and then adopted Red Hat **FreeIPA** to govern centralized POSIX UID/GID permissions across **OpenZFS datasets and NFS shares** (intentionally omitted from this single-node bare-metal host, and ready to re-deploy when scaling to a multi-node cluster). For web apps, I moved from selective SSO to 100% mandatory **Authentik** OIDC and Traefik ForwardAuth across every service ([ADR-002](docs/adr/ADR-002-authentik-unified-iam.md)).
- **Ingress & Perimeter (`NPM + Cloudflared` → `Cloudflared Only` → `Traefik v3 + WAF + iptables`):** Early labs combined **Nginx Proxy Manager (NPM)** with **Cloudflare Tunnels (`cloudflared`)**, then used Cloudflare Tunnels exclusively. For `205hlab`, I retired tunnels on the primary server in favor of **Traefik Proxy v3** (DNS-01 ACME TLS, dynamic providers, middleware chaining) behind **Cloudflare Proxy/WAF** and strict OpenWrt/Ubuntu **`iptables` Cloudflare origin IP allowlisting** ([ADR-002](docs/adr/ADR-002-authentik-unified-iam.md)). The sole intentional exception is the physically isolated HAOS appliance, which retains a dedicated Cloudflare Tunnel strictly for independent Home Assistant Web UI and `uptime-kuma-aux` access ([ADR-005](docs/adr/ADR-005-decouple-smart-home-haos-appliance.md), [ADR-006](docs/adr/ADR-006-dual-instance-uptime-kuma-monitoring.md)).
- **DNS Progression (`Pi-hole` → `AdGuard Home` → `ISC BIND9` → `Technitium DNS`):** Iterated through four DNS setups: **Pi-hole** (with external multi-node sync scripts), **AdGuard Home** (with sync), raw **ISC BIND9** (authoritative text zonefiles and AXFR transfers), and finally dual-node **Technitium DNS**—combining BIND9-style authoritative zones, DNSSEC, and native **RFC Catalog Zone** automatic replication with built-in ad/malware blocklists and an OIDC web UI ([ADR-003](docs/adr/ADR-003-split-horizon-technitium-dns.md)).
- **Observability (`InfluxDB + Telegraf` / `Uptime Kuma` → `Prometheus` → `Full Grafana LGTM: Loki + Grafana + Tempo + Mimir + Alloy`):** Earlier experiments with **InfluxDB + Telegraf** and **Uptime Kuma** evolved into Prometheus v3, and then into a complete 4-for-4 **Grafana LGTM** stack pairing **Grafana Mimir 3.2** (24h SSD TSDB + `365d` RustFS S3 `mimir-blocks` on `BinPool`), **Grafana Loki 3.7** (RAM `tmpfs` WAL + 14-day SSD compactor), **Grafana Tempo 3.1** (zero-Kafka local SSD trace store, 7-day retention), unified **Grafana Alloy** (logs + 21 metric scrapes + OTel tail-sampling), and **Grafana 13** ([ADR-010](docs/adr/ADR-010-centralized-loki-alloy-logging.md), [ADR-011](docs/adr/ADR-011-long-term-mimir-s3-metrics.md), [ADR-012](docs/adr/ADR-012-lightweight-tempo-otel-tracing.md)).
- **Smart Home Fault Isolation (`Main-Server VM` → `Dedicated HAOS Appliance`):** After running Home Assistant inside a **VM on my main server** for years—where every host reboot or maintenance window took down apartment lighting and Zigbee sensors—I moved **Home Assistant OS (HAOS)**, the **NUT UPS server**, and the **auxiliary Technitium DNS replica** onto the dedicated, battery-backed **ASUS X540SA** appliance ([ADR-005](docs/adr/ADR-005-decouple-smart-home-haos-appliance.md)).
- **Current Staging / R&D Lab:** In isolated VMs on separate test hardware, I actively experiment with **Kubernetes (K3s)**, **ArgoCD**, **HashiCorp Vault**, **Terraform**, and **Ansible**.

### 🛠️ Technical Toolkit

| Area | Tools & Technologies |
| :--- | :--- |
| **Linux & Storage** | Ubuntu Server LTS, Debian, OpenZFS, TrueNAS Core/SCALE, systemd, Bash scripting, S.M.A.R.T. & UPS (NUT) monitoring |
| **Containers & CI/CD** | Docker, Docker Compose v2, GitHub Actions, Dockhand GitOps, Kubernetes (K3s in staging), Terraform & Ansible (learning/lab) |
| **Networking & Security** | OpenWrt, VLANs, `iptables`/`nftables`, WireGuard (Gluetun), Traefik v3, Cloudflare (WAF, CDN, DNS-01 ACME), Technitium DNS, BIND9 |
| **Identity & Databases** | Authentik (OIDC/OAuth2/ForwardAuth), FreeIPA, Active Directory, PostgreSQL 18, TimescaleDB, Valkey / Redis, Databasus |
| **Observability & Virtualization** | Grafana Mimir, Grafana, Grafana Loki, Grafana Tempo, Grafana Alloy, Node/cAdvisor/ZFS/PG Exporters, Proxmox VE (KVM, LXC, PBS) |

### 🎯 Looking for Opportunities

I am actively looking for **Internships or Junior roles** in **DevOps, Infrastructure Engineering, Systems Administration, or Network/Cloud Engineering**. If you need someone who enjoys digging into how networks, Linux hosts, and containers work under the hood—feel free to reach out!

<div align="center">

[![Connect on LinkedIn](https://img.shields.io/badge/Connect_on_LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/ervin-vajda-970436152)
[![Email Me](https://img.shields.io/badge/Send_an_Email-0078D4?style=for-the-badge&logo=microsoftoutlook&logoColor=white)](mailto:dr20ervin@outlook.com)

<br>

**License:** [MIT](LICENSE) · © 2026 [Vajda Ervin-Olivér](https://github.com/Dr20Ervin)  
*If you found this repository useful or interesting, consider giving it a ⭐!*

</div>
