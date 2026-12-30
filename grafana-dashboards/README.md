# Grafana Dashboards — Production Observability & Telemetry

[![CI: Validate Dashboards](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-dashboards.yml)
[![Grafana](https://img.shields.io/badge/Grafana-13.4-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com)
[![Dashboards](https://img.shields.io/badge/Dashboards-27%20Managed-orange?style=for-the-badge)](https://github.com/Dr20Ervin/205hlab/tree/main/grafana-dashboards)
[![Folders](https://img.shields.io/badge/Grafana%20Folders-7%20Managed-blue?style=for-the-badge)](#folder-layout--dashboard-inventory)
[![Metrics](https://img.shields.io/badge/Data%20Source-Grafana%20Mimir%203.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/mimir/)
[![Logs](https://img.shields.io/badge/Logs-Grafana%20Loki%203.7-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/loki/)
[![Traces](https://img.shields.io/badge/Traces-Grafana%20Tempo%203.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/tempo/)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../compose/authentik/)

This directory contains the 27 Grafana dashboards for `205hlab`, stored as JSON manifests and synced into Grafana 13.4 via **Git Sync** (`dashboard.grafana.app/v1`, `dashboard.grafana.app/v2`, and `folder.grafana.app/v1`).

Each folder has a `_folder.json` manifest and a `README.md` that Grafana renders inline. CI ([`validate-dashboards.yml`](../.github/workflows/validate-dashboards.yml) / [`validate-dashboards.py`](../.github/scripts/validate-dashboards.py)) checks lowercase kebab-case filenames, `hlab-*` UIDs (`metadata.name`), shared crosshairs (`Crosshair` / `graphTooltip: 1`), approved tags (`metrics`/`logs`/`traces`, domain, source, maturity, and optional `svc:*`), and LGTM navigation links.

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

    subgraph TSDB["LGTM Storage & Collector"]
        Alloy["Grafana Alloy (:12345 / :4317)\nMetric Scrapes + Logs + Tail-Sampled OTel Traces"]
        Mimir["Grafana Mimir (:9009)\n24h SSD TSDB + 365d RustFS S3"]
        Loki["Grafana Loki (:3100)\n14-Day Retention, RAM tmpfs WAL"]
        Tempo["Grafana Tempo (:3200)\n7-Day Local SSD Trace Store"]
    end

    subgraph Visualization["Grafana (:3000)"]
        subgraph F0["📁 Network & Security (hlab-folder-network)"]
            NetD["Traefik — Edge Ingress · Authentik — Identity & Access · CrowdSec — Intrusion Prevention\nTechnitium — DNS Resolution · OpenWrt — Edge Router & Wi-Fi · Speedtest Tracker — WAN Telemetry"]
        end
        subgraph F1["📁 Core Platform (hlab-folder-core)"]
            CoreD["PostgreSQL — Database Performance · RustFS — S3 Object Storage\ncAdvisor — Container Resources · Dockhand — GitOps & Container Management"]
        end
        subgraph F2["📁 Hardware & Infrastructure (hlab-folder-hardware)"]
            HardD["Linux Host — System Resources · OpenZFS — Pools & ARC Storage\nPeaNUT — NUT UPS Telemetry"]
        end
        subgraph F6["📁 Home Assistant (hlab-folder-hass)"]
            HassD["Energy & Power · Climate & Environment · Device & Fleet Health\nOccupancy & Activity · APC UPS — Power & Battery (draft)"]
        end
        subgraph F3["📁 Self-Hosted Services (hlab-folder-saas)"]
            SaasD["qui — qBittorrent Transfer & Yield"]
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
    Visualization --> F0
    Visualization --> F1
    Visualization --> F2
    Visualization --> F6
    Visualization --> F3
    Visualization --> F4
    Visualization --> F5
```

---

## Folder Layout & Dashboard Inventory

Dashboards are grouped into seven Grafana 13.4 Git Sync folders, each with an immutable `_folder.json` and an inline `README.md`: [**`network/`**](network/README.md), [**`core/`**](core/README.md), [**`hardware/`**](hardware/README.md), [**`home-assistant/`**](home-assistant/README.md), [**`saas/`**](saas/README.md), [**`logs/`**](logs/README.md), and [**`traces/`**](traces/README.md).

| Folder (UI Title · `metadata.name`) | Standardized UI Title (`spec.title`) | File Path & `metadata.name` | Provenance | Telemetry Source | Bounded Tags |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **Authentik — Identity & Access** | [`network/authentik-overview.json`](network/authentik-overview.json)<br>`hlab-net-authentik` | Community (ID `23043`) | Authentik `/metrics` (`:9300`) | `metrics`, `iam`, `security`, `community-tuned`, `production`, `svc:authentik` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **CrowdSec — Intrusion Prevention** | [`network/crowdsec-security.json`](network/crowdsec-security.json)<br>`hlab-net-crowdsec` | Community (ID `21419`) | `crowdsec (:6060)` | `metrics`, `security`, `edge`, `community-tuned`, `production` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **OpenWrt — Edge Router & Wi-Fi** | [`network/openwrt-router.json`](network/openwrt-router.json)<br>`hlab-net-openwrt` | Community (Tuned) | OpenWrt router (`:9100`) | `metrics`, `hardware`, `network`, `community-tuned`, `production` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **Speedtest Tracker — WAN Telemetry** | [`network/speedtest-wan.json`](network/speedtest-wan.json)<br>`hlab-net-speedtest` | Community (ID `24608`) | `speedtest-tracker` | `metrics`, `network`, `community-tuned`, `production` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **Technitium — DNS Resolution** | [`network/technitium-dns.json`](network/technitium-dns.json)<br>`hlab-net-technitium-dns` | Community (Tuned) | `technitium-exporter` (`:9105`) | `metrics`, `network`, `security`, `community-tuned`, `production` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **Traefik — Edge Ingress** | [`network/traefik-ingress.json`](network/traefik-ingress.json)<br>`hlab-net-traefik` | Official (ID `17346`) | Traefik v3 (`:9090`) | `metrics`, `edge`, `network`, `community-tuned`, `production`, `svc:traefik` |
| [**`Network & Security`**](network/README.md)<br>`hlab-folder-network` | **Uptime Kuma — Synthetic Monitoring** | [`network/uptime-kuma.json`](network/uptime-kuma.json)<br>`hlab-net-uptime-kuma` | Custom (Homelab) | Uptime Kuma (`primary` + `aux`) | `metrics`, `network`, `custom`, `draft` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **PostgreSQL — Database Performance** | [`core/postgresql-database.json`](core/postgresql-database.json)<br>`hlab-core-postgresql` | Community (`nbari/pg_exporter`) | `nbari/pg_exporter` (`:9187`) | `metrics`, `database`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **RustFS — S3 Object Storage** | [`core/rustfs-object-storage.json`](core/rustfs-object-storage.json)<br>`hlab-core-rustfs` | Community (ID `25751`) | RustFS OTLP → Mimir | `metrics`, `storage`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **cAdvisor — Container Resources** | [`core/cadvisor-containers.json`](core/cadvisor-containers.json)<br>`hlab-core-cadvisor` | Community (ID `19724`) | `cadvisor` (`:8080`) | `metrics`, `compute`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **Dockhand — GitOps & Container Management** | [`core/dockhand-dashboard.json`](core/dockhand-dashboard.json)<br>`hlab-core-dockhand` | Community (`BastienWolf`) | `dockhand` (`:3000`) | `metrics`, `compute`, `community-tuned`, `production` |
| [**`Core Platform`**](core/README.md)<br>`hlab-folder-core` | **LGTM — Observability Pipeline** | [`core/lgtm-observability.json`](core/lgtm-observability.json)<br>`hlab-core-lgtm` | Custom (Homelab) | Alloy, Mimir, Loki, Tempo, Grafana | `metrics`, `compute`, `custom`, `draft` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **Linux Host — System Resources** | [`hardware/node-exporter-host.json`](hardware/node-exporter-host.json)<br>`hlab-hw-node-exporter` | Community (ID `1860`) | `node-exporter` (`:9100`) | `metrics`, `hardware`, `compute`, `community-tuned`, `production`, `svc:host` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **PeaNUT — NUT UPS Telemetry** | [`hardware/peanut-nut-ups.json`](hardware/peanut-nut-ups.json)<br>`hlab-hw-peanut-ups` | Community (`Grafana-for-PeaNUT`) | `peanut:8080/api/v1/metrics` | `metrics`, `hardware`, `power`, `community-tuned`, `production` |
| [**`Hardware & Infrastructure`**](hardware/README.md)<br>`hlab-folder-hardware` | **OpenZFS — Pools & ARC Storage** | [`hardware/zfs-storage.json`](hardware/zfs-storage.json)<br>`hlab-hw-zfs` | Community (ID `24987`) | `zfs_exporter` + `smartctl` + `node` | `metrics`, `hardware`, `storage`, `community-tuned`, `production`, `svc:host` |
| [**`Home Assistant`**](home-assistant/README.md)<br>`hlab-folder-hass` | **APC UPS — Power & Battery** | [`home-assistant/apc-ups-power.json`](home-assistant/apc-ups-power.json)<br>`hlab-hass-apc-ups` | Custom (Homelab) | Home Assistant (`hass` job) | `metrics`, `smarthome`, `power`, `custom`, `draft` |
| [**`Home Assistant`**](home-assistant/README.md)<br>`hlab-folder-hass` | **Home Assistant — Energy & Power** | [`home-assistant/energy-power.json`](home-assistant/energy-power.json)<br>`hlab-hass-energy-power` | Custom (Universal) | Home Assistant (`hass` job) | `metrics`, `smarthome`, `power`, `custom`, `draft` |
| [**`Home Assistant`**](home-assistant/README.md)<br>`hlab-folder-hass` | **Home Assistant — Climate & Environment** | [`home-assistant/climate-environment.json`](home-assistant/climate-environment.json)<br>`hlab-hass-climate-env` | Custom (Universal) | Home Assistant (`hass` job) | `metrics`, `smarthome`, `custom`, `draft` |
| [**`Home Assistant`**](home-assistant/README.md)<br>`hlab-folder-hass` | **Home Assistant — Device & Fleet Health** | [`home-assistant/fleet-health.json`](home-assistant/fleet-health.json)<br>`hlab-hass-fleet-health` | Custom (Universal) | Home Assistant (`hass` job) | `metrics`, `smarthome`, `hardware`, `custom`, `draft` |
| [**`Home Assistant`**](home-assistant/README.md)<br>`hlab-folder-hass` | **Home Assistant — Occupancy & Activity** | [`home-assistant/activity-occupancy.json`](home-assistant/activity-occupancy.json)<br>`hlab-hass-activity` | Custom (Universal) | Home Assistant (`hass` job) | `metrics`, `smarthome`, `security`, `custom`, `draft` |
| [**`Self-Hosted Services`**](saas/README.md)<br>`hlab-folder-saas` | **qui — qBittorrent Transfer & Yield** | [`saas/qui-qbittorrent.json`](saas/qui-qbittorrent.json)<br>`hlab-saas-qui` | Community (ID `25141`) | `qui:9074/metrics` | `metrics`, `saas`, `community-tuned`, `production` |
| [**`Self-Hosted Services`**](saas/README.md)<br>`hlab-folder-saas` | **Vikunja — Tasks & Runtime** | [`saas/vikunja-tasks.json`](saas/vikunja-tasks.json)<br>`hlab-saas-vikunja` | Custom (Homelab) | `vikunja:3456/api/v1/metrics` | `metrics`, `saas`, `custom`, `draft` |
| [**`Self-Hosted Services`**](saas/README.md)<br>`hlab-folder-saas` | **Gotenberg — PDF Conversion** | [`saas/gotenberg-pdf.json`](saas/gotenberg-pdf.json)<br>`hlab-saas-gotenberg` | Custom (Homelab) | `paperless-gotenberg:9464/metrics` | `metrics`, `saas`, `custom`, `draft` |
| [**`Logs (Loki)`**](logs/README.md)<br>`hlab-folder-logs` | **Loki — Security & Ingress Logs** | [`logs/loki-security-ingress.json`](logs/loki-security-ingress.json)<br>`hlab-logs-security-ingress` | Custom (Homelab) | Grafana Loki 3.7 | `logs`, `security`, `edge`, `custom`, `production`, `svc:traefik`, `svc:authentik` |
| [**`Logs (Loki)`**](logs/README.md)<br>`hlab-folder-logs` | **Loki — Platform & Host Logs** | [`logs/loki-platform-host.json`](logs/loki-platform-host.json)<br>`hlab-logs-platform-host` | Custom (Homelab) | Grafana Loki 3.7 | `logs`, `hardware`, `compute`, `custom`, `production`, `svc:host` |
| [**`Traces (Tempo)`**](traces/README.md)<br>`hlab-folder-traces` | **Tempo — Traefik Distributed Traces** | [`traces/tempo-traefik-traces.json`](traces/tempo-traefik-traces.json)<br>`hlab-traces-traefik` | Custom (Homelab) | Tempo + Loki + Mimir | `traces`, `edge`, `network`, `custom`, `production`, `svc:traefik` |
| [**`Traces (Tempo)`**](traces/README.md)<br>`hlab-folder-traces` | **Tempo — Authentik Distributed Traces** | [`traces/tempo-authentik-traces.json`](traces/tempo-authentik-traces.json)<br>`hlab-traces-authentik` | Custom (Homelab) | Tempo + Loki + Mimir | `traces`, `iam`, `security`, `custom`, `production`, `svc:authentik` |

---

## Folder Guides

Per-folder notes, variables, upstream sources, and backend guardrails live in each folder's `README.md` (also shown inline in Grafana 13.4):

- [**`network/README.md` — `Network & Security`**](network/README.md): **Traefik**, **Authentik**, **CrowdSec**, **Technitium DNS**, **OpenWrt**, **Speedtest Tracker**, and **Uptime Kuma** (RED + Saturation & USE).
- [**`core/README.md` — `Core Platform`**](core/README.md): **PostgreSQL 18**, **RustFS S3** (OTLP → Mimir), **cAdvisor**, **Dockhand**, and **LGTM Observability** (USE methodology).
- [**`hardware/README.md` — `Hardware & Infrastructure`**](hardware/README.md): **Linux Host**, **OpenZFS**, and **PeaNUT** (USE methodology + Mimir collapsed-row guards).
- [**`home-assistant/README.md` — `Home Assistant`**](home-assistant/README.md): **Energy & Power**, **Climate & Environment**, **Device & Fleet Health**, **Occupancy & Activity**, and experimental **APC UPS** (universal auto-discovery, `draft` maturity).
- [**`saas/README.md` — `Self-Hosted Services`**](saas/README.md): **qui / qBittorrent**, **Vikunja**, and **Gotenberg**.
- [**`logs/README.md` — `Logs (Loki)`**](logs/README.md): **Security & Ingress Logs** (`trace_id` Derived Field) and **Platform & Host Logs** (`now-1h` LogQL guardrails).
- [**`traces/README.md` — `Traces (Tempo)`**](traces/README.md): **Traefik** and **Authentik** Distributed Traces (`metrics_generator` disabled, Alloy tail-sampling, span-only TraceQL).

---

## Git Sync & Manual Import

Dashboards and folder docs deploy via **Grafana 13.4 Git Sync** (`Administration → General → Provisioning`). For manual import during offline recovery:

1. Log into Grafana at `https://grafana.205hlab.com`.
2. Ensure the seven folders exist (`Network & Security`, `Core Platform`, `Hardware & Infrastructure`, `Home Assistant`, `Self-Hosted Services`, `Logs (Loki)`, `Traces (Tempo)`).
3. Click **New** > **Import** and upload the desired `.json` manifest (or extract its `.spec` if importing outside Git Sync), selecting **Prometheus (Mimir)** (`http://mimir:9009/prometheus`), **Loki** (`http://loki:3100`), or **Tempo** (`http://tempo:3200`).

---

## Access Control (Authentik OIDC)

Access is managed through **Authentik OpenID Connect**:

| Authentik Group | Grafana Role | Permissions |
| :--- | :--- | :--- |
| `grafana_admins` | **Admin** | Full control: create, edit, delete dashboards, manage datasources and plugins. |
| `grafana_editors` | **Editor** | Can edit existing dashboards, save custom panels, and adjust view ranges. |
| `grafana_viewers` | **Viewer** | Read-only access to view metrics and live dashboards without edit permissions. |
