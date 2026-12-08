# ADR-010: Deploy Lean, Silent, SSD-Friendly Centralized Logging with Grafana Loki and Grafana Alloy

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` |
| **Date** | `2026-12` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Observability & Telemetry |
| **Related Stacks** | [`compose/loki/`](../../compose/loki/), [`compose/alloy/`](../../compose/alloy/), [`compose/grafana/`](../../compose/grafana/), [`archived/compose/prometheus/`](../../archived/compose/prometheus/), [`power-outage-and-storage-health.md`](../runbooks/power-outage-and-storage-health.md) |

---

## Context and Problem Statement

`205hlab` already collects rich time-series metrics via **Prometheus v3** ([`compose/prometheus/`](../../archived/compose/prometheus/)) and visualizes them in **Grafana 13** ([`compose/grafana/`](../../compose/grafana/)), while **CrowdSec** parses Traefik's JSON access log for behavioral IPS ([`compose/crowdsec/`](../../compose/crowdsec/)). However, investigating HTTP 4xx/5xx edge spikes, Authentik authentication failures, PostgreSQL 18 diagnostics, nightly `databasus-verifier` backup runs, RustFS S3 warnings, or Ubuntu host `journald` events (`sshd`, `sudo`, OpenZFS `zed`, APC UPS `nut`) still requires SSHing into the server and running ad-hoc `docker logs` or `journalctl` commands.

Centralizing logs in an apartment homelab running salvaged bare-metal hardware introduces strict physical constraints:

1. **Apartment Acoustics (`BinPool` HDDs Must Stay Silent):** The 2× 4 TB Hitachi Enterprise 7200 RPM HDDs backing `BinPool` and RustFS S3 ([ADR-009](ADR-009-centralized-rustfs-s3-object-storage.md)) produce audible seek chatter under continuous small random writes.
2. **Consumer SSD Endurance (480 GB ADATA SU630, 100 TBW):** Frequent small WAL appends or uncurated scraping of noisy media, DNS query, or utility containers (`jellyfin`, `servarr`, `qbittorrent`, `searxng`, `technitium`, `web-tools`, `wyoming`) would accelerate SSD wear unnecessarily.
3. **32 GB DDR3 RAM Ceiling & Hardening Standards:** The logging stack must fit inside tight cgroup limits, enforce zero-plaintext secrets and non-root/least-privilege boundaries, and protect any exposed debug UI with Authentik SSO ([ADR-002](ADR-002-authentik-unified-iam.md)).

## Decision Drivers

- **Zero Background HDD Seek Noise:** Keep `BinPool` / RustFS strictly for backups and cold object storage; never write continuous log chunks or compactor deletes to spinning disks.
- **Minimal SSD Write Amplification:** Offload Loki's Write-Ahead Log (WAL) to RAM `tmpfs`, batch writes in Alloy (`5s` / `1MiB`), relax chunk flush intervals (`chunk_idle_period: 1h`, `max_chunk_age: 2h`), and enforce automatic 14-day (`336h`) retention via Loki's compactor.
- **Curated, Opt-In Log Ingestion & Low Cardinality:** Scrape only security, identity, ingress, database, backup, and host-health streams via an explicit `loki.enable=true` Docker label, restricting Loki stream labels to a 5-label budget (`host`, `job`, `container`, `service`, `level`) while parsing JSON fields (`ClientHost`, `RequestPath`, `RouterName`) at query time.
- **Modern Supported Tooling:** Use **Grafana Alloy** (`v1.22.0`) instead of deprecated Promtail, and **Grafana Loki** (`3.7.11`) single-binary TSDB `v13`.

## Considered Options

1. **Option 1 (Chosen):** Local SSD **Grafana Loki 3.7.11** (single-binary TSDB `v13`, RAM `tmpfs` WAL, 14-day compactor) + separate **Grafana Alloy v1.22.0** (modular `alloy.d/`, opt-in `loki.enable=true`)
2. **Option 2:** **Grafana Loki** backed by **RustFS S3** on `BinPool` ([ADR-009](ADR-009-centralized-rustfs-s3-object-storage.md))
3. **Option 3:** **Elasticsearch / OpenSearch + Logstash/Filebeat** (ELK Stack)
4. **Option 4:** **Grafana Promtail** + **Loki**
5. **Option 5:** **Dozzle** / Ad-hoc `docker logs` & `journalctl` Over SSH

### Options Analysis

#### Option 1 — Local SSD Loki (RAM `tmpfs` WAL) + Modular Opt-In Alloy
- **Pros:**
  - Zero HDD I/O (`BinPool` remains idle and silent between nightly Databasus/Restic backups).
  - RAM `tmpfs` (`/wal`, `256m`) eliminates constant small SSD WAL writes, while `chunk_idle_period: 1h` / `max_chunk_age: 2h` and Alloy `5s`/`1MiB` batching convert log ingestion into infrequent, Snappy-compressed sequential SSD writes.
  - Separate `compose/loki/` and `compose/alloy/` stacks decouple storage lifecycle from collector pipelines and simplify independent upgrades via Dockhand GitOps.
  - Modular `/etc/alloy/alloy.d/` configuration keeps Traefik JSON, opt-in Docker, and filtered `journald` cleanly isolated and ready for future sources (e.g., OpenWrt syslog).
- **Cons:**
  - Unclean power loss without graceful shutdown could lose up to 1–2 hours of buffered logs sitting in RAM `/wal`.
  - Requires explicit `loki.enable=true` opt-in labels on curated services.

#### Option 2 — Loki Backed by RustFS S3 on `BinPool`
- **Pros:**
  - Offloads chunk storage off the ADATA SU630 SSD onto the 4 TB ZFS mirror.
- **Cons:**
  - Continuous chunk uploads, TSDB index shipping, and hourly compactor deletes wake up and seek the 7200 RPM Hitachi HDDs around the clock, violating the apartment acoustic constraint.

#### Option 3 — Elasticsearch / OpenSearch
- **Pros:**
  - Rich full-text inverted indexing and Kibana/OpenSearch Dashboards.
- **Cons:**
  - High idle RAM consumption (2–4+ GB JVM heap), heavy SSD IOPS for Lucene segment merges, and redundant UI outside Grafana 13.

#### Option 4 — Grafana Promtail + Loki
- **Pros:**
  - Simple legacy YAML syntax.
- **Cons:**
  - Promtail is officially deprecated by Grafana Labs in favor of Grafana Alloy.

#### Option 5 — Dozzle / Ad-hoc CLI Inspection
- **Pros:**
  - Near-zero resource footprint.
- **Cons:**
  - No historical log retention across container recreates, no unified correlation alongside Prometheus metrics in Grafana, and no query-time LogQL JSON analytics over Traefik access logs.

## Decision Outcome

**Chosen Option:** **Option 1 — Separate `compose/loki/` (`3.7.11`) and `compose/alloy/` (`v1.22.0`) stacks**

1. **Grafana Loki (`compose/loki/`):**
   - Runs as non-root `10001:10001` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, native `["CMD", "/usr/bin/loki", "-health"]` probe, and `1.0 CPU / 1G RAM` limits on `monitoring_network` only (zero host ports).
   - Stores TSDB `v13` index and Snappy-compressed chunks on local SSD bind mount `/srv/loki-data` (`/loki`), with `/wal` (`256m`) and `/tmp` (`64m`) mounted on RAM `tmpfs`.
   - Enforces `336h` (**14-day**) retention via `compactor` (`compaction_interval: 1h`, `retention_enabled: true`, `delete_request_store: filesystem`), `chunk_idle_period: 1h`, `max_chunk_age: 2h`, and `max_streams_per_user: 1000`.
2. **Grafana Alloy (`compose/alloy/`):**
   - Loads modular pipelines from `/srv/config/alloy` → `/etc/alloy/alloy.d/` (`common.alloy`, `targets.alloy`, `logs_traefik.alloy`, `logs_docker.alloy`, `logs_journald.alloy`), persists checkpoints in `alloy-data` (`--storage.path=/var/lib/alloy/data`), and exposes its debug component UI LAN-only at `https://alloy.internal.205hlab.com` gated by `authentik@docker` ForwardAuth ([ADR-002](ADR-002-authentik-unified-iam.md)).
   - **Curated Sources Only:**
     - **Traefik JSON Access Logs** (`/var/log/traefik/access.log:ro`): parses UTC `StartUTC` and derives `level` from `DownstreamStatus`, keeping `ClientHost`/`RequestPath`/`RouterName` inside JSON for query-time `| json`.
     - **Opt-In Docker Containers (`loki.enable=true`):** `traefik`, `crowdsec`, `authentik-server`, `authentik-worker`, `postgres`, `databasus`, `databasus-verifier`, and `rustfs` *(filtered in Alloy to `warn`/`error`/`fatal`/`panic`/`crit` only)*.
     - **Ubuntu `journald`:** filtered strictly to `ssh`/`sshd`, `sudo`, `docker`/`containerd`, `zfs`/`zed`, `nut`/`upsmon`, and `kernel`.
3. **Observability Integration:**
   - **Prometheus** scrapes `loki:3100/metrics` and `alloy:12345/metrics`.
   - **Grafana** connects to Loki (`http://loki:3100` over `monitoring_network`, configured directly in Grafana UI without modifying `compose/grafana/`) and pulls the two versioned starter dashboards (`loki-security-ingress-logs.json`, `loki-platform-host-logs.json`) in [`grafana-dashboards/logs/`](../../grafana-dashboards/logs/) via Grafana 13 Git Sync (`dashboard.grafana.app/v1`).

## Consequences

### Positive Consequences
- **Silent HDDs & Low SSD Wear:** `BinPool` sees zero logging traffic, while RAM `tmpfs` WAL + 1–2 hour chunk flushes + opt-in filtering keep daily SSD writes minimal.
- **Unified Correlation in Grafana:** Operators can pivot directly between Prometheus metrics and Traefik/CrowdSec/Authentik/PG18/Databasus/journald logs inside a single Authentik-authenticated Grafana UI.
- **Upgrade & Maintenance Isolation:** Loki storage and Alloy collection pipelines upgrade independently in Dockhand and are tracked via FreshRSS Release Sentinel.

### Negative Consequences & Mitigations
- **Trade-off (Volatile RAM WAL on Unclean Power Cut):** Logs buffered in `/wal` (`tmpfs`) not yet flushed to `/loki/chunks` would be lost on an instantaneous power loss.  
  **Mitigation:** The host is protected by the **APC Back-UPS XS 950U** monitored by NUT on the decoupled HAOS appliance ([ADR-005](ADR-005-decouple-smart-home-haos-appliance.md)); Loki sets `flush_on_shutdown: true` paired with `stop_grace_period: 60s` so graceful container stops during UPS shutdown flush the RAM WAL cleanly to SSD.
- **Trade-off (Alloy Read Access to Docker Socket & Host Journal):** Reading `/var/run/docker.sock` and `/var/log/journal` requires elevated read access inside the Alloy container.  
  **Mitigation:** All host mounts (`/var/run/docker.sock`, `/var/log/journal`, `/run/log/journal`, `/etc/machine-id`, `/var/log/traefik`, `/srv/config/alloy`) are strictly `:ro`, `no-new-privileges:true` is enforced, cgroup limits (`0.5 CPU / 512M RAM`) are applied, and the HTTP UI (`:12345`) is LAN-only behind `authentik@docker` ForwardAuth.

## Compliance & Verification (Fitness Functions)

- **CI Schema & Network Validation:** [`.github/workflows/validate-compose.yml`](../../.github/workflows/validate-compose.yml) validates [`compose/loki/compose.yaml`](../../compose/loki/compose.yaml) and [`compose/alloy/compose.yaml`](../../compose/alloy/compose.yaml) against their `example.env` templates.
- **Runtime Health & `tmpfs` Verification:** `docker exec loki /usr/bin/loki -health` passes; `docker inspect loki --format '{{json .HostConfig.Tmpfs}}'` confirms `/wal` is RAM-backed; `docker exec prometheus wget -qO- http://alloy:12345/metrics` confirms `loki_write_sent_entries_total` increments without `BinPool` disk I/O.
- **Cardinality & Label Audit:** Loki labels via `http://loki:3100/loki/api/v1/labels` contain only low-cardinality keys (`host`, `job`, `container`, `service`, `level`, `service_name`).
