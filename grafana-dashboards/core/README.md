# Core Platform Dashboards (`core/`)

> **Folder UID:** `hlab-folder-core` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.23 + RustFS Native OTLP

## Purpose & Scope

This folder holds metrics dashboards for `205hlab`'s core platform data and container runtime services: centralized PostgreSQL 18 ([`postgresql-database.json`](./postgresql-database.json)), **RustFS `1.1.0`** S3 object storage ([`rustfs-object-storage.json`](./rustfs-object-storage.json)), Docker cgroup resources ([`cadvisor-containers.json`](./cadvisor-containers.json)), and Dockhand GitOps & container management ([`dockhand-dashboard.json`](./dockhand-dashboard.json)).

Dashboards apply the **USE** framework to resource-bound services (`PostgreSQL 18`, `cAdvisor`, `RustFS`), with shared crosshairs (`Crosshair` / `graphTooltip: 1`), explicit units, and hidden datasource variables.

### Backend & Exporter Notes

- **RustFS `1.1.0` Native OTLP (`rustfs-object-storage.json`):** RustFS pushes OpenTelemetry metrics directly over `monitoring_network` to Mimir (`http://mimir:9009/otlp`), storing Mimir's own `mimir-blocks` bucket and Databasus/Restic backups on `BinPool/rustfs`. When evaluating drive health alerts, prefer `rustfs_cluster_erasure_set_online_drives_count` over `rustfs_system_drive_health` for full node-down visibility, and verify exact `rustfs_http_server_requests_total` labels on upgrades.

## Cross-Signal Navigation

```mermaid
flowchart LR
    RustFS["RustFS — S3 Object Storage<br/>(./rustfs-object-storage.json)"] -->|Storage Peers| ZFS["OpenZFS — Pools & ARC<br/>(../hardware/)"]
    RustFS -->|Platform Logs| HostLogs["Loki — Platform & Host Logs<br/>(../logs/)"]
    PG["PostgreSQL — Database Performance<br/>(./postgresql-database.json)"] -->|Platform Logs| HostLogs
    Dockhand["Dockhand — GitOps & Container Management<br/>(./dockhand-dashboard.json)"] -->|Compute Peers| cAdv["cAdvisor — Container Resources<br/>(./cadvisor-containers.json)"]
```

- **Storage & Database Logs:** Inspect filtered RustFS `warn`/`error` container logs, PG18 warnings, and Databasus S3 backup runs in [`Logs (Loki)`](../logs/).
- **Underlying Pool Health:** Pivot to [`OpenZFS — Pools & ARC Storage`](../hardware/zfs-storage.json) when diagnosing `BinPool/rustfs` disk latency.
- **Peer Dashboards:** Use each dashboard's dropdown (`Database Peers`, `Compute Peers`, `Storage Peers`) to switch to related metrics dashboards.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Key Metrics | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**PostgreSQL — Database Performance**](./postgresql-database.json) | `hlab-core-postgresql` | Mimir (`prometheus`) | Checksum failures, active connections, TPS, `pg_stat_io`, locks, WAL | `metrics`, `database`, `community-tuned`, `production` |
| [**RustFS — S3 Object Storage**](./rustfs-object-storage.json) | `hlab-core-rustfs` | Mimir (`prometheus`) | S3 capacity, bucket/object counts, API throughput, request latency (OTLP → Mimir) | `metrics`, `storage`, `community-tuned`, `production` |
| [**cAdvisor — Container Resources**](./cadvisor-containers.json) | `hlab-core-cadvisor` | Mimir (`prometheus`) | CPU throttling, RSS/working set %, OOM/restarts, container blkio/net | `metrics`, `compute`, `community-tuned`, `production` |
| [**Dockhand — GitOps & Container Management**](./dockhand-dashboard.json) | `hlab-core-dockhand` | Mimir (`prometheus`) | Online envs, container states/health, updates, Trivy vulnerabilities, Hawser agents, Node.js runtime | `metrics`, `compute`, `community-tuned`, `production` |
| [**LGTM — Observability Pipeline**](./lgtm-observability.json) | `hlab-core-lgtm` | Mimir (`prometheus`) | Alloy/Mimir/Loki/Tempo/Grafana health, ingestion rates, drops/429s, RSS & CPU | `metrics`, `compute`, `custom`, `draft` |

## Dashboard Variables

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_PROMETHEUS` / `$DS` | `datasource` (`prometheus`) | Hidden (`hideVariable` / `2`) | Resolves dynamically to Mimir 3.2 without hardcoded UIDs |
| `$instance` / `$job` / `$database` | `query` | Visible | Matches Alloy scrape labels (`postgres-exporter`, `cadvisor`) and PG18 database names |
| `$env` | `query` | Visible | Matches Dockhand environment labels (e.g., Ubuntu Server, HAOS Hawser) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`postgresql-database.json`](./postgresql-database.json) | `nbari/pg_exporter` (`0.22.4`) | Wrapped into `dashboard.grafana.app/v1`, checksum/IO telemetry, hidden `$DS_PROMETHEUS` |
| [`rustfs-object-storage.json`](./rustfs-object-storage.json) | RustFS Overview (ID `25751`) | Removed spaces from filename & trailing space in title, hidden `$DS`, set `Crosshair` cursor sync |
| [`cadvisor-containers.json`](./cadvisor-containers.json) | `y0nei`'s cAdvisor dashboard (ID `19724`) | Stripped author prefix & upstream tags, standardized UID/links for container limit auditing |
| [`dockhand-dashboard.json`](./dockhand-dashboard.json) | [`BastienWolf/Grafana-Dockhand-Prometheus`](https://github.com/BastienWolf/Grafana-Dockhand-Prometheus) | Translated French → English, wrapped into `dashboard.grafana.app/v1`, stripped row emojis, collapsed lower rows, hidden `$DS_PROMETHEUS`, standardized UID/tags/links |

## Operational Runbooks & ADRs

- [**ADR-001: Centralized PostgreSQL 18**](../../docs/adr/ADR-001-centralized-postgresql-18.md) · [**ADR-004: Dockhand GitOps**](../../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md) · [**ADR-009: Centralized RustFS S3 Object Storage**](../../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md) · [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: Disaster Recovery**](../../docs/runbooks/disaster-recovery.md)
- [**Runbook: Stack Upgrade & Rollback**](../../docs/runbooks/stack-upgrade-and-rollback.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels (Grafana Git Sync does not manage them and deletes/recreates remove unbacked alert rules).
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-core-*`) as immutable once synced.
3. Omit `spec.id`, `spec.uid`, `spec.version`, and folder annotations (`grafana.app/folder`) from committed manifests.
