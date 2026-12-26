# Self-Hosted Services Dashboards (`saas/`)

> **Folder UID:** `hlab-folder-saas` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder holds metrics dashboards for household self-hosted applications (currently **qui / qBittorrent**: [`qui-qbittorrent.json`](./qui-qbittorrent.json)). Core infrastructure storage (`RustFS S3`) lives in [`core/`](../core/).

### Backend & Exporter Notes

- **qui / qBittorrent (`qui-qbittorrent.json`):** Grafana Alloy scrapes `qui:9074/metrics` on `monitoring_network` to track active torrents, upload/download throughput, and share ratios through the Gluetun WireGuard VPN tunnel.

## Cross-Signal Navigation

```mermaid
flowchart LR
    Qui["qui — qBittorrent Transfer & Yield<br/>(./qui-qbittorrent.json)"] -->|Container Limits| cAdv["cAdvisor — Container Resources<br/>(../core/)"]
```

- **Container Limits:** Pivot to [`cAdvisor — Container Resources`](../core/cadvisor-containers.json) when checking memory or CPU limits on media/download containers.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Key Metrics | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**qui — qBittorrent Transfer & Yield**](./qui-qbittorrent.json) | `hlab-saas-qui` | Mimir (`prometheus`) | Active/seeding torrent counts, download/upload rates, ratio, session yield | `metrics`, `saas`, `community-tuned`, `production` |

## Dashboard Variables

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$instance_name` | `query` | Visible | Filters `qui:9074` scrape targets in [`qui-qbittorrent.json`](./qui-qbittorrent.json) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`qui-qbittorrent.json`](./qui-qbittorrent.json) | qui — qBittorrent Monitor (ID `25141`) | Normalized filename/title/UID (`hlab-saas-qui`) and bounded tags |

## Operational Runbooks & ADRs

- [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: Stack Upgrade & Rollback**](../../docs/runbooks/stack-upgrade-and-rollback.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-saas-*`) as immutable once synced.
