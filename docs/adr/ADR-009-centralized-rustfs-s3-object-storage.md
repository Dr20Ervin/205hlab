# ADR-009: Adopt RustFS (SNSD on OpenZFS) as Centralized S3 Object Storage

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` |
| **Date** | `2026-12` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Data Tier & Backup Architecture |
| **Related Stacks** | [`compose/rustfs/`](../../compose/rustfs/), [`compose/databasus/`](../../compose/databasus/), [`archived/compose/prometheus/`](../../archived/compose/prometheus/), [`disaster-recovery.md`](../runbooks/disaster-recovery.md) |

---

## Context and Problem Statement

`205hlab` backs up PostgreSQL 18 databases via **Databasus** onto raw OpenZFS bind mounts (`/BinPool/backups/postgres`) and snapshots non-database volumes via **Dockhand's** built-in Restic engine. As the homelab grows to include additional backup targets (e.g., future **Immich** backup repositories, appliance archives, and S3-capable self-hosted apps), managing ad-hoc host bind mounts introduces permission sprawl, lacks per-application IAM isolation, and prevents standardized S3-native backup pipelines that can later replicate cleanly to offsite cloud object storage (Backblaze B2 / Cloudflare R2).

The primary Ubuntu Server (`i7-3770`, 32 GB DDR3) operates a single **2× 4 TB OpenZFS mirror (`BinPool`)** that already provides drive-level redundancy, copy-on-write bit-rot checksums, compression, and snapshots. Any S3 layer must remain lightweight, avoid double-parity write amplification on top of ZFS, and integrate with `205hlab`'s existing **Traefik v3**, **Authentik SSO**, **Technitium split-horizon DNS**, and **Prometheus v3** stacks.

## Decision Drivers

- **Permissive Open-Source Licensing:** Avoid AGPLv3 restrictions and community feature paywalls.
- **Minimal RAM/CPU Footprint:** Fit comfortably within the 32 GB DDR3 host budget (`2 CPU / 2 GB RAM` cgroup ceiling).
- **Zero Double-Parity Overhead on OpenZFS:** Let OpenZFS handle mirroring, checksumming, compression, and snapshots rather than stacking software erasure coding across subdirectories of the same physical mirror.
- **Strict Network & Auth Hygiene:** Isolate container-to-container S3 traffic on a dedicated bridge network (`s3_network`), keep endpoints LAN-only (`*.internal.205hlab.com`), protect the Web Console with native Authentik OIDC (Method 1, [ADR-002](ADR-002-authentik-unified-iam.md)), and keep the S3 API free of ForwardAuth so AWS SigV4 clients function reliably.
- **Native Telemetry Without Sidecar Bloat:** Reuse Prometheus v3's built-in OTLP receiver (`--web.enable-otlp-receiver`) instead of running a separate OpenTelemetry Collector, Tempo, Jaeger, or Loki stack.

## Considered Options

1. **Option 1 (Chosen):** **RustFS** in Single-Node Single-Drive (SNSD) mode on dedicated OpenZFS dataset `BinPool/rustfs`
2. **Option 2:** **MinIO** (Community Edition)
3. **Option 3:** **SeaweedFS** (S3 Gateway + Master/Volume/Filer)
4. **Option 4:** **Garage** (Geo-distributed Rust S3)
5. **Option 5:** **Raw Host Bind Mounts** (Status Quo)

### Options Analysis

#### Option 1 — RustFS (SNSD on OpenZFS `BinPool/rustfs`)
- **Pros:**
  - Apache 2.0 license with full S3 API compatibility and built-in Web Management Console.
  - Lightweight Rust binary with low idle memory usage and high throughput for both large database dumps and Restic pack files.
  - SNSD mode (`RUSTFS_VOLUMES=/data`) eliminates erasure-coding parity overhead on top of `BinPool`'s existing 2× 4 TB ZFS mirror.
  - Native OIDC support for Authentik SSO on the Console and OTLP push metrics compatible with Prometheus v3's `--web.enable-otlp-receiver`.
- **Cons:**
  - SNSD deployments cannot be expanded in-place to multi-drive erasure-coding pools; scaling to multi-node/multi-drive later requires bucket replication (`mc mirror` / `rclone`).
  - Younger ecosystem than SeaweedFS or legacy MinIO, requiring pinned semantic version tags (`rustfs/rustfs:1.0.5`) and staged upgrades.

#### Option 2 — MinIO
- **Pros:**
  - Mature, widely documented S3 API and tooling (`mc`).
- **Cons:**
  - AGPLv3 license and progressive removal/gating of community console and enterprise management features make it an undesirable long-term baseline for a self-hosted homelab.

#### Option 3 — SeaweedFS
- **Pros:**
  - Battle-tested Apache 2.0 engine optimized for billions of small files.
- **Cons:**
  - Multi-component architecture (master, volume, filer, S3 gateway) adds unnecessary operational and RAM overhead for a single bare-metal ZFS node.

#### Option 4 — Garage
- **Pros:**
  - Extremely lightweight Rust implementation designed for geo-distributed multi-node clusters.
- **Cons:**
  - AGPLv3 license, lacks a built-in administrative web console out of the box, and its primary strength (multi-site WAN clustering) is unused on a single-node server.

#### Option 5 — Raw Host Bind Mounts
- **Pros:**
  - Zero additional containers or memory usage.
- **Cons:**
  - No per-application IAM key scoping, no S3 bucket versioning/lifecycle rules, and no standardized S3 interface for Databasus, Dockhand Restic, or future offsite bucket replication.

## Decision Outcome

**Chosen Option:** **Option 1 — RustFS (`rustfs/rustfs:1.0.5`) in SNSD mode on `BinPool/rustfs`**

1. **Storage Topology:** Dedicated OpenZFS dataset `BinPool/rustfs` (`atime=off`, `compression=zstd`, `recordsize=128k`, owned by `10001:10001`) mounted at `/data` (SNSD) and `/logs` (`RUSTFS_OBS_LOG_DIRECTORY=/logs`).
2. **Network Microsegmentation:** Introduced a new external Docker bridge network **`s3_network`** (mirroring `postgres_network`). Consumers such as `databasus` attach to `s3_network` and reach RustFS directly at `http://rustfs:9000`.
3. **Split Routing, SSRF Egress Allowlist & Bounded Auth Exception (ADR-002):**
   - **Web Console (`https://s3-console.internal.205hlab.com` → `:9001`):** LAN-only via Technitium split-horizon DNS and protected by **Native Authentik OIDC (Method 1)** using a dedicated `rustfs_policy` scope mapping (`policy` ID-token claim → `consoleAdmin` / `readonly`). Because Technitium split-horizon DNS resolves `authentik.205hlab.com` to a private LAN IP, `RUSTFS_OUTBOUND_ALLOW_ORIGINS` explicitly allowlists `https://authentik.205hlab.com:443` and `http://prometheus:9090` past RustFS's built-in SSRF egress filter.
   - **S3 API (`https://s3.internal.205hlab.com` → `:9000`):** LAN-only via Technitium split-horizon DNS and intentionally **exempt from Traefik `authentik@docker` ForwardAuth**, because programmatic S3 clients authenticate via AWS SigV4 per-bucket IAM keys rather than browser cookies.
4. **Observability:** Enabled `--web.enable-otlp-receiver` on [`compose/prometheus/`](../../archived/compose/prometheus/compose.yaml) so RustFS pushes OTLP metrics directly to `http://prometheus:9090/api/v1/otlp` over `monitoring_network`.

## Consequences

### Positive Consequences
- **Least-Privilege Backup Isolation:** Databasus (`databasus-backups`), Dockhand Restic (`dockhand-backups`), and future workloads each receive scoped IAM credentials restricted to their own buckets.
- **3-2-1 Offsite Readiness:** Standardizing local backups onto S3 buckets makes scheduled encrypted offsite replication (Backblaze B2 / Cloudflare R2 via `rclone`) trivial to add without reconfiguring individual apps.
- **Zero Extra Observability Containers:** Prometheus v3 ingests RustFS OTLP telemetry natively.

### Negative Consequences & Mitigations
- **Trade-off (Local Single-Host Failure Domain):** Storing S3 buckets on `BinPool` still shares the primary server's physical failure domain.  
  **Mitigation:** Documented explicitly in [`disaster-recovery.md`](../runbooks/disaster-recovery.md) as the local S3 staging tier; offsite cloud replication and secondary offline copies remain mandatory for true 3-2-1 protection.
- **Trade-off (SNSD Non-Expandability):** Cannot add raw disks to the SNSD volume in-place.  
  **Mitigation:** OpenZFS handles underlying pool expansion transparently (`zpool` vdev growth), and S3 bucket replication (`rclone` / `mc mirror`) provides a clean migration path if moving to a multi-node cluster later.

## Compliance & Verification (Fitness Functions)

- **CI Schema & Network Validation:** [`.github/workflows/validate-compose.yml`](../../.github/workflows/validate-compose.yml) bootstraps `s3_network` and validates [`compose/rustfs/compose.yaml`](../../compose/rustfs/compose.yaml) and [`compose/databasus/compose.yaml`](../../compose/databasus/compose.yaml) against their `example.env` templates.
- **Zero-Plaintext Secrets:** `RUSTFS_ACCESS_KEY`, `RUSTFS_SECRET_KEY`, and OIDC client credentials enforce `${VAR:?error}` guards and are injected via Dockhand's encrypted vault ([ADR-004](ADR-004-dockhand-gitops-continuous-deployment.md)).
- **Runtime Health & Telemetry:** `rustfs` container healthcheck verifies both `:9000/health` and `:9001/rustfs/console/health`, and Prometheus ingests `service.name=rustfs` OTLP metrics.
