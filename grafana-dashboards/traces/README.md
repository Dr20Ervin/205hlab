# Traces (Tempo) Dashboards (`traces/`)

> **Folder UID:** `hlab-folder-traces` · **Primary Backend:** Grafana Tempo 3.1.1 (`7d` / `168h` local SSD, **no Kafka**) · **Collector:** Grafana Alloy v1.22

> [!IMPORTANT]
> **Tempo `metrics_generator` Intentionally Disabled & Tail-Sampled Ingestion:**  
> Grafana Tempo runs in lean monolithic mode (`1.0 CPU / 1G RAM`, `GOMEMLIMIT=768MiB`) with **`metrics_generator` disabled** behind **Grafana Alloy `otelcol.processor.tail_sampling`** (`100%` of error spans, `100%` of requests `>500ms`, and `10%` of normal `200 OK` baseline traffic).  
> Consequently:
> - `traces_spanmetrics_*` and `traces_service_graph_*` series do **not** exist in Mimir, and Tempo's **Service Graph** remains empty.
> - Trace tables show **sampled traces** rather than authoritative request volume; authoritative RED RPS & `4xx`/`5xx` counts always come from **Mimir** and **Loki**.
> - Dashboards enforce `now-1h` defaults and span-only TraceQL (avoiding structural operators `>>` / `<<` / `~` or `\.` escapes) so Tempo stays fast and memory-bounded.

## Purpose & Scope

This folder provides Full-LGTM trace + short-term log correlation dashboards for edge ingress ([`tempo-traefik-traces.json`](./tempo-traefik-traces.json)) and identity/database calls ([`tempo-authentik-traces.json`](./tempo-authentik-traces.json)). **Traefik v3.8.0** exports OTLP gRPC (`alloy:4317`, `sampleRate=1.0`) and propagates W3C `traceparent` headers into **Authentik 2026.11.0**, which exports child Django/ASGI/PostgreSQL 18 spans over OTLP HTTP (`alloy:4318`, `sample_rate=1.0`, `SEND_PII=false`).

### Datasource Correlation Config (`tracesToLogsV2` ↔ Derived Field)

- **Tempo → Loki (`Trace to logs`):** Target Loki datasource with `-1m` / `1m` span time shifts and custom LogQL query `{job=~"traefik|docker"} |= "${__trace.id}"`.
- **Loki → Tempo (`Derived fields`):** Field `trace_id` extracted by regex `"trace_id":"([0-9a-f]{32})"` with Internal link targeting Tempo (`${__value.raw}`).

## Triage & Cross-Signal Navigation

```mermaid
flowchart LR
    TraefikG["Traefik — Edge Ingress<br/>(../core/)"] -->|W3C traceparent| TraefikT["Tempo — Traefik Traces<br/>(./tempo-traefik-traces.json)"]
    TraefikT -->|Distributed Waterfall| AuthT["Tempo — Authentik Traces<br/>(./tempo-authentik-traces.json)"]
    TraefikT -->|trace_id in JSON logs| SecLogs["Loki — Security & Ingress Logs<br/>(../logs/)"]
    AuthT -->|svc:authentik| AuthM["Authentik — Identity & Access<br/>(../core/)"]
```

- **Traces to Logs:** Expand any span inside a trace waterfall and open **Logs for this span**, or scroll to Panel 9 on each dashboard to browse correlated short-term logs inline.
- **Traces to Metrics:** Use `Traefik LGTM` (`svc:traefik`) or `Authentik LGTM` (`svc:authentik`) in the top bar for authoritative Mimir RED metrics.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.3 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasources | Primary SLIs / Signals | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Tempo — Traefik Distributed Traces**](./tempo-traefik-traces.json) | `hlab-traces-traefik` | Tempo + Loki + Mimir | Sampled slow/error Traefik traces, `Traefik → Authentik` waterfalls, edge RPS, `trace_id` logs | `traces`, `edge`, `network`, `custom`, `production`, `svc:traefik` |
| [**Tempo — Authentik Distributed Traces**](./tempo-authentik-traces.json) | `hlab-traces-authentik` | Tempo + Loki + Mimir | Sampled Authentik & PostgreSQL spans, errors, ForwardAuth/OIDC waterfalls, server/worker logs | `traces`, `iam`, `security`, `custom`, `production`, `svc:authentik` |

## Variable Contracts

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_TEMPO` / `$DS_LOKI` / `$DS_PROMETHEUS` | `datasource` | Hidden (`2`) | Resolves dynamically to Tempo 3.1, Loki 3.7, and Mimir 3.2 |
| `$min_duration` | `custom` | Visible | Controls slow-trace TraceQL table threshold (`500ms` Traefik / `200ms` Authentik) |
| `$container` | `custom` | Visible | Filters `authentik-server` / `authentik-worker` logs in [`tempo-authentik-traces.json`](./tempo-authentik-traces.json) |
| `$level` / `$search` | `custom` / `textbox` | Visible | Filters short-term inline Loki log panels (`error`, `warn`, `info`) |

## Upstream Provenance & Customizations

| Dashboard | Provenance | Key `205hlab` Details |
| :--- | :--- | :--- |
| [`tempo-traefik-traces.json`](./tempo-traefik-traces.json) | Custom (`205hlab`) | Filters out Docker socket-proxy noise (`name !~ "GET /v1.*"`), correlates Mimir RPS + Loki JSON `trace_id` logs |
| [`tempo-authentik-traces.json`](./tempo-authentik-traces.json) | Custom (`205hlab`) | Pairs `authentik` + PG18 TraceQL tables with Alloy `authentik` target health & server/worker stdout |

## Operational Runbooks & ADRs

- [**ADR-012: Lightweight Tempo & OTel Tracing**](../../docs/adr/ADR-012-lightweight-tempo-otel-tracing.md) · [**ADR-010: Centralized Loki & Alloy Logging**](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md)
- [**Runbook: IAM & Ingress Recovery**](../../docs/runbooks/iam-and-ingress-recovery.md)
- [**Runbook: Power Outage & Storage Health**](../../docs/runbooks/power-outage-and-storage-health.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-traces-*`) as immutable once synced.
3. Preserve `now-1h` default time windows and keep TraceQL metric/search queries scoped with `resource.service.name = "..."` first to prevent Tempo querier memory spikes.
