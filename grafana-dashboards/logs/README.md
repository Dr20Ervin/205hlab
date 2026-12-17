# Logs (Loki) Dashboards (`logs/`)

> **Folder UID:** `hlab-folder-logs` · **Primary Backend:** Grafana Loki 3.7.11 (`14d` local SSD, RAM `tmpfs` WAL) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder houses curated LogQL dashboards backed by **Grafana Loki 3.7** ([ADR-010](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md)): edge security and access telemetry ([`loki-security-ingress.json`](./loki-security-ingress.json)) alongside relational database, S3, backup, and Ubuntu host `journald` logs ([`loki-platform-host.json`](./loki-platform-host.json)).

### Loki Storage, Query & Correlation Guardrails

- **SSD & Acoustic Budget:** Loki stores **14 days (`336h`)** of `TSDB v13` chunks strictly on `/srv/loki-data` (SSD) with a RAM `tmpfs` WAL (`/wal`) and opt-in container filtering (`loki.enable=true`, plus RustFS filtered to `warn`/`error`+), keeping `BinPool` enterprise HDDs silent.
- **Default Time Window (`now-1h`):** Loki creates one index file per day; keeping dashboards defaulted to `now-1h` minimizes index scan overhead during routine triage.
- **Left-to-Right LogQL Ordering:** Pipelines follow `specific stream labels ({job=..., level=...})` → `substring filters (|= / !=)` → `regex (|~)` → `| json` parser so unparsed lines drop as early as possible.
- **Loki → Tempo Derived Field:** The Loki datasource parses `"trace_id":"([0-9a-f]{32})"` to render one-click jumps directly into **Grafana Tempo 3.1** trace waterfalls.

## Triage & Cross-Signal Navigation

```mermaid
flowchart LR
    SecLogs["Loki — Security & Ingress Logs<br/>(./loki-security-ingress.json)"] -->|trace_id Derived Field| TempoTraefik["Tempo — Traefik Traces<br/>(../traces/)"]
    SecLogs -->|svc:traefik / svc:authentik| CoreMetrics["Core Platform Metrics<br/>(../core/)"]
    HostLogs["Loki — Platform & Host Logs<br/>(./loki-platform-host.json)"] -->|svc:host| HwMetrics["Hardware & Storage Metrics<br/>(../hardware/)"]
```

- **Logs to Traces:** Expand any Traefik JSON access log in [`loki-security-ingress.json`](./loki-security-ingress.json) and click the **`tempo`** button next to `trace_id` to inspect its distributed waterfall in [`Traces (Tempo)`](../traces/).
- **Logs to Metrics:** Use `Traefik LGTM`, `Authentik LGTM`, or `Host LGTM` in the dashboard top bar to pivot back to Mimir time-series dashboards.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Primary SLIs / Signals | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Loki — Cloudflare Edge & Workers Logs**](./loki-cloudflare-edge.json) | `hlab-logs-cloudflare-edge` | Loki (`loki`) | Cloudflare OTLP log streams, errors/warnings, traced events (`trace_id`), level volume | `logs`, `security`, `edge`, `custom`, `production`, `svc:cloudflare` |
| [**Loki — Security & Ingress Logs**](./loki-security-ingress.json) | `hlab-logs-security-ingress` | Loki (`loki`) | Traefik JSON access logs (`4xx`/`5xx`, routers, client IPs, `trace_id`), CrowdSec bans, Authentik errors | `logs`, `security`, `edge`, `custom`, `production`, `svc:traefik`, `svc:authentik` |
| [**Loki — Platform & Host Logs**](./loki-platform-host.json) | `hlab-logs-platform-host` | Loki (`loki`) | PG18 warnings, Databasus + `databasus-verifier`, RustFS `warn`/`error`, Ubuntu `journald` | `logs`, `hardware`, `compute`, `custom`, `production`, `svc:host` |

## Variable Contracts

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_LOKI` | `datasource` (`loki`) | Hidden (`2`) | Resolves dynamically to Loki 3.7 without hardcoded UIDs |
| `$level` | `custom` | Visible | Filters normalized Alloy log levels (`error`, `warn`, `info`) |
| `$service` | `query` | Visible | Filters opt-in container services in [`loki-platform-host.json`](./loki-platform-host.json) |
| `$router` / `$search` | `textbox` | Visible | Optional regex filters for Traefik `RouterName` and free-text line matching |

## Upstream Provenance & Customizations

| Dashboard | Provenance | Key `205hlab` Details |
| :--- | :--- | :--- |
| [`loki-security-ingress.json`](./loki-security-ingress.json) | Custom (`205hlab`) | Query-time `| json` parsing, excludes routine CrowdSec LAPI 200 keepalives & `/metrics` scrapes |
| [`loki-platform-host.json`](./loki-platform-host.json) | Custom (`205hlab`) | Enforces 5-label Loki cardinality budget across containers and curated `journald` units |

## Operational Runbooks & ADRs

- [**ADR-010: Centralized Loki & Alloy Logging**](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [**ADR-012: Lightweight Tempo & OTel Tracing**](../../docs/adr/ADR-012-lightweight-tempo-otel-tracing.md)
- [**Runbook: IAM & Ingress Recovery**](../../docs/runbooks/iam-and-ingress-recovery.md)
- [**Runbook: Power Outage & Storage Health**](../../docs/runbooks/power-outage-and-storage-health.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-logs-*`) as immutable once synced.
3. Preserve `now-1h` default time ranges and `graphTooltip: 1`.
