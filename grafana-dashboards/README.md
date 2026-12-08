# Grafana Dashboards — Production Observability & Telemetry

[![Grafana](https://img.shields.io/badge/Grafana-13.3.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com)
[![Dashboards](https://img.shields.io/badge/Dashboards-18%20Production-orange?style=for-the-badge)](https://github.com/Dr20Ervin/205hlab/tree/main/grafana-dashboards)
[![Folders](https://img.shields.io/badge/Grafana%20Folders-5%20Managed-blue?style=for-the-badge)](#-grafana-folder-organization)
[![Metrics](https://img.shields.io/badge/Data%20Source-Grafana%20Mimir%203.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/mimir/)
[![Logs](https://img.shields.io/badge/Logs-Grafana%20Loki%203.7-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/loki/)
[![Traces](https://img.shields.io/badge/Traces-Grafana%20Tempo%203.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../compose/tempo/)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../compose/authentik/)

This directory houses the version-controlled JSON exports of the **18 production Grafana dashboards** powering the observability stack for `205hlab`.

Dashboards in this homelab are managed and imported directly within the Grafana web interface. Some were built from scratch for custom homelab telemetry, while others are community-created dashboards modified, tuned, and tailored to match the specific Prometheus metrics, labels, and hardware layout of this server.

The JSON files stored in this repository serve as a version-controlled backup and disaster-recovery archive synced automatically into Grafana 13 via **Git Sync** (`dashboard.grafana.app/v1` and `dashboard.grafana.app/v2` schemas).

---

## 🏗️ Observability Architecture

```mermaid
flowchart TD
    subgraph DataSources["Telemetry Sources & Exporters"]
        NodeExp["node-exporter (:9100)\nHost CPU, RAM, Network"]
        cAdv["cadvisor (:8080)\nContainer Cgroups & Limits"]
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
        subgraph F1["📁 205hlab - Core"]
            CoreD["authentik · CrowdSec Metrics · PostgreSQL Database · Speedtest Tracker\nTechnitium DNS Exporter · Traefik Standalone · y0nei's cAdvisor"]
        end
        subgraph F2["📁 205hlab - Hardware"]
            HardD["APC UPS Dashboard · Node Exporter Full\nOpenWRT · PeaNUT Grafana · ZFS / Overview"]
        end
        subgraph F3["📁 205hlab - SaaS"]
            SaasD["Qui overview · RustFS Overview"]
        end
        subgraph F4["📁 205hlab - Logs"]
            LogsD["Security & Ingress Logs · Platform & Host Logs"]
        end
        subgraph F5["📁 205hlab - Traces"]
            TracesD["Traefik Traces & Ingress Logs · Authentik Traces & Identity Logs"]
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

## 📁 Grafana Folder Organization & Master Inventory

In the Grafana interface, dashboards are organized into five dedicated folders: **`205hlab - Core`**, **`205hlab - Hardware`**, **`205hlab - SaaS`**, **`205hlab - Logs`**, and **`205hlab - Traces`**.

| Grafana Folder | Dashboard Name (in UI) | File Path | Provenance | Telemetry Source | Key Indicators |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`205hlab - Core`** | **authentik** | [`core/authentik.json`](core/authentik.json) | Community (Tuned) | Authentik `/metrics` | Task errors, worker throughput, stage execution latency, active logins |
| **`205hlab - Core`** | **CrowdSec Metrics** | [`core/crowdsec.json`](core/crowdsec.json) | Community (ID 21419, Tuned) | `crowdsec (:6060)` | Raw/parsed/whitelisted lines, bucket instantiations & overflows, LAPI bouncer & machine metrics, active decisions |
| **`205hlab - Core`** | **PostgreSQL Database** | [`core/postgresql-dashboard.json`](core/postgresql-dashboard.json) | Community (`nbari/pg_exporter`) | `nbari/pg_exporter` (`:9187`) | Data checksums canary, `pg_stat_io`, `pg_stat_statements` top queries, idle connection age, checkpoints, WAL, vacuum horizon |
| **`205hlab - Core`** | **Speedtest Tracker** | [`core/speedtest-tracker.json`](core/speedtest-tracker.json) | Custom / Modified | `speedtest-tracker` | WAN download/upload trends, ping latency, jitter, historical test runs |
| **`205hlab - Core`** | **Technitium DNS Exporter** | [`core/technitium-dns-dashboard.json`](core/technitium-dns-dashboard.json) | Community (Tuned) | `technitium-exporter` | Total query throughput, blocked malware/ad domains, cache hits, upstream latency |
| **`205hlab - Core`** | **Traefik Standalone Dashboard** | [`core/traefik.json`](core/traefik.json) | Official (Modified) | Traefik v3 (:9090) | Total HTTP requests, status codes (2xx/4xx/5xx), router latencies, config reloads |
| **`205hlab - Core`** | **y0nei's cAdvisor dashboard** | [`core/cadvisor-dashboard.json`](core/cadvisor-dashboard.json) | Community (Customized) | `cadvisor:latest` | Per-container CPU throttling, memory RSS/cache, network I/O, OOM killer events |
| **`205hlab - Hardware`** | **APC UPS Dashboard** | [`hardware/apc-ups.json`](hardware/apc-ups.json) | Custom (Homelab) | Home Assistant (HAOS) | Battery charge percentage, input line voltage, real-time power load, runtime remaining |
| **`205hlab - Hardware`** | **Node Exporter Full** | [`hardware/node-exporter-full.json`](hardware/node-exporter-full.json) | Community (Tuned) | `node-exporter:v1.13.1` | Bare-metal host CPU states, RAM breakdown, disk IOPS, TCP socket states, network rx/tx |
| **`205hlab - Hardware`** | **OpenWRT** | [`hardware/openwrt.json`](hardware/openwrt.json) | Community (Adapted) | OpenWrt router exporter | Router CPU/RAM load, WAN/LAN interface throughput, NAT connection tracking table |
| **`205hlab - Hardware`** | **PeaNUT Grafana** | [`hardware/PeaNUT Grafana.json`](hardware/PeaNUT%20Grafana.json) | Custom / Community | `peanut:8080/api/v1/metrics` | APC Back-UPS charge, runtime remaining, input/output voltage, real-time load |
| **`205hlab - Hardware`** | **ZFS / Overview** | [`hardware/zfs.json`](hardware/zfs.json) | Community (Adapted) | `node-exporter` / `zfs_exporter` | OpenZFS pool health, ARC size and hit ratio, dataset compression, vdev error counts |
| **`205hlab - SaaS`** | **Qui overview** | [`saas/qui-overview.json`](saas/qui-overview.json) | Custom / Modified | qui / qBittorrent | Active torrent counts, upload/download bandwidth, tracker status, session data |
| **`205hlab - SaaS`** | **RustFS Overview** | [`saas/RustFS Overview.json`](saas/RustFS%20Overview.json) | Official (Adapted) | RustFS OTLP → Mimir | S3 storage capacity, bucket/object counts, API throughput, request latency |
| **`205hlab - Logs`** | **Security & Ingress Logs** | [`logs/loki-security-ingress-logs.json`](logs/loki-security-ingress-logs.json) | Custom (Homelab) | Grafana Loki (`${DS_LOKI}`) | Traefik JSON access logs (`4xx`/`5xx`, top routers/IPs), CrowdSec bans, Authentik auth/worker errors |
| **`205hlab - Logs`** | **Platform & Host Logs** | [`logs/loki-platform-host-logs.json`](logs/loki-platform-host-logs.json) | Custom (Homelab) | Grafana Loki (`${DS_LOKI}`) | PostgreSQL 18 warnings/errors, Databasus + verifier backups, RustFS errors, Ubuntu `journald` |
| **`205hlab - Traces`** | **Traefik Traces & Ingress Logs** | [`traces/traefik-traces.json`](traces/traefik-traces.json) | Custom (Homelab) | Tempo + Loki + Mimir | Slow/error Traefik traces, connected `Traefik → Authentik` waterfalls, edge RPS, correlated `trace_id` JSON logs |
| **`205hlab - Traces`** | **Authentik Traces & Identity Logs** | [`traces/authentik-traces.json`](traces/authentik-traces.json) | Custom (Homelab) | Tempo + Loki + Mimir | Slow/error Authentik + PostgreSQL spans, ForwardAuth/OIDC waterfalls, `authentik-server`/`worker` logs |

---

## 🔍 Category Deep-Dive

### 1. `205hlab - Core` (Core Infrastructure & Application Services)

- **`authentik`**: Identity provider operational telemetry. Monitors background worker task queues, certificate expiration alerts, authentication flow durations, and token issuance.
- **`CrowdSec Metrics`**: Behavioral IPS & LAPI telemetry (`crowdsec:6060`). Tracks acquisition read/parse/whitelist throughput, leaky-bucket scenario instantiations (`cs_bucket_instantiation_total` for CrowdSec v1.7+) and overflows, bouncer/machine LAPI call patterns, and active remediation decisions.
- **`PostgreSQL Database`**: Central relational database health powered by `nbari/pg_exporter`. Monitors connection pools and idle age buckets across the 12+ application databases sharing the central PostgreSQL 18 instance, page-level `--data-checksums` failures, `pg_stat_io` backend I/O, checkpoints/WAL, vacuum horizon blockers, and `pg_stat_statements` slow queries.
- **`Speedtest Tracker`**: Audits 24/7 ISP performance. Visualizes automated Speedtest CLI runs scheduled every 3 hours (`23 */3 * * *`), isolating residential bandwidth degradation from internal streaming consumption.
- **`Technitium DNS Exporter`**: Dual-instance DNS telemetry across primary (Ubuntu Server) and auxiliary (HAOS) resolvers. Monitors query rates, DNSSEC validation, blocklist efficiency, and upstream forwarder response times.
- **`Traefik Standalone Dashboard`**: Edge reverse proxy analytics. Tracks TLS handshake performance, ForwardAuth middleware latency, Cloudflare proxy IP headers, and per-service request distribution.
- **`y0nei's cAdvisor dashboard`**: Granular visibility into Docker container behavior. Essential for verifying that containers stay within their configured cgroup memory limits (`deploy.resources.limits.memory`) without triggering kernel Out-Of-Memory (OOM) killer events.

### 2. `205hlab - Hardware` (Host, Power & Perimeter Devices)

- **`APC UPS Dashboard`**: Physical power reliability. Ingests telemetry from the APC Back-UPS unit via Home Assistant's Prometheus integration, alerting to utility power outages, voltage dips, and battery health degradation.
- **`Node Exporter Full`**: Exhaustive bare-metal host monitoring for the Ubuntu Server host. Tracks CPU states (user, system, iowait), physical disk queues, network interface drops, and system thermal sensors.
- **`OpenWRT`**: Network gateway telemetry from the custom-flashed Xiaomi Redmi Router AX6S. Tracks router CPU load, NAT translation table occupancy, and per-VLAN interface bandwidth.
- **`PeaNUT Grafana`**: Direct NUT exporter telemetry (`peanut:8080/api/v1/metrics`) tracking APC Back-UPS charge, runtime remaining, input/output voltage, and wattage load.
- **`ZFS / Overview`**: OpenZFS storage integrity. Provides real-time visibility into the Adaptive Replacement Cache (ARC), L2ARC SSD hit rates, dirty data syncs, and scrub schedules across the media and persistent storage pools.

### 3. `205hlab - SaaS` (Household & Media Services)

- **`Qui overview`**: BitTorrent client metrics. Tracks transfer rates for qBittorrent operating inside the Gluetun WireGuard tunnel, validating that network traffic strictly routes through the VPN interface without residential IP leakage.
- **`RustFS Overview`**: S3 object storage telemetry shipped natively via RustFS OTLP into Grafana Mimir, tracking storage capacity, bucket/object counts, and API throughput/latency.

### 4. `205hlab - Logs` (Centralized Loki & Alloy Telemetry)

- **`Security & Ingress Logs`**: Centralized LogQL dashboard parsing Traefik JSON access logs at query time (`| json`) alongside CrowdSec behavioral IPS decisions and Authentik server/worker errors.
- **`Platform & Host Logs`**: Centralized LogQL dashboard surfacing PostgreSQL 18 diagnostics, Databasus + `databasus-verifier` backup verification logs, filtered RustFS warnings/errors, and curated Ubuntu `journald` events (`ssh`/`sudo`/`docker`/`zfs`/`nut`/`kernel`).

### 5. `205hlab - Traces` (Distributed OTLP Traces & Short-Term Logs)

- **`Traefik Traces & Ingress Logs`**: Correlates Traefik `v3.8.0` TraceQL queries (slow traces, `4xx`/`5xx`/error spans, connected `Traefik → Authentik` waterfalls) with Mimir request/ingestion KPIs and live Loki access logs featuring clickable `trace_id` links into Tempo.
- **`Authentik Traces & Identity Logs`**: Pairs Authentik `2026.11.0` Django/ASGI/PostgreSQL TraceQL tables (errors, slow queries, ForwardAuth/OIDC waterfalls) with target health stats and live Loki logs for `authentik-server` and `authentik-worker`.

---

## 📥 Manual Dashboard Import & Disaster Recovery Workflow

Dashboards are imported and managed manually via the Grafana web interface. If migrating to a new host or rebuilding Grafana:

1. Log into Grafana at `https://grafana.205hlab.com`.
2. Ensure the five folders exist in Grafana:
   - Go to **Dashboards** > click **New** > **New folder**:
     - Create `205hlab - Core`
     - Create `205hlab - Hardware`
     - Create `205hlab - SaaS`
     - Create `205hlab - Logs`
     - Create `205hlab - Traces`
3. Click **New** > **Import**.
4. Click **Upload dashboard JSON file** and select the desired `.json` file from this directory:
   - Files in `core/` $\rightarrow$ select folder **`205hlab - Core`**
   - Files in `hardware/` $\rightarrow$ select folder **`205hlab - Hardware`**
   - Files in `saas/` $\rightarrow$ select folder **`205hlab - SaaS`**
   - Files in `logs/` $\rightarrow$ select folder **`205hlab - Logs`**
   - Files in `traces/` $\rightarrow$ select folder **`205hlab - Traces`**
5. Select the **Prometheus (Mimir)** (`http://mimir:9009/prometheus`), **Loki** (`http://loki:3100`), or **Tempo** (`http://tempo:3200`) data sources when prompted.
6. Click **Import**.

---

## 🔐 Access Control & Role-Based Access Control (RBAC)

Dashboards are access-controlled via **Authentik OpenID Connect**:

| Authentik Group | Grafana Role | Permissions |
| :--- | :--- | :--- |
| `grafana_admins` | **Admin** | Full control: create, edit, delete dashboards, manage datasources and plugins. |
| `grafana_editors` | **Editor** | Can edit existing dashboards, save custom panels, and adjust view ranges. |
| `grafana_viewers` | **Viewer** | Read-only access to view metrics and live dashboards without edit permissions. |
