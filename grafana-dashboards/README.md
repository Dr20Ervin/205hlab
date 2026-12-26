# Grafana Dashboards — Production Observability & Telemetry

[![CI: Validate Dashboards](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml)
[![Grafana](https://img.shields.io/badge/Grafana-13.4-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com)
[![Dashboards](https://img.shields.io/badge/Dashboards-19%20Production-orange?style=for-the-badge)](https://github.com/Dr20Ervin/205hlab/tree/main/grafana-dashboards)
[![Folders](https://img.shields.io/badge/Grafana%20Folders-5%20Managed-blue?style=for-the-badge)](#grafana-folder-organization--master-inventory)
[![Metrics](https://img.shields.io/badge/Data%20Source-Grafana%20Mimir%203.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/mimir/)
[![Logs](https://img.shields.io/badge/Logs-Grafana%20Loki%203.7-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/loki/)
[![Traces](https://img.shields.io/badge/Traces-Grafana%20Tempo%203.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/tempo/)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../compose/authentik/)

This directory houses the version-controlled JSON manifests of the **19 production Grafana dashboards** powering the observability stack for `205hlab`.

Dashboards are synced automatically into Grafana 13 via **Git Sync** (`dashboard.grafana.app/v1`, `dashboard.grafana.app/v2`, and `folder.grafana.app/v1` manifests with `_folder.json` and native inline folder `README.md` docs). Every dashboard enforces lowercase kebab-case filenames, deterministic `hlab-*` UIDs (`metadata.name`), shared crosshairs (`Crosshair` / `graphTooltip: 1`), a bounded 4-dimension tag taxonomy (`metrics`/`logs`/`traces`, domain layer, provenance/maturity, and opt-in `svc:*` correlation), and cross-pillar **LGTM** navigation links—automatically enforced in CI via [`validate-dashboards.yml`](../.github/workflows/validate-dashboards.yml) and [`validate-dashboards.py`](../.github/scripts/validate-dashboards.py).

---

## Observability Architecture

```mermaid
flowchart TD
    subgraph DataSources["Telemetry Sources & Exporters"]
        NodeExp["node-exporter (:9100)\nHost CPU, RAM, Network"]
        cAdv["cadvisor (:8080)\nContainer Cgroups & Limits"]
        Dockhand["dockhand (:3000)\nEnvironments, Containers, CVEs"]
        ZFS["zfs_exporter\nOpenZFS Pools & ARC Cache"]
        Smart["smartctl-exporter (:9633)\nDrive S.M.A.R.T. Health"]
        PGExp["postgres-exporter (:9187)\nDatabase Queries & Buffers"]
        TechExp["technitium-exporter (:9105)\nDNS Queries & Blocklist"]
        Traefik["traefik (:9090)\nHTTP Requests, TLS, Latency"]
        Authentik["authentik (:9300)\nOIDC, ForwardAuth, OTLP HTTP"]
        CrowdSec["crowdsec (:6060)\nParser, Buckets, LAPI, Bouncers"]
        HA_UPS["Home Assistant (HAOS)\nAPC UPS Battery & Voltage"]
        OpenWrt["OpenWrt Router\nBandwidth & Wireless Stats"]
        Qui["qui / qBittorrent\nDownload/Upload Rates"]
    end

    subgraph TSDB["Full LGTM Engine & Object Storage"]
        Alloy["Grafana Alloy (:12345 / :4317)\n21 Metric Scrapes + Logs + Tail-Sampled OTel Traces"]
        Mimir["Grafana Mimir (:9009)\n24h SSD TSDB + 365d RustFS S3"]
        Loki["Grafana Loki (:3100)\n14-Day Retention, RAM tmpfs WAL"]
        Tempo["Grafana Tempo (:3200)\n7-Day Local SSD Trace Store"]
    end

    subgraph Visualization["Grafana Visualization Engine (:3000)"]
        subgraph F1["📁 Core Platform (hlab-folder-core)"]
            CoreD["Traefik — Edge Ingress · Authentik — Identity & Access · CrowdSec — Intrusion Prevention\nTechnitium — DNS Resolution · PostgreSQL — Database Performance\ncAdvisor — Container Resources · Dockhand — GitOps & Container Management · Speedtest Tracker — WAN Telemetry"]
        end
        subgraph F2["📁 Hardware & Infrastructure (hlab-folder-hardware)"]
            HardD["Linux Host — System Resources · OpenZFS — Pools & ARC Storage\nOpenWrt — Edge Router & Wi-Fi · APC UPS — Power & Battery · PeaNUT — NUT UPS Telemetry"]
        end
        subgraph F3["📁 Self-Hosted Services (hlab-folder-saas)"]
            SaasD["RustFS — S3 Object Storage · qui — qBittorrent Transfer & Yield"]
        end
        subgraph F4["📁 Logs (Loki) (hlab-folder-logs)"]
            LogsD["Loki — Security & Ingress Logs · Loki — Platform & Host Logs"]
        end
        subgraph F5["📁 Traces (Tempo) (hlab-folder-traces)"]
            TracesD["Tempo — Traefik Distributed Traces · Tempo — Authentik Distributed Traces"]
        end
    end

    DataSources -->|Scraped by Alloy| Alloy
    Traefik -->|OTLP gRPC Traces| Alloy
    Authentik -->|OTLP HTTP Traces| Alloy
    Alloy -->|remote_write| Mimir
    Alloy -->|HTTP Push| Loki
    Alloy -->|Tail-Sampled OTLP| Tempo
    Mimir -->|PromQL Queries| Visualization
    Loki -->|LogQL + Derived trace_id| Visualization
    Tempo -->|TraceQL + Trace to Logs| Visualization
    Visualization --> F1
    Visualization --> F2
    Visualization --> F3
    Visualization --> F4
    Visualization --> F5
```

---

## Grafana Folder Organization & Master Inventory

In Grafana 13 Git Sync, dashboards are organized into five standardized folders, each with an immutable `_folder.json` manifest and a native inline folder `README.md`: [**`core/`**](core/README.md), [**`hardware/`**](hardware/README.md), [**`saas/`**](saas/README.md), [**`logs/`**](logs/README.md), and [**`traces/`**](traces/README.md).

| Folder (UI Title · `metadata.name`) | Standardized UI Title (`spec.title`) | File Path & `metadata.name` | Provenance | Telemetry Source | Bounded Tags |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Authentik — Identity & Access** | [`core/authentik-overview.json`](core/authentik-overview.json)<br>`hlab-core-authentik` | Community (ID `23043`) | Authentik `/metrics` (`:9300`) | `metrics`, `iam`, `security`, `community-tuned`, `production`, `svc:authentik` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **CrowdSec — Intrusion Prevention** | [`core/crowdsec-security.json`](core/crowdsec-security.json)<br>`hlab-core-crowdsec` | Community (ID `21419`) | `crowdsec (:6060)` | `metrics`, `security`, `edge`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **PostgreSQL — Database Performance** | [`core/postgresql-database.json`](core/postgresql-database.json)<br>`hlab-core-postgresql` | Community (`nbari/pg_exporter`) | `nbari/pg_exporter` (`:9187`) | `metrics`, `database`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Speedtest Tracker — WAN Telemetry** | [`core/speedtest-wan.json`](core/speedtest-wan.json)<br>`hlab-core-speedtest` | Community (ID `24608`) | `speedtest-tracker` | `metrics`, `network`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Technitium — DNS Resolution** | [`core/technitium-dns.json`](core/technitium-dns.json)<br>`hlab-core-technitium-dns` | Community (Tuned) | `technitium-exporter` (`:9105`) | `metrics`, `network`, `security`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Traefik — Edge Ingress** | [`core/traefik-ingress.json`](core/traefik-ingress.json)<br>`hlab-core-traefik` | Official (ID `17346`) | Traefik v3 (`:9090`) | `metrics`, `edge`, `network`, `community-tuned`, `production`, `svc:traefik` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **cAdvisor — Container Resources** | [`core/cadvisor-containers.json`](core/cadvisor-containers.json)<br>`hlab-core-cadvisor` | Community (ID `19724`) | `cadvisor` (`:8080`) | `metrics`, `compute`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Dockhand — GitOps & Container Management** | [`core/dockhand-dashboard.json`](core/dockhand-dashboard.json)<br>`hlab-core-dockhand` | Community (`BastienWolf`) | `dockhand` (`:3000`) | `metrics`, `compute`, `community-tuned`, `production` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **APC UPS — Power & Battery** | [`hardware/apc-ups-power.json`](hardware/apc-ups-power.json)<br>`hlab-hw-apc-ups` | Custom (Homelab) | Home Assistant (`hass` job) | `metrics`, `hardware`, `power`, `custom`, `production` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **Linux Host — System Resources** | [`hardware/node-exporter-host.json`](hardware/node-exporter-host.json)<br>`hlab-hw-node-exporter` | Community (ID `1860`) | `node-exporter` (`:9100`) | `metrics`, `hardware`, `compute`, `community-tuned`, `production`, `svc:host` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **OpenWrt — Edge Router & Wi-Fi** | [`hardware/openwrt-router.json`](hardware/openwrt-router.json)<br>`hlab-hw-openwrt` | Community (Tuned) | OpenWrt router (`:9100`) | `metrics`, `hardware`, `network`, `community-tuned`, `production` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **PeaNUT — NUT UPS Telemetry** | [`hardware/peanut-nut-ups.json`](hardware/peanut-nut-ups.json)<br>`hlab-hw-peanut-ups` | Community (`Grafana-for-PeaNUT`) | `peanut:8080/api/v1/metrics` | `metrics`, `hardware`, `power`, `community-tuned`, `production` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **OpenZFS — Pools & ARC Storage** | [`hardware/zfs-storage.json`](hardware/zfs-storage.json)<br>`hlab-hw-zfs` | Community (ID `24987`) | `zfs_exporter` + `smartctl` + `node` | `metrics`, `hardware`, `storage`, `community-tuned`, `production`, `svc:host` |
| [**`Self-Hosted Services`**](saas/README.md)<br>`hlab-folder-saas` | **qui — qBittorrent Transfer & Yield** | [`saas/qui-qbittorrent.json`](saas/qui-qbittorrent.json)<br>`hlab-saas-qui` | Community (ID `25141`) | `qui:9074/metrics` | `metrics`, `saas`, `community-tuned`, `production` |
| [**`Self-Hosted Services`**](saas/README.md)<br>`hlab-folder-saas` | **RustFS — S3 Object Storage** | [`saas/rustfs-object-storage.json`](saas/rustfs-object-storage.json)<br>`hlab-saas-rustfs` | Community (ID `25751`) | RustFS OTLP → Mimir | `metrics`, `saas`, `storage`, `community-tuned`, `production` |
| [**`Logs (Loki)`**](logs/README.md)<br>`hlab-folder-logs` | **Loki — Security & Ingress Logs** | [`logs/loki-security-ingress.json`](logs/loki-security-ingress.json)<br>`hlab-logs-security-ingress` | Custom (Homelab) | Grafana Loki 3.7 | `logs`, `security`, `edge`, `custom`, `production`, `svc:traefik`, `svc:authentik` |
| [**`Logs (Loki)`**](logs/README.md)<br>`hlab-folder-logs` | **Loki — Platform & Host Logs** | [`logs/loki-platform-host.json`](logs/loki-platform-host.json)<br>`hlab-logs-platform-host` | Custom (Homelab) | Grafana Loki 3.7 | `logs`, `hardware`, `compute`, `custom`, `production`, `svc:host` |
| [**`Traces (Tempo)`**](traces/README.md)<br>`hlab-folder-traces` | **Tempo — Traefik Distributed Traces** | [`traces/tempo-traefik-traces.json`](traces/tempo-traefik-traces.json)<br>`hlab-traces-traefik` | Custom (Homelab) | Tempo + Loki + Mimir | `traces`, `edge`, `network`, `custom`, `production`, `svc:traefik` |
| [**`Traces (Tempo)`**](traces/README.md)<br>`hlab-folder-traces` | **Tempo — Authentik Distributed Traces** | [`traces/tempo-authentik-traces.json`](traces/tempo-authentik-traces.json)<br>`hlab-traces-authentik` | Custom (Homelab) | Tempo + Loki + Mimir | `traces`, `iam`, `security`, `custom`, `production`, `svc:authentik` |

---

## Category Deep-Dive

Per-folder operational standards, variable contracts, upstream provenance, and backend guardrails live in each folder's native Grafana 13.4 `README.md`:

- [**`core/README.md` — `Core Platform`**](core/README.md): **Authentik**, **CrowdSec**, **PostgreSQL 18**, **Speedtest Tracker**, **Technitium DNS**, **Traefik**, **cAdvisor**, and **Dockhand** (RED + Saturation & USE).
- [**`hardware/README.md` — `Hardware & Infrastructure`**](hardware/README.md): **Linux Host**, **OpenZFS**, **OpenWrt**, **APC UPS**, and **PeaNUT** (USE methodology + Mimir collapsed-row guards).
- [**`saas/README.md` — `Self-Hosted Services`**](saas/README.md): **RustFS S3** (OTLP → Mimir) and **qui / qBittorrent**.
- [**`logs/README.md` — `Logs (Loki)`**](logs/README.md): **Security & Ingress Logs** (`trace_id` Derived Field) and **Platform & Host Logs** (`now-1h` LogQL guardrails).
- [**`traces/README.md` — `Traces (Tempo)`**](traces/README.md): **Traefik** and **Authentik** Distributed Traces (`metrics_generator` disabled, Alloy tail-sampling, span-only TraceQL).

---

## Git Sync Provisioning & Disaster Recovery Workflow

All dashboards and folder documentation deploy declaratively via **Grafana 13 Git Sync** (`Administration → General → Provisioning`). If importing manually during offline recovery:

1. Log into Grafana at `https://grafana.205hlab.com`.
2. Ensure the five folders exist (`Core Platform`, `Hardware & Infrastructure`, `Self-Hosted Services`, `Logs (Loki)`, `Traces (Tempo)`).
3. Click **New** > **Import** and upload the desired `.json` manifest (or extract its `.spec` if importing outside Git Sync), selecting **Prometheus (Mimir)** (`http://mimir:9009/prometheus`), **Loki** (`http://loki:3100`), or **Tempo** (`http://tempo:3200`).

---

## Access Control & Role-Based Access Control (RBAC)

Dashboards are access-controlled via **Authentik OpenID Connect**:

| Authentik Group | Grafana Role | Permissions |
| :--- | :--- | :--- |
| `grafana_admins` | **Admin** | Full control: create, edit, delete dashboards, manage datasources and plugins. |
| `grafana_editors` | **Editor** | Can edit existing dashboards, save custom panels, and adjust view ranges. |
| `grafana_viewers` | **Viewer** | Read-only access to view metrics and live dashboards without edit permissions. |
