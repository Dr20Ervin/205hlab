# Grafana Mimir — Long-Term S3-Backed Metrics TSDB

[![Mimir](https://img.shields.io/badge/Mimir-3.2.7-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com/oss/mimir/)
[![Storage](https://img.shields.io/badge/Object%20Storage-RustFS%20S3-005C8A?style=for-the-badge)](../rustfs/README.md)
[![Retention](https://img.shields.io/badge/Retention-365%20Days%20(S3)-2ea44f?style=for-the-badge)](https://grafana.com/docs/mimir/latest/configure/configure-metrics-storage-retention/)
[![Stack](https://img.shields.io/badge/Observability-Full%20LGTM-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../grafana/README.md)

> **Internal API / PromQL Endpoint:** `http://mimir:9009/prometheus` *(Docker `monitoring_network` only)*  
> **Remote Write & OTLP Endpoints:** `http://mimir:9009/api/v1/push` · `http://mimir:9009/otlp/v1/metrics`  
> **Metrics Endpoint:** `http://mimir:9009/metrics`  
> **Storage Backend:** Local SSD 24h TSDB (`/srv/mimir-data`) + RustFS S3 (`BinPool`, `mimir-blocks` bucket)  
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/mimir.svg`  
> **Related Architecture:** [`ADR-011`](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md) · [`ADR-009`](../../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md) · [`Alloy Collector`](../alloy/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Mimir** runs in single-binary monolithic mode (`-target=all`) as `205hlab`'s long-term Prometheus-compatible TSDB, completing the **Full Grafana LGTM** stack (`Loki` + `Grafana` + `Mimir` + `Alloy`). Live scrapes arrive from [`compose/alloy`](../alloy/README.md) via `remote_write` and from [`compose/rustfs`](../rustfs/README.md) via native OTLP, while immutable 2-hour TSDB blocks ship to **RustFS S3** on `BinPool` for `365d` (configurable) retention.

---

## 🏗️ Architecture & Acoustic/SSD Guardrails

```text
[ Grafana Alloy (:12345) ] ──(remote_write /api/v1/push)──┐
                                                          ▼
[ RustFS (:9000) ] ──────────(OTLP /otlp/v1/metrics)──► [ Grafana Mimir (:9009) ]
                                                          ├── Local SSD TSDB (/srv/mimir-data, 24h)
                                                          │     • Fast 1h–24h queries (HDDs idle)
                                                          │     • stop_grace_period: 60s (UPS safe)
                                                          ├── 2h Blocks + 6h Compactor ──► RustFS S3
                                                          │     • Bucket: mimir-blocks (Versioning OFF)
                                                          │     • Retention: 365d (MIMIR_RETENTION_PERIOD)
                                                          └── PromQL (/prometheus) ──► Grafana 13
```

### Design Guardrails

- **Quiet `BinPool` HDDs (`ADR-011`):** Ingesters buffer active series on the `/srv` SSD (`/data/tsdb`, `24h` retention) and flush completed blocks to RustFS S3 **once every 2 hours** (12 short sequential writes/day). The compactor runs on a relaxed `compaction_interval: 6h` and `cleanup_interval: 6h` cadence (4 cycles/day), while recent queries (`1h`–`24h`) hit local SSD/in-memory index cache (`256 MiB`) without spinning HDD seeks.
- **Critical RustFS Rule — Keep S3 Object Versioning `OFF`:** Mimir TSDB blocks are already immutable ULIDs. Enabling S3 versioning causes Mimir Compactor deletes to leave behind delete markers instead of reclaiming space on `BinPool`.
- **Hardened & Internal-Only:** Runs as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `/tmp` `tmpfs` (`64m`), `1.5 CPU / 2G RAM` limits, and zero host ports or Traefik ingress (`monitoring_network` + `s3_network` only).
- **Distroless Liveness Monitoring:** Upstream `grafana/mimir:3.2.7` omits BusyBox (`wget`/`curl`/`sh`), so `compose.yaml` intentionally omits a shell `healthcheck` (matching `postgres-exporter`). Liveness is monitored externally via Alloy's `mimir:9009/metrics` scrape (`up{job="mimir"}`) and `http://mimir:9009/ready` probes on `monitoring_network`.

---

## 🚀 Prerequisites & Deployment

### Step 1 — Create RustFS Bucket & Least-Privilege IAM (`s3-console.internal.205hlab.com`)

1. **Create Bucket:** `mimir-blocks` with **Object Versioning `OFF`**.
2. **Create IAM Policy (`mimir-rw`):**
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Action": [
           "s3:ListBucket",
           "s3:GetBucketLocation"
         ],
         "Resource": "arn:aws:s3:::mimir-blocks"
       },
       {
         "Effect": "Allow",
         "Action": [
           "s3:GetObject",
           "s3:PutObject",
           "s3:DeleteObject",
           "s3:AbortMultipartUpload",
           "s3:ListMultipartUploadParts"
         ],
         "Resource": "arn:aws:s3:::mimir-blocks/*"
       }
     ]
   }
   ```
3. **Create Service Account (`mimir-svc`):** Attach `mimir-rw` and store the generated keys in **Dockhand** as `MIMIR_S3_ACCESS_KEY` and `MIMIR_S3_SECRET_KEY`.

### Step 2 — Provision Config & Data on Ubuntu Server (`/srv/config/mimir`, `/srv/mimir-data`)

Ensure `monitoring_network` and `s3_network` exist, then provision host directories owned by `10001:10001`:

```bash
sudo mkdir -p /srv/config/mimir /srv/mimir-data/compactor
sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/mimir/config/mimir-config.yaml -o /srv/config/mimir/mimir-config.yaml
sudo chown -R 10001:10001 /srv/config/mimir /srv/mimir-data
sudo chmod 0644 /srv/config/mimir/mimir-config.yaml
```

### Step 3 — Deploy `compose/mimir` (Dockhand GitOps)

Deploy `compose/mimir/compose.yaml` in **Dockhand** before redeploying [`compose/alloy`](../alloy/README.md) metrics scraping and [`compose/rustfs`](../rustfs/README.md) OTLP telemetry:

- `TZ=UTC`
- `MIMIR_CONFIG_DIR=/srv/config/mimir`
- `MIMIR_DATA_DIR=/srv/mimir-data`
- `MIMIR_S3_BUCKET=mimir-blocks`
- `MIMIR_S3_ACCESS_KEY=<encrypted in Dockhand>`
- `MIMIR_S3_SECRET_KEY=<encrypted in Dockhand>`
- `MIMIR_RETENTION_PERIOD=365d`

### Step 4 — Backfill Historical Prometheus TSDB Blocks (`mimirtool`)

If migrating historical blocks from `/srv/prometheus-data/data`:

1. Stop `prometheus` cleanly so its active WAL flushes into immutable ULID directories (`01*`).
2. Confirm `compactor_block_upload_enabled: true` is set under `limits:` in `mimir-config.yaml`, `/srv/mimir-data/compactor` exists (`chown 10001:10001`), and Mimir reports `ready`.
3. Prometheus compacts older history into multi-day blocks, whereas Mimir caps uploaded blocks at `24h` UTC boundaries. Split oversized blocks first, then upload them with `mimirtool backfill`:
   ```bash
   # 1. Split >24h Prometheus blocks into Mimir-compliant 24h UTC-aligned blocks
   sudo mkdir -p /srv/mimir-backfill-tmp && sudo chmod 777 /srv/mimir-backfill-tmp
   docker run --rm \
     -v /srv/prometheus-data/data:/input:ro \
     -v /srv/mimir-backfill-tmp:/output \
     docker.io/grafana/mimirtool:3.2.7 blocks split \
     --backend=filesystem \
     --filesystem.dir=/input \
     --output.dir=/output \
     --max-block-duration=24h \
     --block-concurrency=2 \
     --full \
     --verify-blocks

   # 2. Upload split blocks into Mimir
   BLOCKS=$(cd /srv/mimir-backfill-tmp && printf '/tsdb/%s ' 01*)
   docker run --rm --network monitoring_network \
     -v /srv/mimir-backfill-tmp:/tsdb:ro \
     docker.io/grafana/mimirtool:3.2.7 backfill \
     --address=http://mimir:9009 \
     --id=anonymous \
     $BLOCKS

   # 3. Clean up staging dir and restart Mimir so store-gateway loads the new bucket index immediately
   sudo rm -rf /srv/mimir-backfill-tmp
   docker restart mimir
   ```

### Step 5 — Grafana 13 Cutover & Verification

In **Grafana → Connections → Data sources → Prometheus**, edit the existing datasource **in-place** (keep its name and UID so all dashboards stay intact):
- **URL:** `http://mimir:9009/prometheus`
- **Prometheus type:** `Mimir`

```bash
# 1. Verify readiness over monitoring_network
docker exec grafana wget -qO- http://mimir:9009/ready

# 2. Verify active series, ingestion metrics, and loaded S3 blocks
docker exec grafana wget -qO- http://mimir:9009/metrics | grep -E 'cortex_ingester_memory_series|cortex_bucket_store_blocks_loaded'

# 3. Verify BinPool HDDs stay idle between 2h block flushes and 6h compactor runs
zpool iostat BinPool 5
```

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone | `UTC` |
| `MIMIR_CONFIG_DIR` | Host directory containing `mimir-config.yaml` | `/srv/config/mimir` |
| `MIMIR_DATA_DIR` | Host SSD directory for local 24h TSDB, sync cache, and compactor scratch (`chown 10001:10001`) | `/srv/mimir-data` |
| `MIMIR_S3_BUCKET` | RustFS S3 bucket name for long-term TSDB blocks (Versioning `OFF`) | `mimir-blocks` |
| `MIMIR_S3_ACCESS_KEY` | Scoped `mimir-svc` access key (injected via Dockhand vault) | *(secret)* |
| `MIMIR_S3_SECRET_KEY` | Scoped `mimir-svc` secret key (injected via Dockhand vault) | *(secret)* |
| `MIMIR_RETENTION_PERIOD` | Compactor S3 block retention (`0` disables deletion; e.g. `365d`, `730d`) | `365d` |

---

## 🔔 Alerting Integration

Mimir serves as the primary PromQL backend for **Grafana 13 Unified Alerting** (`19` PromQL rules alongside `2` Loki LogQL rules) provisioned declaratively in [`compose/grafana/provisioning/alerting/`](../grafana/provisioning/alerting/). Keeping rule evaluation in Grafana unifies Mimir metrics and Loki logs under a single Discord routing and silencing pipeline without duplicating Alertmanager state inside Mimir. All exported PromQL rules are syntax-checked on every PR via `docker.io/grafana/mimirtool:3.2.7 rules check` in [`validate-alerts.yml`](../../.github/workflows/validate-alerts.yml). See [`compose/grafana/README.md`](../grafana/README.md#-unified-alerting-mimir--loki--discord) for the full alert catalog and silencing runbook.
