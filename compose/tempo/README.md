# Grafana Tempo — Lightweight Local-SSD Distributed Tracing Backend

[![Tempo](https://img.shields.io/badge/Tempo-3.1.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com/oss/tempo/)
[![Retention](https://img.shields.io/badge/Retention-7%20Days%20(168h)-2ea44f?style=for-the-badge)](https://grafana.com/docs/tempo/latest/configuration/)
[![Storage](https://img.shields.io/badge/Storage-Local%20SSD%20(No%20Kafka)-2496ED?style=for-the-badge)](https://grafana.com/docs/tempo/latest/configuration/)
[![Stack](https://img.shields.io/badge/Observability-Full%20LGTM-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../grafana/README.md)

> **Internal API / Grafana Endpoint:** `http://tempo:3200` *(Docker `monitoring_network` only)*  
> **OTLP Receivers:** `tempo:4317` (gRPC) · `tempo:4318` (HTTP) *(via Grafana Alloy tail-sampling)*  
> **Metrics Endpoint:** `http://tempo:3200/metrics`  
> **Storage Backend:** Local SSD Bind Mount (`/srv/tempo-data`, `168h` / 7-day retention)  
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/tempo.svg`  
> **Related Architecture:** [`ADR-012`](../../docs/adr/ADR-012-lightweight-tempo-otel-tracing.md) · [`ADR-010`](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [`Alloy Collector`](../alloy/README.md) · [`Traefik`](../traefik/README.md) · [`Authentik`](../authentik/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Tempo** runs in zero-Kafka monolithic mode (`target: all`) on `205hlab`'s `/srv` SSD, completing the **Full Grafana LGTM** observability stack (`Loki` + `Grafana` + `Tempo` + `Mimir` + `Alloy`). Both **Traefik v3.8.0** (OTLP gRPC `:4317`) and **Authentik 2026.11.0** (OTLP HTTP `:4318`) emit W3C-correlated spans into [`compose/alloy`](../alloy/README.md), where OpenTelemetry tail-sampling preserves `100%` of errors and slow requests (`>500ms`) and `10%` of baseline `200 OK` traffic while writing `"TraceId"` / `"trace_id"` into Traefik's JSON access logs for clickable **Loki Logs ↔ Tempo Traces** correlation in Grafana 13.

---

## 🏗️ Architecture & Acoustic/SSD Guardrails

```text
[ Traefik v3.8.0 ] ──(OTLP gRPC :4317, sampleRate=1.0)──┐
   │  ("trace_id" in JSON access.log + W3C traceparent)   ├──► [ Grafana Alloy (:4317/:4318) ]
   ▼                                                     │     ├── otelcol.processor.tail_sampling
[ Authentik 2026.11 ] ──(OTLP HTTP :4318, rate=1.0)─────┘     │     • 100% ERROR spans
   │                                                           │     • 100% latency > 500ms
   │ (Traefik logs + Authentik stdout)                         │     • 10% baseline OK traffic
   ▼                                                           ▼
[ Grafana Loki (:3100) ]                              [ Grafana Tempo 3.1.1 (:3200 / :4317) ]
   ▲                                                           │
   │ (Loki Derived Field: TraceID)                             │ • Local SSD /srv/tempo-data (168h / 7d)
   └──────────────► [ Grafana 13.3 ] ◄─────────────────────────┘ • Zero Kafka · Zero BinPool HDD I/O
                                                                 • Metrics (:3200/metrics) ──► Alloy ──► Mimir
```

### Design Guardrails

- **Zero `BinPool` HDD I/O:** Tempo writes trace WAL and Parquet blocks strictly to `/srv/tempo-data` (`480 GB ADATA SU630` SSD) with a `168h` (7-day) retention cap (~20–100 MB/week after Alloy tail-sampling), keeping the `BinPool` 7200 RPM enterprise HDDs completely untouched and silent.
- **Zero-Kafka Monolithic Footprint:** Tempo `3.1.1` runs `target: all` with `live_store` (`max_trace_idle: 10s`, `max_block_duration: 30m`), `GOMEMLIMIT=768MiB`, and `metrics_generator` intentionally disabled (capped at `1.0 CPU / 1G RAM`) so RED request/latency metrics aren't duplicated against Traefik's existing Prometheus metrics while leaving GC headroom for concurrent TraceQL dashboard queries.
- **Multi-Service W3C Tracing with Privacy Guardrails:** **Traefik v3.8.0** propagates W3C `traceparent` headers into **Authentik `2026.11.0`**, which exports child Django/ASGI/PostgreSQL spans via OTLP/HTTP to `http://alloy:4318` (`ParentBased` `sample_rate=1.0`). When `otel_endpoint` is active, Authentik automatically disables Sentry performance tracing (`SentryTracer(tracing=_otel_tracer is None)`) and `AUTHENTIK_ERROR_REPORTING__SEND_PII=false` strips PII. *(Never set `AUTHENTIK_ERROR_REPORTING__SENTRY_DSN=""`, as `authentik-server`'s Rust `sentry-core` parser panics on an empty DSN URL.)*
- **Hardened & Distroless:** Runs as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `/tmp` `tmpfs` (`64m`), and zero host ports (`monitoring_network` only). Because upstream `grafana/tempo:3.1.1` is distroless (no shell/`wget`), liveness is monitored externally via Alloy (`up{job="tempo"}`) and `http://tempo:3200/ready`.

---

## 🚀 Host Prerequisites & Deployment

### Step 1 — Provision Config & Data on Ubuntu Server (`/srv/config/tempo`, `/srv/tempo-data`)

Ensure `monitoring_network` already exists, then create host directories owned by `10001:10001`:

```bash
sudo mkdir -p /srv/config/tempo /srv/tempo-data
sudo chown -R 10001:10001 /srv/config/tempo /srv/tempo-data
sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/tempo/config/tempo-config.yaml -o /srv/config/tempo/tempo-config.yaml
sudo chown 10001:10001 /srv/config/tempo/tempo-config.yaml
sudo chmod 0644 /srv/config/tempo/tempo-config.yaml
```

### Step 2 — Deploy `compose/tempo`, `compose/alloy`, `compose/traefik`, and `compose/authentik` (Dockhand GitOps)

Deploy in order so OTLP targets are ready before Traefik and Authentik emit spans:
1. **Deploy `compose/tempo/compose.yaml`** in **Dockhand** with `TZ=UTC`, `TEMPO_CONFIG_DIR=/srv/config/tempo`, `TEMPO_DATA_DIR=/srv/tempo-data`.
2. **Sync `traces_tempo.alloy` + `metrics_scrape.alloy`** into `/srv/config/alloy/` and redeploy [`compose/alloy`](../alloy/README.md).
3. **Redeploy [`compose/traefik`](../traefik/README.md)** with the `--tracing.*` CLI flags enabled.
4. **Redeploy [`compose/authentik`](../authentik/README.md)** with `ERROR_REPORTING_ENABLED=true`, `OTEL_EXPORTER_OTLP_ENDPOINT=http://alloy:4318`, and `OTEL_SAMPLE_RATE=1.0`.

### Step 3 — Wire Grafana 13 Correlation (Logs ↔ Traces)

1. **Add Tempo Datasource:**
   - **Connections → Data sources → Add data source → Tempo**.
   - **URL:** `http://tempo:3200`
   - Under **Trace to logs**, select your **Loki** datasource (`loki`), set span start/end time shifts to `-1m` / `1m`, enable **Use custom query**, and set Query to `{job=~"traefik|docker"} |= "${__trace.id}"`.
   - Click **Save & test**.
2. **Add Loki Derived Field (`Loki → Tempo` jump):**
   - **Connections → Data sources → Loki → Derived fields → Add**:
     - **Name:** `TraceID`
     - **Regex in log line:** `"trace_id":"([0-9a-f]{32})"`
     - **Internal link:** Enable → select **Tempo**
   - Click **Save & test**.

### Step 4 — Verification & Clean Rollback

```bash
# 1. Confirm Tempo readiness over monitoring_network
docker exec grafana wget -qO- http://tempo:3200/ready

# 2. Confirm Authentik OTel configuration (otel_endpoint active, send_pii=false)
docker exec authentik-worker ak dump_config | grep -A 15 '"error_reporting"'

# 3. Confirm Traefik JSON logs include TraceId / trace_id and CrowdSec parses 100% cleanly
tail -n 3 /srv/logs/traefik/access.log | grep -E 'TraceId|trace_id'
docker exec crowdsec cscli metrics   # Verify Lines unparsed remains 0

# 4. Check SSD footprint & zero BinPool HDD writes
sudo du -sh /srv/tempo-data
zpool iostat BinPool 5
```

**Rollback:** Remove the 4 `--tracing.*` flags from `compose/traefik/compose.yaml`, set `ERROR_REPORTING_ENABLED=false` in `compose/authentik`, delete `/srv/config/alloy/traces_tempo.alloy` + restart `alloy`, and stop/remove `compose/tempo`.

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone | `UTC` |
| `TEMPO_CONFIG_DIR` | Host directory containing `tempo-config.yaml` | `/srv/config/tempo` |
| `TEMPO_DATA_DIR` | Host `/srv` SSD directory for Tempo WAL and trace blocks (`chown 10001:10001`) | `/srv/tempo-data` |
