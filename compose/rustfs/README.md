# RustFS — Centralized S3-Compatible Object Storage

**Related Architecture:** [`ADR-009`](../../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md) · [`ADR-002`](../../docs/adr/ADR-002-authentik-unified-iam.md) · [`Disaster Recovery Runbook`](../../docs/runbooks/disaster-recovery.md)

---

## Overview

**RustFS** (`rustfs/rustfs:1.0.7`, Apache 2.0) provides centralized, S3-compatible object storage for `205hlab` backed by the OpenZFS mirror pool (`BinPool`). It serves as the unified local S3 tier for:

- **Databasus** nightly PostgreSQL 18 backup archives (`databasus-backups`)
- **Dockhand** Restic volume snapshots (`dockhand-backups`)
- **Grafana Mimir** long-term TSDB blocks (`mimir-blocks`)
- **Future Workloads** such as Immich backup repositories (`immich-backups`) and S3-native applications

RustFS runs in **Single-Node Single-Drive (SNSD)** mode (`RUSTFS_VOLUMES=/data`) on a dedicated OpenZFS dataset (`BinPool/rustfs`), delegating drive redundancy, bit-rot protection, compression, and snapshots to ZFS without double-parity write amplification.

---

## Endpoints & Network Topology

| Endpoint | URL / Address | Network | Authentication |
| :--- | :--- | :--- | :--- |
| **S3 API (Internal Docker)** | `http://rustfs:9000` | `s3_network` | AWS SigV4 (`AccessKey` / `SecretKey`) |
| **S3 API (LAN HTTPS)** | `https://s3.internal.205hlab.com` | `traefik_network` (LAN-only DNS) | AWS SigV4 (`AccessKey` / `SecretKey`) — **No ForwardAuth** |
| **Web Management Console** | `https://s3-console.internal.205hlab.com` | `traefik_network` (LAN-only DNS) | **Native Authentik OIDC (Method 1)** |
| **Telemetry (OTLP Push)** | `http://mimir:9009/otlp` | `monitoring_network` | Internal bridge |

> [!IMPORTANT]
> The S3 API router (`s3.internal.205hlab.com`) intentionally omits Traefik's `authentik@docker` ForwardAuth middleware because S3 clients authenticate using AWS SigV4 request signing rather than browser sessions. Access is bounded to LAN via split-horizon Technitium DNS and scoped per-bucket IAM credentials.

---

## Host Prerequisites (One-Time Setup)

Run these commands once on the Ubuntu Server before deploying via Dockhand GitOps:

### 1. Create External `s3_network`

```bash
docker network create s3_network
```

### 2. Provision & Tune OpenZFS Dataset (`BinPool/rustfs`)

RustFS executes as non-root UID/GID **`10001:10001`**. Host bind mounts must be writable by that user:

```bash
sudo zfs create BinPool/rustfs
sudo zfs set atime=off compression=zstd recordsize=128k BinPool/rustfs
sudo mkdir -p /BinPool/rustfs/data /BinPool/rustfs/logs
sudo chown -R 10001:10001 /BinPool/rustfs
```

### 3. Split-Horizon DNS (Technitium)

Add internal `A` (or `CNAME`) records in the `internal.205hlab.com` zone pointing to the primary server:
- `s3.internal.205hlab.com`
- `s3-console.internal.205hlab.com`

### 4. Authentik OIDC Provider

1. In Authentik (`https://authentik.205hlab.com`), create a **Scope Mapping** (`Customization → Property Mappings → Create → Scope Mapping`) named `RustFS Policy Scope` with scope name `rustfs_policy`:
   ```python
   if request.user.is_superuser or ak_is_group_member(request.user, name="rustfs_admins"):
       return {"policy": ["consoleAdmin"]}
   return {"policy": ["readonly"]}
   ```
2. Create an **OAuth2/OpenID Provider** (`rustfs-oidc`) and **Application** (slug: `rustfs`):
   - **Client type:** Confidential
   - **Redirect URI:** `https://s3-console.internal.205hlab.com/rustfs/admin/v3/oidc/callback/default`
   - **Scopes:** `openid`, `profile`, `email`, and **`RustFS Policy Scope` (`rustfs_policy`)**
   - **Include claims in id_token:** Enabled
   - **Access Policy:** Bind to your admin group (e.g., `rustfs_admins` / `homelab_admins`).
3. Copy the **Client ID** and **Client Secret** into Dockhand's encrypted vault.
4. Because Technitium split-horizon DNS resolves `authentik.205hlab.com` to a private LAN IP, `RUSTFS_OUTBOUND_ALLOW_ORIGINS` is preconfigured in `compose.yaml` to allow `https://authentik.205hlab.com:443` and `http://mimir:9009` past RustFS's built-in SSRF egress filter.

### 5. Generate Root Credentials

```bash
chmod +x setup_secrets.sh && ./setup_secrets.sh
```

Store `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY` inside Dockhand's encrypted vault (never commit real secrets to Git).

---

## Recommended Buckets & Least-Privilege IAM Keys

Create dedicated buckets and scoped service access keys inside the RustFS Console (`https://s3-console.internal.205hlab.com`) rather than reusing root credentials across apps:

| Bucket Name | Consumer | Versioning | Recommended IAM Scope |
| :--- | :--- | :--- | :--- |
| `databasus-backups` | Databasus (`compose/databasus`) | Enabled | `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket` on `databasus-backups` |
| `dockhand-backups` | Dockhand Restic engine | Optional (Restic deduplicates) | Read/Write scoped to `dockhand-backups` |
| `mimir-blocks` | Grafana Mimir (`compose/mimir`) | **Disabled (OFF)** | `mimir-rw` policy scoped to `mimir-blocks` (`mimir-svc`) |
| `immich-backups` | Future Immich Restic/Rclone backup job | Optional | Read/Write scoped to `immich-backups` |

### Wiring Databasus to RustFS

Because `compose/databasus` is attached to `s3_network`, configure a new **S3 Storage** target in Databasus (`https://databasus.internal.205hlab.com`):
- **Endpoint:** `http://rustfs:9000`
- **Region:** `us-east-1`
- **Bucket:** `databasus-backups`
- **Path-Style Access:** Enabled (`true`)
- **Access Key / Secret Key:** Scoped `databasus-svc` key from RustFS Console

### Wiring Dockhand Restic Backups to RustFS

Either attach the host Dockhand container to `s3_network` (`docker network connect s3_network dockhand`) and use `http://rustfs:9000`, or use the LAN HTTPS endpoint `https://s3.internal.205hlab.com` with the `dockhand-backups` bucket and its scoped service key.

---

## Scanner & Capacity Tuning

RustFS `1.1.0` enforces tighter background capacity-scan deadlines and stricter usage-snapshot checks. The following defaults are configured in `compose.yaml` (and overridable via `.env`) for the OpenZFS `BinPool` dataset:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `RUSTFS_DRIVE_TIMEOUT_PROFILE` | `high_latency` | Widens baseline drive/capacity timeout defaults for ZFS/HDD pools. |
| `RUSTFS_CAPACITY_STAT_TIMEOUT` | `15` | Base cooperative budget (seconds) for object-capacity disk scans, preventing `capacity scan timed out` warnings (~4.4 s on default ~3 s budget). |
| `RUSTFS_CAPACITY_MAX_TIMEOUT` | `30` | Upper bound (seconds) for the dynamically adjusted capacity-scan budget. |
| `RUSTFS_SCANNER_SPEED` | `slow` | Throttles background scanner pacing to reduce ZFS I/O contention. |
| `RUSTFS_SCANNER_CYCLE` | `3600` | Sets the scanner cycle interval to 1 hour (up from ~4.4 min), reducing mid-traversal collisions (`scanner directory changed during traversal` / `usage_not_durable`) during active `databasus-backups` writes. |

---

## Verification

```bash
# Confirm container health
docker ps --filter "name=rustfs"
docker logs --tail 50 rustfs

# Test internal S3 health endpoint
docker exec rustfs curl -fsS http://127.0.0.1:9000/health
```
