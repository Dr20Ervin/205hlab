# Disaster Recovery & PostgreSQL Restore Verification Runbook

> [!NOTE]
> **Operational Purpose:**  
> This runbook defines `205hlab`'s **Recovery Point Objectives (RPO)**, **Recovery Time Objectives (RTO)**, automated **Databasus Restore Verification (`databasus-verifier`)**, on-demand manual restore drills, single-database rollbacks, and full bare-metal cold rebuild recovery.  
> **Navigation:** [`Runbooks Index`](README.md) · **Related Architecture:** [`ADR-001`](../adr/ADR-001-centralized-postgresql-18.md) · [`compose/postgres/`](../../compose/postgres/) · [`compose/databasus/`](../../compose/databasus/)

---

## 📊 Service Recovery Objectives (RPO & RTO Matrix)

| Tier | Workload / Component | Backup & Resilience Mechanism | RPO *(Max Data Loss)* | Target RTO *(Recovery Time)* |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 0: Split-Horizon DNS** | Technitium DNS (`internal.205hlab.com`, LAN DNS) | Real-time RFC Catalog Zone replication to `technitium-aux` on HAOS ([ADR-003](../adr/ADR-003-split-horizon-technitium-dns.md)) | **~0 min** *(AXFR/IXFR)* | **0 min** *(Automatic LAN failover to ASUS X540SA)* |
| **Tier 1: Compose & Stateless Ingress** | All 22 `compose.yaml` templates, Traefik, SearXNG, Web Tools | GitHub (`Dr20Ervin/205hlab`) + Dockhand Encrypted Vault ([ADR-004](../adr/ADR-004-dockhand-gitops-continuous-deployment.md)) | **0 min** *(Git-tracked)* | **< 10 min** *(Git sync / clone + `docker compose up -d`)* |
| **Tier 2: Central Relational Tier** | PostgreSQL 18 (`authentik`, `vaultwarden`, `paperless`, `mealie`, `freshrss`, `*arr`, `qui`, `resume`, `speedtest`, `vikunja`, `umami`) | Automated **daily** scheduled dumps to `BinPool` datasets + **After backup** restore verification via **Databasus** (`databasus-verifier`) | **24 hours** *(Daily schedule)* | **< 15 min** *(Single DB rollback)* / **< 30 min** *(Full PG18 cluster rebuild)* |
| **Tier 3: Network & Appliance Configs** | OpenWrt router `.tar.gz`, HAOS `.tar`, Technitium `.zip`, Dockhand `/app/data` + master key | Manual LuCI exports, HAOS snapshots, Technitium admin backups, Dockhand volume archives | **Manual cadence** *(Weekly / monthly export)* | **< 15 min** *(Upload / restore archive)* |
| **Tier 4: File Assets & Non-DB State** | Paperless-ngx source PDFs (`media/`), `*arr` `<ApiKey>` values, Bazarr SQLite config | OpenZFS `BinPool` storage datasets + manual multi-device copies + personal password manager | **Manual cadence** *(Multi-device sync)* | **15–30 min** *(File copy / key paste)* |
| **Tier 5: Bulk Media & OpenZFS Pool** | Jellyfin / Servarr media libraries on `BinPool` | OpenZFS 2× 4 TB mirror (hardware redundancy against single-drive loss) + [`zfs-pool-recovery.md`](zfs-pool-recovery.md) | **0 min** *(Single-drive fault or RO rescue)* | **30–60 min** *(Single-drive swap & resilver)* / **~5–10h** *(Mirror-split pool rebuild)* |

---

## 📦 Homelab Backup Classification & Storage Inventory

The homelab combines automated database snapshots, Git-tracked infrastructure, appliance exports, and manual multi-device redundancy across five distinct operational layers:

### 1. Centralized Relational Tier (`RustFS S3` on `BinPool` via Databasus)
- **Engine & Schedule:** **Databasus** (`databasus.internal.205hlab.com`) coordinates automated **daily** encrypted database dumps across all three database engines:
  - **PostgreSQL 18 (`postgres_network`):** All tenant databases on `postgres:18.7` (`authentik`, `vaultwarden`, `paperless`, `mealie`, `freshrss`, `qui`, `reactive-resume`, `speedtest_tracker`, `vikunja`, `umami`, and the Servarr suite).
  - **MariaDB 11.6 (`db_backup`):** `uptime-kuma-db` (`uptime_kuma`).
  - **TimescaleDB PG18 (`db_backup`):** `tracearr-db` (`tracearr-main`).
- **Primary Storage Target:** Encrypted backups are written over the isolated `s3_network` directly to **RustFS** (`http://rustfs:9000`, versioned `databasus-backups` bucket backed by OpenZFS `BinPool/rustfs`), with 3-month retention.
- **Automated Verification:** The official containerized **`databasus-verifier`** agent automatically tests PostgreSQL backup archives into an ephemeral PostgreSQL 18 container, validates schemas and table row counts, logs results in the **Restore verifications** tab, and tears down the container.
- **Secondary Replication:** Buckets on `BinPool/rustfs` are staged for scheduled encrypted offsite replication (Backblaze B2 / Cloudflare R2) alongside secondary offline LAN copies.

### 2. Declarative Infrastructure & Observability (Git & Dashboards)
- **Compose Stacks:** All 34 production Docker Compose stacks are version-controlled in GitHub (`Dr20Ervin/205hlab`). Any host can reconstruct the full container topography in minutes.
- **Grafana Dashboards:** All 27 Grafana dashboards are exported as declarative JSON in [`grafana-dashboards/`](../../grafana-dashboards/README.md) across 7 standardized folders (`network/`, `core/`, `hardware/`, `home-assistant/`, `saas/`, `logs/`, `traces/`) and synced continuously via **Grafana 13.4 Git Sync**.
- **Secrets Management:** Injected at deploy time from **Dockhand's built-in encrypted vault** (zero plain-text `.env` on disk).

### 3. Perimeter, Network & Smart Home Appliances (Out-of-Band State)
- **OpenWrt Gateway Router (Xiaomi Redmi AX6S):** Periodic `.tar.gz` archive exported via LuCI (`System → Backup / Flash Firmware`) or `sysupgrade -b`. Preserves custom VLAN trunking, firewall forwarding zones, Cloudflare `iptables` origin allowlists, DHCP static leases, and port forwarding rules. Backups are downloaded and archived in `/BinPool/backup-manual/openwrt/`.
- **Home Assistant OS Appliance (ASUS X540SA):** Full HAOS `.tar` backup created before OS or add-on upgrades and copied off-device. Preserves Home Assistant Core, the SONOFF Zigbee 3.0 coordinator network/pairing state, NUT Server configuration, and `technitium-aux`. Backups are archived in `/BinPool/backup-manual/haos/`.
- **Technitium DNS Settings (`technitium` + `technitium-aux`):** While authoritative zone records continuously replicate via the RFC Catalog Zone (`cluster-catalog.dns.205hlab.com`), full settings archives (`.zip`) are periodically exported via `Administration → Backup & Restore` to preserve ad-blocklist subscriptions, upstream DNS-over-HTTPS forwarders, TSIG keys, and Authentik OIDC configurations. Backups are stored in `/BinPool/backup-manual/technitium/`.

### 4. Centralized Local S3 Object Storage (`BinPool/rustfs` via RustFS)
- **Engine & Storage Topology:** **RustFS** (`compose/rustfs/`, [ADR-009](../adr/ADR-009-centralized-rustfs-s3-object-storage.md)) runs in SNSD mode on a dedicated OpenZFS dataset (`BinPool/rustfs`, `compression=zstd`, `atime=off`, owned by `10001:10001`).
- **Bucket Isolation:** Each producer writes to its own least-privilege bucket over the isolated `s3_network` (`http://rustfs:9000`) or LAN-only HTTPS (`https://s3.internal.205hlab.com`):
  - `databasus-backups` — Versioned S3 mirror/target for Databasus PostgreSQL 18 dumps.
  - `dockhand-backups` — Encrypted Restic repository for Dockhand volume snapshots (`FEAT_BACKUPS_ENABLED=true`).
  - `mimir-blocks` — Unversioned long-term TSDB blocks (`365d` retention) for Grafana Mimir (`compose/mimir/`, `mimir-rw` IAM policy). Pointing a fresh Mimir container to this bucket automatically restores all historical metrics without manual import.
  - `immich-backups` *(planned)* — Future Restic/Rclone backup repository for photo/media libraries.
- **3-2-1 Failure Domain Note:** Because `BinPool/rustfs` resides on the primary server's OpenZFS mirror, local S3 provides IAM isolation, versioning, and an S3-native interface — **not** an offsite copy. Pool-level OpenZFS metadata corruption affects `BinPool/rustfs` simultaneously (see [`zfs-pool-recovery.md`](zfs-pool-recovery.md) for emergency read-only extraction and Tier-1 `/srv` SSD staging). True 3-2-1 resilience still requires secondary offline LAN copies and scheduled encrypted replication (`rclone`) from RustFS buckets to offsite cloud object storage (Backblaze B2 / Cloudflare R2).

### 5. Dockhand GitOps Engine & Credentials Vault
- **Data Volume (`dockhand_data`):** Dockhand stores its internal SQLite database, Git repository connections, sync schedules, and encrypted secret provider vault inside `/app/data`.
- **Backup Procedure:** The `dockhand_data` volume is periodically archived to `/BinPool/backup-manual/dockhand/` (and snapshotted to RustFS `dockhand-backups` via Restic), while Dockhand's master encryption key is kept securely inside a personal password manager (iCloud Passwords).
- **Built-in Restic Engine:** Dockhand's built-in volume snapshot engine (`FEAT_BACKUPS_ENABLED=true`) targets the `dockhand-backups` bucket on RustFS to snapshot stateful non-database volumes (including `vaultwarden-data` for encrypted attachments, `config.json`, and `rsa_key.pem`).
- **Vaultwarden Break-Glass Rule:** Because Vaultwarden depends on PostgreSQL 18, Traefik, Authentik, and Dockhand, never store the sole copy of bootstrap recovery secrets inside Vaultwarden alone; retain an offline / iCloud Passwords break-glass copy of the Vaultwarden Master Password, Dockhand master key, and PostgreSQL/Authentik emergency credentials alongside periodic encrypted Bitwarden JSON exports.

### 6. Media, File Assets & Servarr Non-DB State
- **Servarr Configuration:** Because all indexers, download clients, quality definitions, series, and movies live inside PostgreSQL 18, database recovery restores 99% of `*arr` state. The only non-database state consists of:
  - `<ApiKey>` strings in `/config/config.xml` (stored in personal password manager).
  - **Bazarr** subtitles database, which uses SQLite (`bazarr_data:/config` in [`compose/servarr/compose.yaml`](../../compose/servarr/compose.yaml)) and has automated weekly `.zip` backups enabled in its settings.
- **Paperless-ngx Document Originals:** The PostgreSQL `paperless` database holds OCR search tokens and metadata; raw scanned PDF originals in `paperless_media` reside on `BinPool` and are manually synchronized across secondary physical drives.

---

## 🏗️ Decoupled Backup & Automated Verification Architecture

```mermaid
flowchart TD
    subgraph DatabasusStack["compose/databasus/ (Failure-Independent Backup & Verification Stack)"]
        DBU["Databasus (v3.65.0)\ndatabasus.internal.205hlab.com\n(Bound to 127.0.0.1:4005)"]
        VER["databasus-verifier (network_mode: host)\n./verification-agent run\n(Budget: 2 CPU · 2 GB RAM · 25 GB Disk · 1 Job)"]
        EPHEM[("Ephemeral PG 18 Container\nHost Loopback: 127.0.0.1:random-port\nCreated & Destroyed per Job")]
        STORE["${DATABASUS_BACKUP} (BinPool)\nDaily PostgreSQL Dumps"]
        
        DBU -->|Scheduled Backups| STORE
        VER <-->|"Host Loopback: 127.0.0.1:4005\n(--allow-insecure-http)"| DBU
        VER -->|"Spins up / Tears down\n(/var/run/docker.sock)"| EPHEM
    end

    subgraph PostgresStack["compose/postgres/ (Production Relational Tier)"]
        PROD[("postgres (205hlab-pgdb)\n--data-checksums · 13 Tenant DBs")]
        ADM["Adminer (:8080)\nadminer.internal.205hlab.com"]
        
        ADM -->|Inspect Prod| PROD
    end

    DBU <-->|postgres_network| PROD
```

**Why Databasus + `databasus-verifier` follow this design:**
1. **Availability During Outages:** Stopping or upgrading `postgres` (`205hlab-pgdb`) never stops `databasus` — backup archives and the restore UI remain accessible during database recovery.
2. **Proof Beyond Checksums:** Checksums only prove archive bits didn't flip; **`databasus-verifier`** automatically restores each backup into an ephemeral `postgres:18` container, validates schema and per-table row counts against the source, tears the throwaway container down (zero idle DB RAM wasted), and logs every attempt in Databasus's **Restore verifications** tab.
3. **Strict Ingress Security & DooD Loopback Resolution:** `databasus-verifier` runs with `network_mode: host` to eliminate Docker-out-of-Docker network isolation timeouts when connecting to ephemeral PostgreSQL test containers on `127.0.0.1:<random-port>`. It communicates with Databasus over host loopback (`http://127.0.0.1:4005 --allow-insecure-http`), completely bypassing Traefik/Authentik without exposing port 4005 to LAN or WAN.

---

## ⚠️ Five Critical Rules Before Any Restore

> [!CAUTION]
> Always verify these five preconditions before touching a production PostgreSQL database:

1. **Always Stop the Target Application Container First:**  
   Never restore into a production database while the consuming container (`mealie`, `paperless`, `authentik`, `sonarr`, etc.) is running. Open connection pools block `DROP DATABASE` / `CREATE DATABASE` and background workers can immediately overwrite or corrupt freshly restored rows.
2. **Match Role Ownership (`db-init.sql` vs. Ephemeral Drills):**  
   Each production database is owned by a dedicated role (`authentik_app`, `paperless_app`, `mealie_app`, `sonarr_app`, etc.).
   - For **Production / Full Cluster Recovery:** Execute `db-init.sql` first so roles exist before importing.
   - For **Manual CLI Ephemeral Drills:** Either create the matching role first OR pass `--no-owner --no-privileges` (on custom/tar `pg_restore` dumps) into a throwaway test database.
3. **Always Verify Block Checksums After Production Recovery:**  
   Production `postgres` initializes with `POSTGRES_INITDB_ARGS=--data-checksums`. Run a `pg_stat_database` query after every production restore to confirm `checksum_failures = 0`.
4. **Take a Pre-Rollback Snapshot of the Broken State:**  
   If an upgrade broke an app's database and you plan to roll back to yesterday's backup, save one quick `pg_dump` of the current state first in case you later need to extract specific new rows manually.
5. **Tear Down Ephemeral Manual Drill Containers Immediately:**  
   Automated `databasus-verifier` jobs destroy temporary containers automatically; if you launch a manual CLI sandbox (`pg-manual-drill`) with `docker run --rm`, always `docker stop` it right after inspecting tables so no idle Postgres instance or unmaintained copy of production data remains running.

---

## 🧪 Scenario 1: Automated Restore Verification & On-Demand Manual Drills

*"A backup is only a hypothesis until you restore it."*

### Method A — Automated "After Backup" Verification (`databasus-verifier` · Default)

1. Confirm `databasus-verifier` is healthy and registered:
   ```bash
   docker ps --filter "name=databasus"
   docker logs --tail 50 databasus-verifier
   ```
2. In **Databasus** (`https://databasus.internal.205hlab.com`, Authentik `pgdb_admins`):
   - Confirm your agent (`205hlab-prod-verifier`) shows online under **Settings -> Verification agents**.
   - On each production database -> **Restore verifications** tab -> verify **Scheduled verification** is set to **After backup** (automatically cancels stale queued runs if a newer backup arrives) and wire failure notifications (**Verification failed** checked; **Verification success** optional to prevent alert fatigue).
3. **Inspect Verification History:** Open any database's **Restore verifications** tab to confirm **`Successful`** status, elapsed duration (actual measured RTO), restored DB size, schema/table counts, and per-table row-count breakdown.
4. **Spot-Check Anytime:** Click **Verify** on a recent backup in the UI to trigger an immediate one-off verification run without altering schedules.

### Method B — Manual Human CLI + Adminer Inspection Drill (`docker run --rm`)

Use this procedure when a human operator wants to manually load and browse restored tables in **Adminer** (`https://adminer.internal.205hlab.com`) during quarterly DR practice:

1. **Inspect available backups on the host (`${DATABASUS_BACKUP}`, e.g. `/mnt/storage/backups/postgres`):**
   ```bash
   ls -lh /mnt/storage/backups/postgres
   ```

2. **Spin up a throwaway PostgreSQL 18.7 container on `postgres_network` (`--rm` removes it automatically on stop):**
   ```bash
   docker run --rm -d \
     --name pg-manual-drill \
     --network postgres_network \
     -e POSTGRES_INITDB_ARGS="--data-checksums" \
     -e POSTGRES_USER=drill_admin \
     -e POSTGRES_PASSWORD=drill_temp_pass \
     -e POSTGRES_DB=drill_verify \
     docker.io/library/postgres:18.7
   ```
   Wait until healthy (`docker exec pg-manual-drill pg_isready -U drill_admin`).

3. **Stream the backup into `pg-manual-drill` (`time` measures actual human + CLI RTO):**
   - *For plain SQL or gzipped SQL dumps (`.sql` / `.sql.gz`):*
     ```bash
     time bash -c 'gunzip -c /mnt/storage/backups/postgres/<dump-file>.sql.gz | docker exec -i pg-manual-drill psql -v ON_ERROR_STOP=1 -U drill_admin -d drill_verify'
     ```
   - *For PostgreSQL custom-format dumps (`.dump`):*
     ```bash
     time bash -c 'docker exec -i pg-manual-drill pg_restore -U drill_admin -d drill_verify --no-owner --no-privileges < /mnt/storage/backups/postgres/<dump-file>.dump'
     ```

4. **Verify tables, checksums, and optionally browse in Adminer:**
   ```bash
   docker exec -it pg-manual-drill psql -U drill_admin -d drill_verify -c "\dt"
   docker exec -it pg-manual-drill psql -U drill_admin -d postgres -c "SELECT datname, checksum_failures FROM pg_stat_database WHERE datname = 'drill_verify';"
   ```
   *(Optional: open `https://adminer.internal.205hlab.com`, select Server `pg-manual-drill`, User `drill_admin`, Database `drill_verify`.)*

5. **Tear down cleanly (`--rm` deletes the container & temp storage automatically):**
   ```bash
   docker stop pg-manual-drill
   ```

---

## 🛠️ Scenario 2: Single-Application Production Database Rollback

Use this procedure when **one application** (e.g., `mealie`, `paperless`, or `sonarr-main`) experiences bad migrations or accidental deletion, without disrupting the other 11 production databases on `postgres` (`205hlab-pgdb`).

### Step 1 — Stop Only the Affected Application Stack

```bash
cd /opt/205hlab/compose/<stack-name>
docker compose stop <service-name>
# Example: cd /opt/205hlab/compose/mealie && docker compose stop mealie
```

*(Alternatively, stop only that container from the **Dockhand** UI at `https://dockhand.internal.205hlab.com`.)*

### Step 2 — Terminate Any Lingering Client Connections

```bash
docker exec -it postgres psql -U "$POSTGRES_USER" -d postgres -c "
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname = '<target_db_name>' AND pid <> pg_backend_pid();
"
```

### Step 3 — Safety Dump + Drop & Recreate Clean Target DB

```bash
# 1. Optional safety backup of pre-rollback state
docker exec -t postgres pg_dump -U "$POSTGRES_USER" "<target_db_name>" > "/tmp/pre_rollback_<target_db_name>_$(date +%F_%H%M).sql"

# 2. Drop and recreate database owned by its dedicated *_app role
docker exec -it postgres psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE \"<target_db_name>\";"
docker exec -it postgres psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE \"<target_db_name>\" OWNER \"<app_role>\";"
```

### Step 4 — Restore Backup & Restart Service

- **Via Databasus UI:** Trigger **Restore** on the target backup snapshot in `https://databasus.internal.205hlab.com`.
- **Via CLI:**
  ```bash
  gunzip -c /BinPool/backups/postgres/<backup-file>.sql.gz | docker exec -i postgres psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "<target_db_name>"
  ```

Verify checksums and restart the application:

```bash
docker exec -it postgres psql -U "$POSTGRES_USER" -d postgres -c "SELECT datname, checksum_failures FROM pg_stat_database WHERE datname = '<target_db_name>';"
cd /opt/205hlab/compose/<stack-name> && docker compose start <service-name>
docker compose ps
```

---

## 💥 Scenario 3: Total Catastrophic Bare-Metal Rebuild (Full Cluster)

Use this procedure when recovering `205hlab` onto a replacement SSD or freshly installed Ubuntu Server LTS host.

### Step 1 — Bootstrap Host Networks & Core Persistence

```bash
docker network create traefik_network
docker network create postgres_network
docker network create s3_network
docker network create monitoring_network
docker network create servarr_backend

git clone https://github.com/Dr20Ervin/205hlab.git /opt/205hlab
cd /opt/205hlab
```

Launch **Traefik**, **PostgreSQL 18** (`--data-checksums`), and **Databasus** first (either via Dockhand GitOps + Vault injection or manual `.env` fallback from [README.md](../../README.md#-manual-cli-deployment-fallback--disaster-recovery)):

```bash
cd /opt/205hlab/compose/postgres && docker compose up -d
cd /opt/205hlab/compose/databasus && docker compose up -d databasus
```

Wait until PostgreSQL reports healthy (`docker exec postgres pg_isready -U "$POSTGRES_USER"`).

### Step 2 — Provision All Tenant Roles & Empty Databases (`db-init.sql`)

Execute every stack's version-controlled `db-init.sql` before restoring dumps so all least-privilege roles (`authentik_app`, `paperless_app`, etc.) exist:

```bash
for sql in /opt/205hlab/compose/*/db-init.sql; do
  echo "Applying $sql ..."
  docker exec -i postgres psql -U "$POSTGRES_USER" -d postgres < "$sql"
done
```

### Step 3 — Restore All Databases from `${DATABASUS_BACKUP}`

- Copy your retained PostgreSQL backup archives into `${DATABASUS_BACKUP}` (from secondary physical LAN storage or encrypted offsite backup).
- Restore each tenant database either via **Databasus UI** (`https://databasus.internal.205hlab.com`) or using the `psql` / `pg_restore` loop targeting each archive.
- Register and start `databasus-verifier` (`docker compose up -d` in `compose/databasus/`) once restored UI/schedules are active.
- Restore non-PostgreSQL stateful volumes (**TimescaleDB** for `tracearr`, **Paperless** `media/` originals, **Technitium** zone exports or automatic sync back from `technitium-aux` on HAOS).

### Step 4 — Verify Cluster Integrity & Boot Remaining Stacks

1. **Audit all databases in PostgreSQL 18:**
   ```bash
   docker exec -it postgres psql -U "$POSTGRES_USER" -d postgres -c "SELECT datname, numbackends, checksum_failures FROM pg_stat_database ORDER BY datname;"
   ```
   Confirm `checksum_failures` is `0` across every row.
2. **Deploy remaining stacks** in the 1–22 startup sequence documented in [`README.md`](../../README.md#recommended-stack-startup-order) (`authentik` → `technitium` → monitoring → productivity & media).

---

## 📝 Restore Drill Audit Log

| Date | Drill Type | Target Database | Backup Snapshot | Destination Host | Measured RTO | `checksum_failures` | Outcome |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `2026-11-15` | Runbook Baseline | *(Pending first `databasus-verifier` run)* | `${DATABASUS_BACKUP}` | `databasus-verifier` (Ephemeral PG18) | *Target: `< 15m`* | `—` | 🟡 Ready for first automated check |
