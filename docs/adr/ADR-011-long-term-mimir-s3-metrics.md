# ADR-011: Adopt Grafana Mimir on RustFS S3 and Grafana Alloy for Long-Term Full LGTM Metrics

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` |
| **Date** | `2026-12` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Observability & Telemetry |
| **Related Stacks** | [`compose/mimir/`](../../compose/mimir/), [`compose/alloy/`](../../compose/alloy/), [`compose/rustfs/`](../../compose/rustfs/), [`compose/grafana/`](../../compose/grafana/), [`archived/compose/prometheus/`](../../archived/compose/prometheus/), [`disaster-recovery.md`](../runbooks/disaster-recovery.md) |

---

## Context and Problem Statement

`205hlab` previously stored time-series metrics in a standalone **Prometheus v3** container ([`archived/compose/prometheus/`](../../archived/compose/prometheus/)) pinned to a 30-day / 50 GB local retention cap on `/srv/prometheus-data` (the 480 GB ADATA SU630 QLC SSD, 100 TBW endurance, non-redundant). At an observed growth rate of **`6.7 GB` per 30 days** (~7.5–9 GB/month across 20 scrape targets and RustFS OTLP metrics), retaining **1 full year (`365d`)** or more of metrics locally would consume ~90–110 GB on an unmirrored consumer SSD.

Meanwhile, `205hlab` already operates:
1. **RustFS S3** ([ADR-009](ADR-009-centralized-rustfs-s3-object-storage.md)) backed by the redundant **2× 4 TB Hitachi Enterprise OpenZFS mirror (`BinPool`)**.
2. **Grafana Loki 3.7** + **Grafana Alloy v1.22** ([ADR-010](ADR-010-centralized-loki-alloy-logging.md)) + **Grafana 13**, leaving only the metrics TSDB and collector unification needed to complete a textbook **Full Grafana LGTM** (`Loki` + `Grafana` + `Mimir` + `Alloy`) observability stack.

Deploying a long-term S3 metrics backend in an apartment bare-metal homelab (`i7-3770`, 32 GB DDR3) must keep `BinPool`'s 7200 RPM HDDs silent outside infrequent sequential flushes, avoid breaking any of the 14 existing Grafana dashboards, preserve 30 days of existing Prometheus history, and respect the 32 GB RAM ceiling.

## Decision Drivers

- **1-Year+ Redundant Retention Off Local QLC SSD:** Offload long-term TSDB blocks (`365d` default via `MIMIR_RETENTION_PERIOD`, expandable to `730d` or `0`/unlimited anytime) onto `BinPool` via RustFS S3 (`mimir-blocks`).
- **Silent `BinPool` HDD Acoustics:** Unlike Loki log chunks (which stayed on local SSD in [ADR-010](ADR-010-centralized-loki-alloy-logging.md) to avoid continuous random seeks), metrics ingesters flush immutable blocks only **once every 2 hours**, and the compactor can be throttled to **`6h`** cycles while serving recent `1h`–`24h` queries from local SSD/RAM cache.
- **Full LGTM Consolidation & Zero-Plaintext Secrets:** Consolidate log collection and all 20 metrics scrape jobs into **Grafana Alloy** (`sys.env()` vault injection for authenticated targets) and retire standalone Prometheus to [`archived/compose/prometheus/`](../../archived/compose/prometheus/).
- **Lossless History & Zero Dashboard Breakage:** Backfill all existing 30-day (`6.7 GB`) Prometheus blocks via `mimirtool backfill` and preserve exact `job` labels and Grafana datasource UIDs.
- **Keep Existing cAdvisor CPU Tuning Intact:** cAdvisor in [`compose/prom-exporters/`](../../compose/prom-exporters/compose.yaml) already runs with `--docker_only=true`, `--store_container_labels=false`, `--enable_metrics=cpu,memory,network,diskIO,oom_event`, and `30s`/`2m` housekeeping intervals to prevent Traefik-label CPU spikes; avoid blind relabeling until post-cutover series audits identify real top consumers.

## Considered Options

1. **Option 1 (Chosen):** **Full Grafana LGTM (`Alloy` → `Grafana Mimir 3.2.7` monolithic `target: all` on RustFS S3)** and archive `compose/prometheus/`
2. **Option 2:** **Hybrid (`Prometheus 7d` `remote_write` → `Grafana Mimir` on RustFS S3)**
3. **Option 3:** **Thanos (`Prometheus` + `Sidecar` + `Store Gateway` + `Compactor`)** on RustFS S3
4. **Option 4:** **Expand Local Prometheus SSD Retention (`365d` / `120 GB`)**

### Options Analysis

#### Option 1 — Full Grafana LGTM (`Alloy` → `Grafana Mimir 3.2.7` on RustFS S3)
- **Pros:**
  - Net **0 extra containers** compared to running Prometheus alongside Mimir; saves ~0.6–1.0 GB RAM and ~10 GB SSD over Option 2.
  - Completes a unified **Grafana LGTM** architecture where Alloy handles both logs (`→ Loki`) and all 20 metric targets (`→ Mimir`) with Dockhand-injected `sys.env()` scrape credentials.
  - RustFS pushes OTLP metrics natively to Mimir (`http://mimir:9009/otlp`), and Mimir stores 24h local TSDB on SSD while flushing 2h blocks to `mimir-blocks` (`365d` retention, `compaction_interval: 6h`).
  - Staged cutover keeps `/srv/prometheus-data` intact for a 7-day rollback window before cleanup.
- **Cons:**
  - Requires translating the 20 jobs in `prometheus.yaml` to Alloy River (`metrics_scrape.alloy`) once.
  - Mimir does not downsample historical blocks like Thanos (~80–100 GB/year raw on the 4 TB mirror, ~2.5% pool usage).

#### Option 2 — Hybrid (`Prometheus 7d` `remote_write` → `Mimir S3`)
- **Pros:**
  - Zero scraper translation (`prometheus.yaml` unchanged).
- **Cons:**
  - Runs two TSDB heads concurrently (+1 container, higher RAM and SSD footprint) and defers the Full LGTM consolidation into a duplicate migration step later.

#### Option 3 — Thanos
- **Pros:**
  - Supports `5m`/`1h` historical downsampling.
- **Cons:**
  - Multi-container operational complexity (Sidecar, Store Gateway, Compactor, Querier) for negligible storage savings on a 4 TB ZFS mirror.

#### Option 4 — Expand Local Prometheus SSD Retention
- **Pros:**
  - Zero architectural change.
- **Cons:**
  - Consumes ~90–110 GB on a single unmirrored 480 GB QLC SSD without ZFS redundancy or bit-rot protection.

## Decision Outcome

**Chosen Option:** **Option 1 — Full Grafana LGTM (`compose/mimir/` `3.2.7` + `compose/alloy/` `v1.22.0` → RustFS S3 `mimir-blocks`)**

1. **Grafana Mimir ([`compose/mimir/`](../../compose/mimir/)):**
   - Runs `docker.io/grafana/mimir:3.2.7` in monolithic mode (`-target=all`, `multitenancy_enabled: false`, `no_auth_tenant: anonymous`) as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `stop_grace_period: 60s` (APC UPS safe), `/tmp` `tmpfs` (`64m`), and `1.5 CPU / 2G RAM` limits on `monitoring_network` + `s3_network` (zero host ports).
   - Stores active 24h TSDB and sync cache on `/srv/mimir-data` (SSD) with a `256 MiB` in-memory index cache; uploads 2h blocks to RustFS (`http://rustfs:9000`, `bucket_lookup_type: path`, bucket `mimir-blocks`).
   - Enforces `compaction_interval: 6h`, `cleanup_interval: 6h`, `deletion_delay: 2h`, `limits.compactor_blocks_retention_period: ${MIMIR_RETENTION_PERIOD:-365d}`, and `limits.compactor_block_upload_enabled: true` for `mimirtool backfill`.
   - **Critical RustFS Rule:** Object Versioning on `mimir-blocks` **must remain `OFF`** so Mimir Compactor deletions reclaim physical blocks instead of accumulating delete markers.
2. **Grafana Alloy ([`compose/alloy/`](../../compose/alloy/)):**
   - Bumped to `0.75 CPU / 1G RAM` limits and extended with `metrics_targets.alloy` (`prometheus.remote_write` to `http://mimir:9009/api/v1/push`) and `metrics_scrape.alloy` (all 20 scrape targets with 1:1 `job` label parity and `sys.env()` secrets for Dockhand, Home Assistant, and HAOS node-exporter).
3. **RustFS OTLP Telemetry ([`compose/rustfs/`](../../compose/rustfs/)):**
   - Updated `RUSTFS_OBS_ENDPOINT` default to `http://mimir:9009/otlp` and `RUSTFS_OUTBOUND_ALLOW_ORIGINS` to allowlist `http://mimir:9009`.
4. **Prometheus Retirement ([`archived/compose/prometheus/`](../../archived/compose/prometheus/)):**
   - Moved `compose/prometheus/` to `archived/compose/prometheus/` so `.github/workflows/validate-compose.yml` only validates active `compose/*/` stacks while preserving the reference compose and `prometheus.yaml` in-repo.

## Consequences

### Positive Consequences
- **1-Year+ Redundant Metrics Storage:** Metrics move off the single 480 GB QLC SSD onto the 2× 4 TB `BinPool` OpenZFS mirror with `365d` default retention (adjustable anytime without re-migration).
- **Quiet `BinPool` Acoustics & SSD Endurance:** 2-hour block uploads and 6-hour compactor cycles eliminate continuous HDD seeks, while 24h local TSDB keeps `/srv/mimir-data` around ~1–2 GB.
- **Full Grafana LGTM Stack:** Alloy unifies log and metric collection, and Grafana 13 queries Mimir (`http://mimir:9009/prometheus`) and Loki (`http://loki:3100`) seamlessly across all 14+ dashboards.

### Negative Consequences & Mitigations
- **Trade-off (Distroless Mimir Image Lacks `wget`/`sh`):** Upstream `grafana/mimir:3.2.7` cannot run shell-based Docker `HEALTHCHECK` probes.  
  **Mitigation:** Liveness is monitored externally by Alloy (`up{job="mimir"}` against `mimir:9009/metrics`) and `http://mimir:9009/ready` probes over `monitoring_network` (matching `postgres-exporter` in `compose/prom-exporters/`).
- **Trade-off (Local Single-Host Failure Domain on `BinPool`):** Like other RustFS buckets, `mimir-blocks` shares the primary server's physical failure domain.  
  **Mitigation:** Documented in [`disaster-recovery.md`](../runbooks/disaster-recovery.md) alongside scheduled offsite S3 replication (`rclone`).
- **Trade-off (Unclean Power Loss During 2h Ingester Window):** Up to 2 hours of unshipped TSDB chunks live in `/srv/mimir-data` WAL before S3 upload.  
  **Mitigation:** `/data/tsdb` persists on SSD (not `tmpfs`) and `stop_grace_period: 60s` allows the APC Back-UPS XS 950U / NUT shutdown sequence ([ADR-005](ADR-005-decouple-smart-home-haos-appliance.md)) to flush cleanly.

## Compliance & Verification (Fitness Functions)

- **CI Compose Validation:** [`.github/workflows/validate-compose.yml`](../../.github/workflows/validate-compose.yml) validates [`compose/mimir/compose.yaml`](../../compose/mimir/compose.yaml), [`compose/alloy/compose.yaml`](../../compose/alloy/compose.yaml), and [`compose/rustfs/compose.yaml`](../../compose/rustfs/compose.yaml) against their `example.env` templates.
- **Readiness & Scrape Parity:** `docker exec grafana wget -qO- http://mimir:9009/ready` returns `ready`; Alloy UI (`https://alloy.internal.205hlab.com`) shows all 20 targets `UP` and `cortex_ingester_memory_series` increments.
- **S3 Block Flushing & Quiet HDDs:** RustFS `mimir-blocks` receives 2-hour ULID block directories and `zpool iostat BinPool 5` shows zero continuous writes outside the 2h upload / 6h compactor windows.
- **Lossless Backfill:** `mimirtool blocks split` + `mimirtool backfill` uploads `/srv/prometheus-data/data/01*` (`cortex_bucket_store_blocks_loaded > 0`) and Grafana displays continuous history across existing dashboards.
