# ADR-012: Deploy Lightweight Grafana Tempo on Local SSD with Alloy Tail-Sampling for Full LGTM Tracing

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` |
| **Date** | `2026-12` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Observability & Telemetry |
| **Related Stacks** | [`compose/tempo/`](../../compose/tempo/), [`compose/alloy/`](../../compose/alloy/), [`compose/traefik/`](../../compose/traefik/), [`compose/grafana/`](../../compose/grafana/), [`compose/loki/`](../../compose/loki/), [`power-outage-and-storage-health.md`](../runbooks/power-outage-and-storage-health.md) |

---

## Context and Problem Statement

With **Grafana Loki 3.7** ([ADR-010](ADR-010-centralized-loki-alloy-logging.md)), **Grafana Mimir 3.2** ([ADR-011](ADR-011-long-term-mimir-s3-metrics.md)), **Grafana Alloy v1.22**, and **Grafana 13** running in production, `205hlab` already collects long-term metrics and centralized JSON/container logs. However, diagnosing slow edge requests (`Traefik → CrowdSec → Authentik ForwardAuth → upstream`) still requires correlating timestamps manually between Traefik access logs and metrics—and completing the **T** in **Full Grafana LGTM** (`Loki` + `Grafana` + `Tempo` + `Mimir` + `Alloy`) adds end-to-end distributed tracing and clickable **Loki Logs ↔ Tempo Traces** workflows.

On bare-metal apartment hardware (`i7-3770`, 32 GB DDR3, 480 GB ADATA SU630 SSD, `BinPool` 2× 4 TB 7200 RPM HDDs), distributed tracing must remain ultra-lean:
1. **Zero `BinPool` HDD Chatter:** Never stream continuous trace WAL/block writes to the 7200 RPM enterprise mirror.
2. **Low RAM & SSD Footprint:** Avoid distributed Kafka clusters and redundant `metrics_generator` RED metrics (Traefik `:9090` already exports request/duration metrics to Mimir).
3. **Zero Unintended Cloud Telemetry:** Verify IdP tracing support before enabling anything on Authentik `2026.8.7`.

## Decision Drivers

- **Complete Full Grafana LGTM (`L + G + T + M`):** Pair Loki, Grafana, and Mimir with single-binary monolithic **Grafana Tempo `3.1.1`** (`target: all`, zero Kafka).
- **Minimal SSD & Memory Cost (~20–100 MB/week, `<512M` RAM cap):** Store 7 days (`168h`) of trace blocks on `/srv/tempo-data` (SSD) while **Grafana Alloy** performs OpenTelemetry tail-sampling (`100%` of error and `>500ms` slow traces, `10%` of baseline `200 OK` requests).
- **Bidirectional Logs ↔ Traces Correlation:** Instrument **Traefik `v3.8.0`** (`sampleRate=1.0`, OTLP gRPC to `alloy:4317`) so every JSON access log line carries `"TraceID"` for Grafana 13 Derived Field jumps while keeping CrowdSec log parsing (`crowdsecurity/traefik-logs`) intact (`Lines unparsed = 0`).
- **Audit Before Instrumenting Authentik:** Runtime inspection (`docker exec authentik-worker ak dump_config`) confirmed Authentik `2026.8.7` exposes only `error_reporting.sentry_dsn` without a standalone local OTLP exporter (and `AUTHENTIK_LOG_LEVEL=trace` is verbose text logging that risks exposing session cookies rather than OTel spans). Keep `compose/authentik/` untouched; Traefik already traces the full `authentik@docker` ForwardAuth hop.

## Considered Options

1. **Option 1 (Chosen):** Monolithic **Grafana Tempo `3.1.1`** on `/srv/tempo-data` (`168h` retention, zero Kafka, `metrics_generator` disabled) + **Alloy** OTLP tail-sampling + **Traefik `v3.8.0`** tracing
2. **Option 2:** **Grafana Tempo** backed by **RustFS S3** on `BinPool` ([ADR-009](ADR-009-centralized-rustfs-s3-object-storage.md))
3. **Option 3:** **Jaeger All-in-One** (Badger / memory storage)
4. **Option 4:** Status Quo (No Distributed Tracing)

### Options Analysis

#### Option 1 — Monolithic Tempo `3.1.1` on Local SSD + Alloy Tail-Sampling (Traefik-Only)
- **Pros:**
  - Single lightweight distroless container (`10001:10001`, `read_only: true`, `0.5 CPU / 512M RAM` cap) requiring zero Kafka brokers.
  - Zero `BinPool` HDD seeks (local SSD `/srv/tempo-data` only, matching [ADR-010](ADR-010-centralized-loki-alloy-logging.md)).
  - Alloy tail-sampling (`otelcol.processor.tail_sampling`) preserves `100%` of errors/slow requests while trimming 90% of routine fast traffic before disk persistence.
  - Completes the canonical **Grafana LGTM** stack with native TraceQL and Grafana 13 Loki Derived Field correlation.
- **Cons:**
  - Single-hop Traefik spans (until future Authentik native OTLP support) show edge + ForwardAuth/backend latency rather than internal Authentik Python spans.
  - Short `7d` local SSD retention (intentional trade-off since traces are for recent troubleshooting and portfolio demonstration).

#### Option 2 — Tempo Backed by RustFS S3 on `BinPool`
- **Pros:** Offloads blocks to mirrored HDDs.
- **Cons:** Continuous block compaction and trace flushes wake `BinPool` HDDs unnecessarily for ephemeral 7-day diagnostic traces.

#### Option 3 — Jaeger All-in-One
- **Pros:** Mature standalone tracing UI.
- **Cons:** Separate UI outside Grafana 13 and breaks the unified Grafana LGTM stack (`TraceQL` + native Grafana correlation).

#### Option 4 — Status Quo
- **Pros:** Zero extra containers.
- **Cons:** Leaves LGTM incomplete (`L + G + M` only) and omits hands-on OpenTelemetry tail-sampling and TraceID log correlation.

## Decision Outcome

**Chosen Option:** **Option 1 — Monolithic `compose/tempo/` (`3.1.1`) + `compose/alloy/` (`traces_tempo.alloy`) + `compose/traefik/` OTLP gRPC**

1. **Grafana Tempo ([`compose/tempo/`](../../compose/tempo/)):**
   - Runs `docker.io/grafana/tempo:3.1.1` (`target: all`, zero Kafka) as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `/tmp` `tmpfs` (`64m`), `stop_grace_period: 30s`, and `0.5 CPU / 512M RAM` limits on `monitoring_network` only.
   - Uses Tempo 3.1 `live_store` (`max_trace_idle: 10s`, `max_block_duration: 30m`), `backend_scheduler` retention (`168h` / 7 days), and local SSD storage (`/var/tempo/wal` & `/var/tempo/blocks` mapped to `/srv/tempo-data`), keeping `metrics_generator` disabled.
2. **Grafana Alloy ([`compose/alloy/`](../../compose/alloy/)):**
   - Adds [`traces_tempo.alloy`](../../compose/alloy/config/traces_tempo.alloy) (`otelcol.receiver.otlp` on `:4317`/`:4318` → `otelcol.processor.tail_sampling` → `otelcol.processor.batch` → `tempo:4317`) and scrapes `tempo:3200/metrics` into Mimir via [`metrics_scrape.alloy`](../../compose/alloy/config/metrics_scrape.alloy).
3. **Traefik v3.8.0 ([`compose/traefik/`](../../compose/traefik/)):**
   - Enables `--tracing.serviceName=traefik`, `--tracing.sampleRate=1.0`, `--tracing.otlp.grpc.endpoint=alloy:4317`, and `--tracing.otlp.grpc.insecure=true` over `monitoring_network`.
4. **Grafana 13 Integration:**
   - Tempo datasource (`http://tempo:3200`) paired with a Loki Derived Field (`"TraceID":"([0-9a-f]{32})"`) for one-click log-to-trace navigation.

## Consequences

### Positive Consequences
- **True 4-for-4 Full Grafana LGTM Stack:** Logs (`Loki`), Metrics (`Mimir`), Traces (`Tempo`), Unified Collector (`Alloy`), and Visualization (`Grafana 13`).
- **Tail-Sampled Precision at Minimal Hardware Cost:** Captures every error and `>500ms` anomaly while holding `/srv/tempo-data` to ~20–100 MB/week and `BinPool` HDDs completely silent.
- **Zero CrowdSec Regression & Clean Rollback:** Traefik JSON logs gain `"TraceID"` without breaking `crowdsecurity/traefik-logs`; disabling requires removing 4 CLI flags and `traces_tempo.alloy`.

### Negative Consequences & Mitigations
- **Trade-off (Distroless Tempo Image Lacks `wget`/`sh`):** Cannot run shell-based Docker `HEALTHCHECK` probes.  
  **Mitigation:** Liveness is monitored externally via Alloy (`up{job="tempo"}`) and `http://tempo:3200/ready` on `monitoring_network` (consistent with `compose/mimir/`).
- **Trade-off (Authentik Internal Spans Deferred):** Authentik `2026.8.7` has no non-Sentry OTLP config yet.  
  **Mitigation:** Traefik still captures end-to-end `authentik@docker` ForwardAuth round-trip duration; internal Authentik spans can be added cleanly later via `alloy:4318` if upstream exposes clean OTLP env vars.

## Compliance & Verification (Fitness Functions)

- **CI Compose Validation:** [`.github/workflows/validate-compose.yml`](../../.github/workflows/validate-compose.yml) validates [`compose/tempo/compose.yaml`](../../compose/tempo/compose.yaml), [`compose/alloy/compose.yaml`](../../compose/alloy/compose.yaml), and [`compose/traefik/compose.yaml`](../../compose/traefik/compose.yaml).
- **Readiness & OTel Pipeline Health:** `docker exec grafana wget -qO- http://tempo:3200/ready` returns `ready`; Alloy UI (`https://alloy.internal.205hlab.com`) shows `otelcol.*` components green.
- **Log Correlation & CrowdSec Compatibility:** `/srv/logs/traefik/access.log` contains `"TraceID"`, CrowdSec `cscli metrics` reports `Lines unparsed = 0`, and Grafana Explore → Tempo returns `service.name = traefik` traces.
- **Acoustic & SSD Footprint:** `sudo du -sh /srv/tempo-data` stays bounded (`<250 MB`) and `zpool iostat BinPool 5` shows zero Tempo disk I/O.
