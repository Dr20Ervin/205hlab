# Grafana Loki — Lean, SSD-Friendly Log Aggregation Engine

[![Loki](https://img.shields.io/badge/Loki-3.7.11-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com/oss/loki/)
[![Schema](https://img.shields.io/badge/Schema-TSDB%20v13-2496ED?style=for-the-badge)](https://grafana.com/docs/loki/latest/operations/storage/tsdb/)
[![Retention](https://img.shields.io/badge/Retention-14%20Days%20(336h)-2ea44f?style=for-the-badge)](https://grafana.com/docs/loki/latest/operations/storage/retention/)
[![Metrics](https://img.shields.io/badge/Metrics-Prometheus%20%3A3100-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)](../prometheus/README.md)

> **Internal Push / Query Endpoint:** `http://loki:3100` *(Docker `monitoring_network` only)*  
> **Metrics Endpoint:** `http://loki:3100/metrics`  
> **Storage Backend:** Local SSD Bind Mount (`/srv/loki-data`) + RAM `tmpfs` WAL (`/wal`)
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/loki.svg`  
> **Related Architecture:** [`ADR-010`](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [`Alloy Collector`](../alloy/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Loki** provides centralized, label-indexed log storage for `205hlab` without full-text indexing overhead. It runs in single-binary mode (`TSDB v13` filesystem store) on the ADATA SU630 SSD with its Write-Ahead Log (WAL) isolated in RAM `tmpfs` so the `BinPool` Hitachi enterprise HDDs remain completely silent and SSD write amplification stays minimal.

---

## 🏗️ Architecture & SSD/Acoustic Guardrails

```text
[ Grafana Alloy (:12345) ] ──(HTTP Push /loki/api/v1/push)──► [ Grafana Loki (:3100) ]
                                                                 ├── WAL: RAM tmpfs (/wal, 256M)
                                                                 │     • flush_on_shutdown: true
                                                                 │     • stop_grace_period: 60s (APC UPS safe)
                                                                 ├── Chunks & TSDB Index: /srv/loki-data (/loki)
                                                                 │     • chunk_idle_period: 1h / max_chunk_age: 2h
                                                                 │     • Compactor: hourly, 336h (14d) retention
                                                                 └── Metrics: /metrics ──► Prometheus (:9090)
```

### Design Guardrails

- **Silent HDDs (`BinPool` Untouched):** Loki chunks and TSDB indexes are intentionally stored on the local SSD bind mount (`/srv/loki-data`) rather than RustFS S3 (`BinPool` Hitachi 7200 RPM HDDs) to prevent continuous background seek noise in an apartment homelab.
- **ADATA SU630 SSD Protection:**
  - **RAM `tmpfs` WAL:** `/wal` (`256m`, `uid=10001`, `gid=10001`) absorbs continuous small WAL appends in memory; `flush_on_shutdown: true` paired with `stop_grace_period: 60s` ensures the APC Back-UPS XS 950U / NUT shutdown sequence flushes in-flight logs cleanly to `/loki/chunks`.
  - **Relaxed Chunk Flushing:** `chunk_idle_period: 1h` and `max_chunk_age: 2h` batch Snappy-compressed chunks into larger sequential writes instead of constant small flushes.
  - **Enforced 14-Day Compaction:** `compactor.retention_enabled: true` with `delete_request_store: filesystem` and `limits_config.retention_period: 336h` automatically prunes expired chunks and indexes every hour.
- **Hardened & Internal-Only:** Runs as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, strict `1.0 CPU / 1G RAM` limits, and zero host ports or WAN exposure (`monitoring_network` only).
- **Distroless Healthcheck:** Loki `3.6+` images omit BusyBox (`wget`/`curl`/`sh`), so `compose.yaml` uses the native binary probe `["CMD", "/usr/bin/loki", "-health"]`.

---

## 🚀 Host Prerequisites & Deployment

### Step 1 — Provision Config & Data on Ubuntu Server (`/srv/config/loki`, `/srv/loki-data`)

Ensure `monitoring_network` already exists, then create `/srv/config/loki` and `/srv/loki-data` and fetch `loki-config.yaml`:

```bash
sudo mkdir -p /srv/config/loki /srv/loki-data
sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/loki/config/loki-config.yaml -o /srv/config/loki/loki-config.yaml
sudo chown -R 10001:10001 /srv/config/loki /srv/loki-data
sudo chmod 0644 /srv/config/loki/loki-config.yaml
```

### Step 2 — Deploy `compose/loki` (Dockhand GitOps)

In **Dockhand**, create/deploy the `loki` stack pointing to `compose/loki/compose.yaml` with:
- `TZ=UTC`
- `LOKI_CONFIG_DIR=/srv/config/loki`
- `LOKI_DATA_DIR=/srv/loki-data`

*(Deploy `loki` before [`compose/alloy`](../alloy/README.md) and [`compose/grafana`](../grafana/README.md) reloads.)*

### Step 3 — Verify Health, `tmpfs` WAL & Ingestion

```bash
# 1. Confirm native binary healthcheck passes
docker exec loki /usr/bin/loki -health

# 2. Confirm /wal is mounted as tmpfs (not writing to SSD)
docker inspect loki --format '{{json .HostConfig.Tmpfs}}'

# 3. Query Loki readiness & labels via Grafana or Prometheus container on monitoring_network
docker exec prometheus wget -qO- http://loki:3100/ready
docker exec prometheus wget -qO- http://loki:3100/loki/api/v1/labels
```

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone (kept UTC for log timestamp consistency) | `UTC` |
| `LOKI_CONFIG_DIR` | Host directory containing `loki-config.yaml` | `/srv/config/loki` |
| `LOKI_DATA_DIR` | Host directory on `/srv` SSD for Loki TSDB indexes and chunks (`chown 10001:10001`) | `/srv/loki-data` |
