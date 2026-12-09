# Self-Hosted Services Dashboards (`saas/`)

> **Folder UID:** `hlab-folder-saas` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22 + RustFS Native OTLP

## Purpose & Scope

This folder hosts operational dashboards for `205hlab`'s stateful self-hosted application workloads and S3 storage layer: **RustFS `1.0.5`** object storage ([`rustfs-object-storage.json`](./rustfs-object-storage.json)) and **qui / qBittorrent** transfer telemetry ([`qui-qbittorrent.json`](./qui-qbittorrent.json)).

### Backend & Exporter Notes

- **RustFS `1.0.5` Native OTLP (`rustfs-object-storage.json`):** RustFS pushes OpenTelemetry metrics directly over `monitoring_network` to Mimir (`http://mimir:9009/otlp`), storing Mimir's own `mimir-blocks` bucket and Databasus/Restic backups on `BinPool/rustfs`. When evaluating drive health alerts, prefer `rustfs_cluster_erasure_set_online_drives_count` over `rustfs_system_drive_health` for full node-down visibility, and verify exact `rustfs_http_server_requests_total` labels on upgrades.
- **qui / qBittorrent (`qui-qbittorrent.json`):** Grafana Alloy scrapes `qui:9074/metrics` on `monitoring_network` to track active torrents, upload/download throughput, and share ratios through the Gluetun WireGuard VPN tunnel.

## Triage & Cross-Signal Navigation

```mermaid
flowchart LR
    RustFS["RustFS — S3 Object Storage<br/>(./rustfs-object-storage.json)"] -->|Storage Peers| ZFS["OpenZFS — Pools & ARC<br/>(../hardware/)"]
    RustFS -->|Platform Logs| HostLogs["Loki — Platform & Host Logs<br/>(../logs/)"]
    Qui["qui — qBittorrent Transfer & Yield<br/>(./qui-qbittorrent.json)"] -->|Container Limits| cAdv["cAdvisor — Container Resources<br/>(../core/)"]
```

- **Storage Logs:** Inspect filtered RustFS `warn`/`error` container logs and Databasus S3 backup runs in [`Logs (Loki)`](../logs/).
- **Underlying Pool Health:** Pivot to [`OpenZFS — Pools & ARC Storage`](../hardware/zfs-storage.json) via `Platform` / `Hardware` folders when diagnosing `BinPool/rustfs` disk latency.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.3 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Primary SLIs / Signals | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**RustFS — S3 Object Storage**](./rustfs-object-storage.json) | `hlab-saas-rustfs` | Mimir (`prometheus`) | S3 capacity, bucket/object counts, API throughput, request latency (OTLP → Mimir) | `metrics`, `saas`, `storage`, `community-tuned`, `production` |
| [**qui — qBittorrent Transfer & Yield**](./qui-qbittorrent.json) | `hlab-saas-qui` | Mimir (`prometheus`) | Active/seeding torrent counts, download/upload rates, ratio, session yield | `metrics`, `saas`, `community-tuned`, `production` |

## Variable Contracts

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS` | `datasource` (`prometheus`) | Hidden (`hideVariable`) | Resolves dynamically to Mimir 3.2 in [`rustfs-object-storage.json`](./rustfs-object-storage.json) |
| `$instance_name` | `query` | Visible | Filters `qui:9074` scrape targets in [`qui-qbittorrent.json`](./qui-qbittorrent.json) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`rustfs-object-storage.json`](./rustfs-object-storage.json) | RustFS Overview (ID `25751`) | Removed spaces from filename & trailing space in title, hidden `$DS`, set `Crosshair` cursor sync |
| [`qui-qbittorrent.json`](./qui-qbittorrent.json) | qui — qBittorrent Monitor (ID `25141`) | Normalized filename/title/UID (`hlab-saas-qui`) and bounded tags |

## Operational Runbooks & ADRs

- [**ADR-009: Centralized RustFS S3 Object Storage**](../../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md) · [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: Disaster Recovery**](../../docs/runbooks/disaster-recovery.md)
- [**Runbook: Stack Upgrade & Rollback**](../../docs/runbooks/stack-upgrade-and-rollback.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-saas-*`) as immutable once synced.
