# Docker Compose Stacks — Production Homelab Orchestration

[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-v2.30+-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![CI: Validate Compose](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-compose.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-compose.yml)
[![Stacks](https://img.shields.io/badge/Production%20Stacks-34%20Active-007ACC?style=for-the-badge)](https://github.com/Dr20Ervin/205hlab/tree/main/compose)
[![Network Isolation](https://img.shields.io/badge/Network-Microsegmented-2ea44f?style=for-the-badge&logo=wireguard&logoColor=white)](#network-topology--microsegmentation)
[![Resource Limits](https://img.shields.io/badge/Limits-Strict%20CPU%20%26%20RAM-9b51e0?style=for-the-badge)](#production-engineering-standards)
[![Central Database](https://img.shields.io/badge/Data%20Tier-PostgreSQL%2018%20%26%20TimescaleDB-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](postgres/)
[![ADRs](https://img.shields.io/badge/Architecture-ADRs%20001--013-blue?style=for-the-badge)](../docs/adr/README.md)
[![Runbooks](https://img.shields.io/badge/Operations-6%20Runbooks-238636?style=for-the-badge)](../docs/runbooks/README.md)

This directory holds the **34 production Docker Compose stacks** running on the `205hlab` Ubuntu Server host. Each stack enforces explicit cgroup CPU/RAM limits, container healthchecks, scoped bridge networks, centralized persistence, and Authentik edge authentication.

---

## Master Stack Catalog

| Stack | Category | Primary Ingress URL | Auth Model | Data & Persistence | Dedicated Runbook |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **[`authentik`](authentik/)** | IAM & Security | `https://authentik.205hlab.com` | **IdP Core** | PostgreSQL 18 (DB & Worker Queue) | [Runbook](authentik/README.md) |
| **[`traefik`](traefik/)** | Edge Routing & TLS | `https://*.205hlab.com` | **Edge Middleware** | Let's Encrypt DNS-01 (`acme.json`) | [Runbook](traefik/README.md) |
| **[`traefik-manager`](traefik-manager/)** | Reverse Proxy Management UI | `https://traefik.internal.205hlab.com` | Method 1 (Native OIDC) | `manager.yml`, Dynamic YAML, JSON Access Logs | [Runbook](traefik-manager/README.md) |
| **[`crowdsec`](crowdsec/)** | Behavioral IPS & LAPI | `http://crowdsec:8080` *(Internal)* | Bouncer API Key + Machine Auth | PostgreSQL 18 (`crowdsec`), JSON Access Logs | [Runbook](crowdsec/README.md) |
| **[`technitium`](technitium/)** | DNS & Ad-Blocking | `https://technitium.internal.205hlab.com` | Method 1 (Native OIDC) | Authoritative Zones, Catalog Sync | [Runbook](technitium/README.md) |
| **[`postgres`](postgres/)** | Relational Data Tier | `https://adminer.internal.205hlab.com` | Method 2 (ForwardAuth) | PostgreSQL 18 (`--data-checksums`), Adminer | [Runbook](postgres/README.md) |
| **[`databasus`](databasus/)** | Backup & Verification | `https://databasus.internal.205hlab.com` | Method 2 (ForwardAuth) | Automated `pg_dump`, `databasus-verifier` Agent | [Runbook](databasus/README.md) |
| **[`rustfs`](rustfs/)** | S3 Object Storage | `https://s3-console.internal.205hlab.com`<br>`https://s3.internal.205hlab.com` | Method 1 (Native OIDC)<br>AWS SigV4 (LAN-only) | OpenZFS `BinPool/rustfs` (SNSD, `10001:10001`), OTLP Metrics | [Runbook](rustfs/README.md) |
| **[`vaultwarden`](vaultwarden/)** | Password & API Vault | `https://vault.internal.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18 (`vaultwarden`), `vaultwarden-data` | [Runbook](vaultwarden/README.md) |
| **[`mimir`](mimir/)** | Long-Term Metrics TSDB | `http://mimir:9009` *(Internal)* | `monitoring_network` + `s3_network` | 24h Local SSD TSDB + RustFS S3 (`mimir-blocks`, 365d) | [Runbook](mimir/README.md) |
| **[`prom-exporters`](prom-exporters/)** | Telemetry Scrapers | *(Internal Scrape Targets)* | Internal Scrape Network | Host `/proc`, `/sys`, `/dev/zfs`, S.M.A.R.T. | [Runbook](prom-exporters/README.md) |
| **[`loki`](loki/)** | Centralized Log TSDB | `http://loki:3100` *(Internal)* | `monitoring_network` Only | SSD `loki-data` (14d), RAM `tmpfs` WAL | [Runbook](loki/README.md) |
| **[`tempo`](tempo/)** | Distributed Trace Store | `http://tempo:3200` *(Internal)* | `monitoring_network` Only | SSD `tempo-data` (7d / `168h`), Zero Kafka | [Runbook](tempo/README.md) |
| **[`alloy`](alloy/)** | Unified LGTM Collector | `https://alloy.internal.205hlab.com` | Method 2 (ForwardAuth) | `alloy-data` Checkpoints, Logs + 26 Metric Targets + OTel Traces | [Runbook](alloy/README.md) |
| **[`grafana`](grafana/)** | Observability UI | `https://grafana.205hlab.com` | Method 1 (Native OIDC) | Git-Synced Dashboards, SQLite | [Runbook](grafana/README.md) |
| **[`paperless`](paperless/)** | Document OCR Archive | `https://paperless.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18, Valkey 9, Tika, Gotenberg | [Runbook](paperless/README.md) |
| **[`mealie`](mealie/)** | Recipe & Meal Planner | `https://mealie.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18, Named Volume | [Runbook](mealie/README.md) |
| **[`freshrss`](freshrss/)** | Release Sentinel / RSS | `https://freshrss.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18, Dynamic OPML Feeds | [Runbook](freshrss/README.md) |
| **[`reactive-resume`](reactive-resume/)** | Career Builder | `https://resume.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18, Valkey 9 Queue | [Runbook](reactive-resume/README.md) |
| **[`jelly`](jelly/)** | Media Streaming & Seerr | `https://jellyfin.205hlab.com` | Method 1 (SSO) / Method 2 | Intel HD 4000 VAAPI, ZFS Media Pools | [Runbook](jelly/README.md) |
| **[`kavita`](kavita/)** | Digital Reading Library | `https://kavita.205hlab.com` | Method 1 (Native OIDC) | Read-only Book/Manga ZFS Mounts, MetaKavita Metadata Companion | [Runbook](kavita/README.md) |
| **[`servarr`](servarr/)** | Media Automation Suite | `https://*.205hlab.com` (sonarr, radarr...) | Method 1 (Profilarr) / Method 2 | PostgreSQL 18 (`*-main`), SQLite | [Runbook](servarr/README.md) |
| **[`downloaderr`](downloaderr/)** | Acquisition Engine | `https://qui.205hlab.com`, `metube...` | Method 1 (qui) / Method 2 | PostgreSQL 18, AirVPN WireGuard | [Runbook](downloaderr/README.md) |
| **[`tracearr`](tracearr/)** | Stream Analytics | `https://tracearr.205hlab.com` | Method 2 (ForwardAuth) | TimescaleDB Hypertables, Valkey 9 | [Runbook](tracearr/README.md) |
| **[`searxng`](searxng/)** | Private Metasearch | `https://search.205hlab.com` | Method 2 (ForwardAuth) | Valkey 9 Cache, AirVPN WireGuard | [Runbook](searxng/README.md) |
| **[`network-mon`](network-mon/)** | Network Diagnostics | `https://speedtest.205hlab.com` | Method 2 (ForwardAuth) / LAN | PostgreSQL 18, Host Port Binds | [Runbook](network-mon/README.md) |
| **[`uptime-kuma`](uptime-kuma/)** | Observability & Sentinel | `https://uptime.205hlab.com`<br>`/status/public` (Public Slug) | Method 2 (ForwardAuth) / Public Slug | MariaDB 11.6, Docker Socket, MNGT Port Bind | [Runbook](uptime-kuma/README.md) |
| **[`umami`](umami/)** | Privacy Analytics | `https://umami.internal.205hlab.com`<br>`https://analytics.205hlab.com` | Method 2 (ForwardAuth) / Stealth Public | PostgreSQL 18 (`umami`), Zero Local Volumes | [Runbook](umami/README.md) |
| **[`peanut`](peanut/)** | UPS Power Telemetry | `https://nut.internal.205hlab.com` | Method 2 (ForwardAuth) | `peanut-config` (`/config`), Remote HAOS NUT (`:3493`) | [Runbook](peanut/README.md) |
| **[`changedetection`](changedetection/)** | Web Diff & Alerting | `https://changedetection.internal...` | Method 2 (ForwardAuth) | Playwright Stealth Chrome Engine | [Runbook](changedetection/README.md) |
| **[`vikunja`](vikunja/)** | Task & Maintenance Reminders | `https://vikunja.205hlab.com` | Method 1 (Native OIDC) | PostgreSQL 18 (`vikunja`), `vikunja-data` | [Runbook](vikunja/README.md) |
| **[`web-tools`](web-tools/)** | Client-Side WASM Utilities | `https://it-tools.205hlab.com` (omni, draw, pdf) | Method 2 (ForwardAuth) | Stateless (`read_only: true` Rootfs) | [Runbook](web-tools/README.md) |
| **[`wyoming`](wyoming/)** | Smart Home Voice AI | `${MNGT_IP}:10300` (STT)<br>`${MNGT_IP}:10200` (TTS)<br>`${MNGT_IP}:10400` (Wake) | MNGT VLAN TCP Only | `${PIPER_DATA_DIR}` (`jarvis-medium`), Named Volumes (`wyoming-whisper-data`, `wyoming-openwakeword-data`) | [Runbook](wyoming/README.md) |
| **[`whoami`](whoami/)** | Personal Portfolio | `https://me.205hlab.com` | Public ([ADR-008](../docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md)) | Stateless (`read_only: true`, UID `101:101`) | [Runbook](whoami/README.md) |

---

## Cross-Stack Architecture & Dependency Graph

The stacks operate in a layered topology where foundational services (Ingress, DNS, IAM, and Databases) provision shared capabilities to application workloads:

```mermaid
flowchart TD
    subgraph Layer0["Tier 0: Edge Ingress & Network Hardening"]
        Traefik["traefik (v3.8.3)\nEdge Proxy & ACME TLS"]
        TraefikManager["traefik-manager (1.17.3)\nTraefik Web UI & Log Analytics"]
        CrowdSec["crowdsec (v1.8.3)\nBehavioral IPS & LAPI"]
        Technitium["technitium (15.6.2)\nSplit-Horizon Authoritative DNS"]
        TraefikManager -->|Internal API :8081| Traefik
        Traefik <-->|Stream Bouncer :8080| CrowdSec
    end

    subgraph Layer1["Tier 1: Identity & Centralized State"]
        Authentik["authentik (2026.11.1)\nCentralized OIDC & ForwardAuth"]
        Postgres["postgres (18.7)\nCentralized DB with Checksums"]
        Databasus["databasus (v3.87.0)\nBackups & databasus-verifier Agent"]
        RustFS["rustfs (1.1.0)\nCentralized S3 Object Storage (BinPool)"]
        Vaultwarden["vaultwarden (1.38.0)\nInternal Password & API Vault"]
        Timescale["tracearr-timescaledb\nTimescaleDB HA Cluster"]
        Postgres -.->|Daily Backups| Databasus
        Databasus -.->|S3 Backups| RustFS
        CrowdSec -->|App DB| Postgres
        Vaultwarden -->|App DB| Postgres
    end

    subgraph Layer2["Tier 2: Observability & Telemetry (Full LGTM)"]
        Mimir["mimir (3.2.7)\nLong-Term S3 TSDB (365d)"]
        Exporters["prom-exporters\n(Node, cAdvisor, ZFS, S.M.A.R.T.)"]
        Loki["loki (3.7.11)\nSSD TSDB + RAM tmpfs WAL"]
        Tempo["tempo (3.1.2)\nSSD Trace Store (7d, No Kafka)"]
        Alloy["alloy (v1.23.0)\nLogs + 26 Metric Targets + OTel Traces"]
        Grafana["grafana (13.4.1)\nTelemetry Dashboards"]
        UptimeKuma["uptime-kuma (v2)\nMariaDB & Ingress Sentinel"]
        Umami["umami (v3)\nPrivacy Analytics & Collector"]
        PeaNUT["peanut (6.5.0)\nReal-Time NUT UPS UI"]
        Exporters -->|Scrape| Alloy
        UptimeKuma -.->|Metrics| Alloy
        PeaNUT -.->|Metrics| Alloy
        Loki -->|Metrics| Alloy
        Tempo -->|Metrics| Alloy
        Traefik -->|OTLP gRPC Traces| Alloy
        Authentik -->|OTLP HTTP Traces| Alloy
        Alloy -->|HTTP Push| Loki
        Alloy -->|remote_write| Mimir
        Alloy -->|Tail-Sampled OTLP| Tempo
        RustFS -->|OTLP Push| Mimir
        Mimir -->|2h Blocks + 6h Compactor| RustFS
        Mimir -->|PromQL Data Source| Grafana
        Loki -->|LogQL Data Source| Grafana
        Tempo -->|TraceQL Data Source| Grafana
    end

    subgraph Layer3["Tier 3: Productivity & Household SaaS"]
        Paperless["paperless (Paperless-ngx)"]
        Mealie["mealie (Recipes)"]
        FreshRSS["freshrss (Release Sentinel)"]
        Resume["reactive-resume (Builder)"]
        Vikunja["vikunja (Tasks & Maintenance)"]
        WebTools["web-tools (IT-Tools, Draw, PDF)"]
        SearXNG["searxng (Private Search)"]
        ChangeDet["changedetection (Diff Alerts)"]
        NetMon["network-mon (Speedtest, MyIP)"]
        Wyoming["wyoming (Whisper, Piper & openWakeWord)"]
        Whoami["whoami (me.205hlab.com)"]
    end

    subgraph Layer4["Tier 4: Media Streaming & Automation"]
        Jellyfin["jelly (Jellyfin & Seerr)"]
        Kavita["kavita (Books & Manga)"]
        Servarr["servarr (*arr Suite)"]
        Downloaderr["downloaderr (qBittorrent & qui)"]
        Tracearr["tracearr (Analytics)"]
    end

    %% Ingress & Auth Wiring
    Traefik <-->|ForwardAuth Check| Authentik
    Traefik -->|Routed HTTPS| Layer3
    Traefik -->|Public HTTPS| Whoami
    Traefik -->|Routed HTTPS| Layer4
    Traefik -->|Routed HTTPS| Grafana
    Traefik -->|Routed HTTPS / Feeder| Umami

    %% Persistence Wiring
    Layer3 -->|SQL Connections| Postgres
    Layer4 -->|SQL Connections| Postgres
    Tracearr -->|Time-Series SQL| Timescale
    Authentik -->|App DB| Postgres
    Umami -->|App DB| Postgres
```

---

## Two-Tier Authentication Strategy

Every container in this repository follows a strict access hierarchy defined in [`compose/authentik/`](authentik/README.md):

```
                                  Incoming Ingress Request
                                              │
                     ┌────────────────────────┴────────────────────────┐
                     │                                                 │
            Application supports                              Application lacks
            Native OIDC / OAuth2                              Native OIDC support
                     │                                                 │
                     ▼                                                 ▼
      ┌─────────────────────────────┐                   ┌─────────────────────────────┐
      │   METHOD 1: Native OIDC     │                   │   METHOD 2: ForwardAuth     │
      │                             │                   │                             │
      │ • Client ID & Client Secret │                   │ • Traefik Edge Interception │
      │ • PKCE Verification         │                   │ • authentik@docker Header   │
      │ • In-App User Provisioning  │                   │ • Zero Unauth Packet Reach  │
      │ • Role/Group Entitlements   │                   │ • Instant Session Timeout   │
      └─────────────────────────────┘                   └─────────────────────────────┘
```

1. **Method 1: Native OpenID Connect (OIDC)**  
   Preferred for applications with built-in OAuth2 support (e.g. Mealie, Paperless-ngx, FreshRSS, Grafana, Kavita, Reactive Resume, Technitium, and Jellyfin SSO). The application receives standardized claims (`email`, `groups`, `preferred_username`) and handles user profiles and role mapping internally.

2. **Method 2: Traefik ForwardAuth (Proxy Provider)**  
   Enforced at the reverse proxy layer for applications without native OIDC (e.g. Sonarr, Radarr, Prowlarr, Bazarr, Chaptarr, Adminer, MeTube, BentoPDF, IT-Tools, SearXNG, and Speedtest Tracker). The request is intercepted by Traefik and redirected to Authentik for verification before any packets reach the upstream container.

---

## Network Topology & Microsegmentation

Containers never share a single flat Docker bridge network. Instead, external bridge networks segregate distinct architectural responsibilities:

| Network Name | Driver | External | Purpose & Connected Workloads |
| :--- | :--- | :--- | :--- |
| **`traefik_network`** | `bridge` | `true` | Ingress gateway. Connects Traefik to all HTTP-serving containers. Direct inter-container communication across apps is blocked. |
| **`postgres_network`** | `bridge` | `true` | Isolated database tier. Connects central PostgreSQL 18 and Adminer only to database consumers (Authentik, Vaultwarden, Mealie, Paperless, FreshRSS, Servarr, qui, Reactive Resume, Speedtest, Umami, Vikunja). Port 5432 is never exposed to the host LAN. |
| **`s3_network`** | `bridge` | `true` | Isolated S3 object storage tier. Connects RustFS (`http://rustfs:9000`) directly to internal backup and TSDB consumers (Databasus, Grafana Mimir, Dockhand, and future S3 workloads). |
| **`db_backup`** | `bridge` | `false` *(owned by `databasus`)* | Dedicated backup plane automatically created by `databasus` and joined externally by non-centralized database engines (`uptime-kuma-db` MariaDB, `tracearr-db` TimescaleDB). |
| **`monitoring_network`**| `bridge` | `true` | Telemetry bus. Dedicated for Grafana Alloy metric scraping (`node-exporter`, `cadvisor`, `postgres-exporter`, `technitium-exporter`, `traefik`, `loki`, `mimir`, `tempo`), Alloy-to-Loki log ingestion, Alloy/RustFS-to-Mimir metric shipping, Traefik/Authentik-to-Alloy-to-Tempo OTLP tracing, and Grafana datasource queries. |
| **`servarr_backend`** | `bridge` | `true` | Automation pipeline. Interconnects Sonarr, Radarr, Lidarr, Prowlarr, Seerr, Bazarr, and the download clients (qBittorrent, qui). |
| **Stack-Internal** | `bridge` | `false` | Private subnets declared within individual stacks (e.g., `paperless_internal`, `tracearr_internal`, `searxng_internal`, `wyoming_network`) for local worker-to-broker queues. |

---

## Production Engineering Standards

All 34 compose stacks enforce standardized operational rules:

1. **Strict Resource Constraints**:  
   Every container defines explicit cgroup limits preventing rogue processes or memory leaks from destabilizing the host:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '1.0'
         memory: 1G
   ```
2. **Automated Healthchecks**:  
   Every service defines a native `healthcheck` testing application viability (`interval: 30s-60s`, `retries: 3-5`), enabling automated restart policies upon deadlock.
3. **Log Rotation Caps**:  
   Docker daemon and container definitions enforce log rollover (`max-size: 10m`, `max-file: 3`) to prevent host storage exhaustion during high-volume debug cycles.
4. **Principle of Least Privilege**:  
   Services run with `security_opt: no-new-privileges:true`. Rootless container execution and read-only mounts (`:ro`) are enforced wherever possible (e.g., in Web Tools, Tika, Gotenberg, and media consumers).
5. **Zero-Plaintext Secrets & Dockhand Injection**:  
   In production, secrets are managed and injected at deploy time via **Dockhand's encrypted database**, ensuring that **no plain-text `.env` files containing production secrets exist on the host disk**. Secret values are masked (`***`) in the Dockhand UI and cannot be retrieved after saving. Every stack folder in this repository contains:
   - `compose.yaml`: Version-controlled service definitions using strict variable parameterization (`${VARIABLE:?error_message}`).
   - `example.env`: Fully documented non-sensitive environment template with parameter guards.
   - `setup_secrets.sh`: Executable script for generating cryptographically secure test/bootstrap tokens via `openssl rand -hex`.
   - `.env`: Git-ignored local file used exclusively during offline bootstrap or development testing.
6. **Standardized Dockhand Container Labels**:  
   All 34 active stacks carry declarative `dockhand.*` labels (safe to remove if not using Dockhand) defining a two-dimensional `dockhand.tags` taxonomy and UI behavior:

   | Dimension | Tags (`name:color:icon`) |
   | :--- | :--- |
   | **Category** | `network:blue:network` · `core:forest:binary` · `observability:orange:eye` · `saas:grape:container` |
   | **Exposure Zone** | `wan:red:globe` (`*.${FQDN}`) · `internal:amber:home` (`*.internal.${FQDN}`) · `mngt:cyan:lock` (MNGT VLAN / backend-only) |

   - `dockhand.update=false`: Applied strictly to pinned-version images (`:latest` images remain updatable in Dockhand).
   - `dockhand.hidden=true`: Hides internal sidecars and background-only stacks from the main Containers list while keeping them visible in Stack view.
   - `dockhand.url` / `dockhand.port.<port>.url`: Maps friendly Traefik HTTPS links and direct LAN/MNGT port-badge fallback URLs.
   - `dockhand.order`, `dockhand.name`, `dockhand.changelog.url`: Optional UI display ordering, display-name polish, and release-notes links where needed.

---

## Standard Operating Procedures (SOP)

### 1. Primary Lifecycle: Automated CI/CD (GitHub Actions + Dockhand GitOps)

In production on the Ubuntu Server, manual SSH commands are minimized in favor of a two-stage CI/CD pipeline (architectural rationale documented in [**ADR-004**](../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)):

```
[ Developer / Admin Workstation ]
               │ git commit && git push
               ▼
[ GitHub Repository (Dr20Ervin/205hlab) ]
               │
               ▼
   [ GitHub Actions CI Gate ] ──► Dynamically discovers & lints all compose stacks
               │ (Pass)
               ▼
[ Dockhand (Primary Node: Ubuntu Server) ]
   ├── Scheduled Git pull & sync
   ├── Injects encrypted secrets at deploy time (No .env on disk)
   ├── Automates zero-downtime stack redeployments
   └── Observes remote HAOS node via Hawser Agent (v0.2.52)
```

1. **Continuous Integration (CI):** Every push or PR touching `compose/**` triggers [`.github/workflows/validate-compose.yml`](../.github/workflows/validate-compose.yml). GitHub Actions dynamically scans all stack directories at runtime, validating syntax and variable resolution against their `example.env` templates before code can be deployed.
2. **Continuous Deployment (CD / GitOps):** Once validated on `main`, **Dockhand** on the Ubuntu Server periodically pulls repository updates, dynamically injects encrypted secrets from its vault, and redeploys containers.
3. **Auxiliary Node Monitoring (ASUS X540SA / HAOS):** Connected to Dockhand via a **Hawser agent (standard v0.2.52)**.
   > [!IMPORTANT]
   > The GitHub repository is **not** synced to or executed on the HAOS machine. Home Assistant strictly manages its own operating system and add-ons natively. Dockhand + Hawser on the X540SA is used exclusively for **remote multi-node container observation, resource monitoring, and administrative troubleshooting/fixing**.

---

### 2. Manual CLI Operations (Emergency Fallback & Initial Provisioning)

If bootstrapping a brand new server or conducting offline maintenance:

#### A. Initial Stack Bootstrapping

```bash
cd compose/<stack-name>

# 1. Create environment configuration from template
cp example.env .env

# 2. Generate cryptographically strong secrets
chmod +x setup_secrets.sh && ./setup_secrets.sh

# 3. Adjust site-specific variables (FQDN, OIDC IDs, etc.)
nano .env

# 4. If the stack uses PostgreSQL, execute its db-init.sql against the database
docker exec -i postgres psql -U postgres < db-init.sql

# 5. Launch stack in background mode
docker compose up -d

# 6. Verify healthcheck status and live logs
docker compose ps
docker compose logs -f
```

#### B. Safe Manual Stack Upgrade

```bash
cd compose/<stack-name>

# 1. Pull the latest image specified in compose.yaml
docker compose pull

# 2. Recreate containers with zero downtime when possible
docker compose up -d --remove-orphans

# 3. Clean up dangling images to conserve SSD storage
docker image prune -f
```

#### C. Graceful Stack Teardown

```bash
# Stop containers while preserving all data volumes
docker compose down

# Stop and remove internal networks (volumes remain untouched)
docker compose down --remove-orphans
```

#### D. Database & Data Backup Runbook

- **Automated Database Backups & Restore Verification (`24h RPO`):** **Databasus** (`databasus.internal.205hlab.com` in [`compose/databasus/`](databasus/)) runs nightly encrypted backups across PostgreSQL 18 (`postgres_network`), MariaDB 11.6 (`uptime-kuma-db`), and TimescaleDB (`tracearr-db`, via `db_backup`), writing directly to the versioned `databasus-backups` bucket on **RustFS** (`BinPool/rustfs` over `s3_network`). After each PostgreSQL dump, **`databasus-verifier`** (`./verification-agent run`) restores the archive into an ephemeral PostgreSQL 18 container to verify schemas and row counts (**Target RTO:** `< 15m` single DB / `< 30m` full cluster). See [**`docs/runbooks/disaster-recovery.md`**](../docs/runbooks/disaster-recovery.md) for verification checks, single-DB rollbacks, and cold bare-metal recovery procedures.
- **Automated Volume & State Backups (Dockhand Restic → RustFS S3):** **19 scheduled, encrypted Restic jobs** (`Keep 7d/4w/6m`, staggered 03:30–05:15 AM with monthly prune and integrity checks) snapshot stateful non-database volumes (`dockhand-data`, `vaultwarden-data`, `paperless` `/media`, `mealie`, `vikunja`, `authentik`, `technitium`, `databasus`, `kavita`, `seerr`, `grafana`, `uptime-kuma`, and related app state) into the `dockhand-backups` bucket on **RustFS** ([ADR-009](../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md)).
- **Appliance Exports & Remaining 3-2-1 Step:** OpenWrt `.tar.gz`, HAOS `.tar`, and Technitium `.zip` exports are archived alongside offline copies. With database and volume backups standardized on encrypted RustFS S3 buckets on `BinPool/rustfs`, the remaining 3-2-1 step is adding scheduled offsite bucket replication (`rclone` / RustFS Bucket Replication) to Backblaze B2 or Cloudflare R2.
