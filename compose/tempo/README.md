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
> **Related Architecture:** [`ADR-012`](../../docs/adr/ADR-012-lightweight-tempo-otel-tracing.md) · [`ADR-010`](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [`Alloy Collector`](../alloy/README.md) · [`Traefik`](../traefik/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Tempo** runs in zero-Kafka monolithic mode (`target: all`) on `205hlab`'s `/srv` SSD, completing the **Full Grafana LGTM** observability stack (`Loki` + `Grafana` + `Tempo` + `Mimir` + `Alloy`). **Traefik v3.8.0** emits OTLP gRPC spans into [`compose/alloy`](../alloy/README.md), where OpenTelemetry tail-sampling preserves `100%` of errors and slow requests (`>500ms`) and `10%` of baseline `200 OK` traffic while writing `"TraceID"` into Traefik's JSON access logs for clickable **Loki Logs ↔ Tempo Traces** correlation in Grafana 13.

---

## 🏗️ Architecture & Acoustic/SSD Guardrails

```text
[ Traefik v3.8.0 ] ──(OTLP gRPC :4317, sampleRate=1.0)──► [ Grafana Alloy (:4317/:4318) ]
       │                                                     ├── otelcol.processor.tail_sampling
       │ ("TraceID" in JSON access.log)                      │     • 100% ERROR spans
       ▼                                                     │     • 100% latency > 500ms
[ Grafana Loki (:3100) ]                                     │     • 10% baseline OK traffic
       ▲                                                     ▼
       │ (Loki Derived Field: TraceID)              [ Grafana Tempo 3.1.1 (:3200 / :4317) ]
       └──────────────► [ Grafana 13.3 ] ◄─────────── • Local SSD /srv/tempo-data (168h / 7d)
                                                      • Zero Kafka · Zero BinPool HDD I/O
                                                      • Metrics (:3200/metrics) ──► Alloy ──► Mimir
```

### Design Guardrails

- **Zero `BinPool` HDD I/O:** Tempo writes trace WAL and Parquet blocks strictly to `/srv/tempo-data` (`480 GB ADATA SU630` SSD) with a `168h` (7-day) retention cap (~20–100 MB/week after Alloy tail-sampling), keeping the `BinPool` 7200 RPM enterprise HDDs completely untouched and silent.
- **Zero-Kafka Monolithic Footprint:** Tempo `3.1.1` runs `target: all` with `live_store` (`max_trace_idle: 10s`, `max_block_duration: 30m`) and `metrics_generator` intentionally disabled (`<256 MB` typical RAM, capped at `0.5 CPU / 512M RAM`) so RED request/latency metrics aren't duplicated against Traefik's existing Prometheus metrics.
- **Why Authentik `2026.8.7` Is Not Instrumented:** Audited via `ak dump_config`, Authentik `2026.8.7` only exposes `error_reporting.sentry_dsn` without a local OTLP trace exporter (and `AUTHENTIK_LOG_LEVEL=trace` is verbose debug logging that exposes session cookies rather than OTel spans). Traefik alone still traces the full `crowdsec-bouncer` and `authentik@docker` ForwardAuth middleware latency per request.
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

### Step 2 — Deploy `compose/tempo`, `compose/alloy`, and `compose/traefik` (Dockhand GitOps)

Deploy in order so OTLP targets are ready before Traefik emits spans:
1. **Deploy `compose/tempo/compose.yaml`** in **Dockhand** with `TZ=UTC`, `TEMPO_CONFIG_DIR=/srv/config/tempo`, `TEMPO_DATA_DIR=/srv/tempo-data`.
2. **Sync `traces_tempo.alloy` + `metrics_scrape.alloy`** into `/srv/config/alloy/` and redeploy [`compose/alloy`](../alloy/README.md).
3. **Redeploy [`compose/traefik`](../traefik/README.md)** with the `--tracing.*` CLI flags enabled.

### Step 3 — Wire Grafana 13 Correlation (Logs ↔ Traces)

1. **Add Tempo Datasource:**
   - **Connections → Data sources → Add data source → Tempo**.
   - **URL:** `http://tempo:3200`
   - Under **Trace to logs**, select your **Loki** datasource (`loki`) and filter by `TraceID` against `{job="traefik"}`.
   - Click **Save & test**.
2. **Add Loki Derived Field (`Loki → Tempo` jump):**
   - **Connections → Data sources → Loki → Derived fields → Add**:
     - **Name:** `TraceID`
     - **Regex in log line:** `"TraceID":"([0-9a-f]{32})"`
     - **Internal link:** Enable → select **Tempo**
   - Click **Save & test**.

### Step 4 — Verification & Clean Rollback

```bash
# 1. Confirm Tempo readiness over monitoring_network
docker exec grafana wget -qO- http://tempo:3200/ready

# 2. Confirm Traefik JSON logs include TraceID and CrowdSec parses 100% cleanly
tail -n 3 /srv/logs/traefik/access.log | grep TraceID
docker exec crowdsec cscli metrics   # Verify Lines unparsed remains 0

# 3. Check SSD footprint & zero BinPool HDD writes
sudo du -sh /srv/tempo-data
zpool iostat BinPool 5
```

**Rollback:** Remove the 4 `--tracing.*` flags from `compose/traefik/compose.yaml`, delete `/srv/config/alloy/traces_tempo.alloy` + restart `alloy`, and stop/remove `compose/tempo`.

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone | `UTC` |
| `TEMPO_CONFIG_DIR` | Host directory containing `tempo-config.yaml` | `/srv/config/tempo` |
| `TEMPO_DATA_DIR` | Host `/srv` SSD directory for Tempo WAL and trace blocks (`chown 10001:10001`) | `/srv/tempo-data` |
