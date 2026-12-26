# Core Platform Dashboards (`core/`)

> **Folder UID:** `hlab-folder-core` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder holds metrics dashboards for `205hlab`'s core platform services: reverse proxy ingress ([`traefik-ingress.json`](./traefik-ingress.json)), intrusion prevention ([`crowdsec-security.json`](./crowdsec-security.json)), identity & access ([`authentik-overview.json`](./authentik-overview.json)), split-horizon DNS ([`technitium-dns.json`](./technitium-dns.json)), centralized PostgreSQL 18 ([`postgresql-database.json`](./postgresql-database.json)), Docker cgroup resources ([`cadvisor-containers.json`](./cadvisor-containers.json)), Dockhand GitOps & container management ([`dockhand-dashboard.json`](./dockhand-dashboard.json)), and WAN performance ([`speedtest-wan.json`](./speedtest-wan.json)).

Dashboards use **RED + Saturation** for request-driven services (`Traefik`, `Authentik`, `Technitium`, `CrowdSec`) and **USE** for resource-bound services (`PostgreSQL 18`, `cAdvisor`), with shared crosshairs (`Crosshair` / `graphTooltip: 1`), explicit units, and hidden datasource variables.

## Cross-Signal Navigation

```mermaid
flowchart LR
    TraefikM["Traefik — Edge Ingress<br/>(./traefik-ingress.json)"] -->|svc:traefik| SecLogs["Loki — Security & Ingress Logs<br/>(../logs/)"]
    AuthentikM["Authentik — Identity & Access<br/>(./authentik-overview.json)"] -->|svc:authentik| SecLogs
    SecLogs -->|trace_id Derived Field| TempoT["Traces (Tempo)<br/>(../traces/)"]
    TraefikM -->|svc:traefik| TempoT
    AuthentikM -->|svc:authentik| TempoT
```

- **Metrics to Logs:** Jump to [`Logs (Loki)`](../logs/) via the top-bar `Traefik LGTM` (`svc:traefik`) or `Authentik LGTM` (`svc:authentik`) dropdowns to inspect edge/auth logs within the active time window.
- **Metrics to Traces:** Jump to [`Traces (Tempo)`](../traces/) to inspect tail-sampled OTLP `Traefik → Authentik → PostgreSQL` waterfalls.
- **Peer Dashboards:** Use each dashboard's dropdown (`Edge Peers`, `Security Peers`, `Network Peers`, `Database Peers`, `Compute Peers`) to jump to related metrics dashboards.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Key Metrics | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Traefik — Edge Ingress**](./traefik-ingress.json) | `hlab-core-traefik` | Mimir (`prometheus`) | RPS, 2xx/4xx/5xx error %, router latency, TLS cert expiry, open conns | `metrics`, `edge`, `network`, `community-tuned`, `production`, `svc:traefik` |
| [**Authentik — Identity & Access**](./authentik-overview.json) | `hlab-core-authentik` | Mimir (`prometheus`) | Auth/flow latency, outpost health, policy timing, task errors | `metrics`, `iam`, `security`, `community-tuned`, `production`, `svc:authentik` |
| [**CrowdSec — Intrusion Prevention**](./crowdsec-security.json) | `hlab-core-crowdsec` | Mimir (`prometheus`) | Active bans/decisions, parser throughput, bucket overflows, LAPI calls | `metrics`, `security`, `edge`, `community-tuned`, `production` |
| [**Technitium — DNS Resolution**](./technitium-dns.json) | `hlab-core-technitium-dns` | Mimir (`prometheus`) | QPS, cache hit %, blocklist yield, `SERVFAIL`/`REFUSED` rates | `metrics`, `network`, `security`, `community-tuned`, `production` |
| [**PostgreSQL — Database Performance**](./postgresql-database.json) | `hlab-core-postgresql` | Mimir (`prometheus`) | Checksum failures, active connections, TPS, `pg_stat_io`, locks, WAL | `metrics`, `database`, `community-tuned`, `production` |
| [**cAdvisor — Container Resources**](./cadvisor-containers.json) | `hlab-core-cadvisor` | Mimir (`prometheus`) | CPU throttling, RSS/working set %, OOM/restarts, container blkio/net | `metrics`, `compute`, `community-tuned`, `production` |
| [**Dockhand — GitOps & Container Management**](./dockhand-dashboard.json) | `hlab-core-dockhand` | Mimir (`prometheus`) | Online envs, container states/health, updates, Trivy vulnerabilities, Hawser agents, Node.js runtime | `metrics`, `compute`, `community-tuned`, `production` |
| [**Speedtest Tracker — WAN Telemetry**](./speedtest-wan.json) | `hlab-core-speedtest` | Mimir (`prometheus`) | 3-hour scheduled ISP download/upload Mbps, ping latency, jitter | `metrics`, `network`, `community-tuned`, `production` |

## Dashboard Variables

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_PROMETHEUS` / `$datasource` | `datasource` (`prometheus`) | Hidden (`hideVariable` / `2`) | Resolves dynamically to Mimir 3.2 without hardcoded UIDs |
| `$instance` / `$server` / `$namespace` | `query` | Visible | Matches Alloy scrape labels (`authentik`, `crowdsec`, `postgres-exporter`, `technitium`, `cadvisor`) |
| `$service` / `$entrypoint` | `query` | Visible | Matches Traefik service & entrypoint labels shared with ingress logs |
| `$env` | `query` | Visible | Matches Dockhand environment labels (e.g., Ubuntu Server, HAOS Hawser) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`traefik-ingress.json`](./traefik-ingress.json) | Official Traefik Standalone (ID `17346`) | Normalized title/UID, hidden `$DS_PROMETHEUS`, added `svc:traefik` & `Edge Peers` links |
| [`authentik-overview.json`](./authentik-overview.json) | Community Authentik (ID `23043`) | Tuned for Authentik `:9300` scrapes, wired `svc:authentik` LGTM cross-navigation |
| [`crowdsec-security.json`](./crowdsec-security.json) | CrowdSec Metrics (ID `21419`) | Tuned for CrowdSec v1.7+ (`cs_bucket_instantiation_total`), `vector(0)` fallbacks, fixed LAPI columns |
| [`postgresql-database.json`](./postgresql-database.json) | `nbari/pg_exporter` (`0.22.4`) | Wrapped into `dashboard.grafana.app/v1`, checksum/IO telemetry, hidden `$DS_PROMETHEUS` |
| [`cadvisor-containers.json`](./cadvisor-containers.json) | `y0nei`'s cAdvisor dashboard (ID `19724`) | Stripped author prefix & upstream tags, standardized UID/links for container limit auditing |
| [`dockhand-dashboard.json`](./dockhand-dashboard.json) | [`BastienWolf/Grafana-Dockhand-Prometheus`](https://github.com/BastienWolf/Grafana-Dockhand-Prometheus) | Translated French → English, wrapped into `dashboard.grafana.app/v1`, stripped row emojis, collapsed lower rows, hidden `$DS_PROMETHEUS`, standardized UID/tags/links |
| [`technitium-dns.json`](./technitium-dns.json) | Community Technitium DNS | Aligned dual-node scrape labels (primary + HAOS Catalog replica) |
| [`speedtest-wan.json`](./speedtest-wan.json) | Speedtest Tracker (ID `24608`) | Retained `now-30d` macro view matching 3-hour test cadence (`23 */3 * * *`) |

## Operational Runbooks & ADRs

- [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md) · [**ADR-001: Centralized PostgreSQL 18**](../../docs/adr/ADR-001-centralized-postgresql-18.md) · [**ADR-002: Unified Authentik IAM**](../../docs/adr/ADR-002-authentik-unified-iam.md) · [**ADR-004: Dockhand GitOps**](../../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)
- [**Runbook: IAM & Ingress Recovery**](../../docs/runbooks/iam-and-ingress-recovery.md)
- [**Runbook: DNS Failover & Sync**](../../docs/runbooks/dns-failover-and-sync.md)
- [**Runbook: Disaster Recovery**](../../docs/runbooks/disaster-recovery.md)
- [**Runbook: Stack Upgrade & Rollback**](../../docs/runbooks/stack-upgrade-and-rollback.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels (Grafana Git Sync does not manage them and deletes/recreates remove unbacked alert rules).
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-core-*`) as immutable once synced.
3. Omit `spec.id`, `spec.uid`, `spec.version`, and folder annotations (`grafana.app/folder`) from committed manifests.
