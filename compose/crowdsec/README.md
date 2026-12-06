# CrowdSec — Behavioral IPS, Community Blocklist & Traefik Bouncer

[![CrowdSec](https://img.shields.io/badge/CrowdSec-v1.7.8-1b1f23?style=for-the-badge&logo=crowdsec&logoColor=white)](https://www.crowdsec.net/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL%2018-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](../postgres/README.md)
[![Traefik Plugin](https://img.shields.io/badge/Bouncer-traefik--plugin%20v1.8.2-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](../traefik/README.md)
[![Metrics](https://img.shields.io/badge/Metrics-Prometheus%20%3A6060-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)](../prometheus/README.md)

> **Internal LAPI Endpoint:** `http://crowdsec:8080` *(Docker `traefik_network` only)*
> **Metrics Port:** `:6060` (`/metrics` on `monitoring_network`)
> **Database Backend:** Centralized PostgreSQL 18 (`crowdsec` DB via `pgx`)
> **Category:** Ingress, Security & Behavioral IPS
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/crowdsec.svg`

**CrowdSec** acts as the behavioral intrusion prevention engine (IPS) and threat-intelligence LAPI for `205hlab`. It tails Traefik's JSON access logs (`/srv/logs/traefik/access.log:ro`), evaluates requests against HTTP/CVE scenarios and the community blocklist, persists decisions in PostgreSQL 18 ([ADR-001](../../docs/adr/ADR-001-centralized-postgresql-18.md)), feeds Traefik's `crowdsec-bouncer` plugin (`v1.8.2`, `stream` mode) on `websecure`, and integrates natively with [`traefik-manager`](../traefik-manager/README.md) and [`prometheus`](../prometheus/README.md).

---

## 🏗️ Architecture & Security Flow

```text
[ WAN Client ] ──► [ Cloudflare Edge (CF-Connecting-IP) ] ──► [ Traefik v3.8 (websecure) ]
                                                                   │
                                       ┌───────────────────────────┴───────────────────────────┐
                                       ▼                                                       ▼
                        [ crowdsec-bouncer v1.8.2 ]                             [ JSON access.log:ro ]
                        • stream mode (60s RAM cache)                                          │
                        • clientTrustedIPs bypasses LAN                                        ▼
                        • fails open on LAPI restart                            [ CrowdSec Engine (v1.7.8) ]
                                       ▲                                          • pgx ──► PostgreSQL 18
                                       └───────── LAPI :8080 (BOUNCER_KEY) ───────┼──► Prometheus :6060
                                                                                  └──► Traefik Manager UI
```

### Design Guardrails

- **Zero-Plaintext Secrets ([ADR-004](../../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)):** `config.yaml.local` uses CrowdSec's native `${POSTGRES_*}` environment-variable expansion, and both bouncers (`TRAEFIK` and `TRAEFIK_MANAGER`) auto-register from Dockhand's vault via `BOUNCER_KEY_*`.
- **No LAN Self-Banning & Local GeoIP/ASN Enrichment:** `crowdsecurity/whitelists` prevents alerts on RFC1918/loopback IPs, `crowdsecurity/geoip-enrich` resolves `source.as_name` and Country locally for Traefik Manager's **Networks** card, and Traefik's bouncer sets indexed `forwardedHeadersTrustedIPs[0..14]` (Cloudflare IPv4 ranges for `CF-Connecting-IP`) and `clientTrustedIPs[0..2]` (`127.0.0.0/8`, `10.0.0.0/8`, `192.168.0.0/16`, deliberately excluding Docker bridge `172.16.0.0/12`).
- **Instant Kill Switch:** Setting `CROWDSEC_ENABLED=false` in `compose/traefik`'s Dockhand vault disables enforcement without removing the middleware or breaking `websecure` routers.

---

## 🚀 End-to-End Setup & Rebuild Runbook

Follow these steps in order when deploying from scratch or rebuilding on a fresh Ubuntu Server.

### Step 1 — Provision PostgreSQL 18 Database (`db-init.sql`)

Run `./setup_secrets.sh` first (Step 3) or substitute your chosen `POSTGRES_PASSWORD`, then create the `crowdsec_app` role and `crowdsec` database on your central PostgreSQL 18 container:

```bash
docker exec -i postgres psql -U postgres <<'EOF'
CREATE USER crowdsec_app WITH PASSWORD '<POSTGRES_PASSWORD>';
CREATE DATABASE crowdsec OWNER crowdsec_app;
GRANT ALL PRIVILEGES ON DATABASE crowdsec TO crowdsec_app;
\c crowdsec
ALTER SCHEMA public OWNER TO crowdsec_app;
EOF
```

> [!NOTE]
> **Using Adminer instead of `psql`?** `\c crowdsec` is a `psql`-only meta-command. Run the first 3 SQL statements, switch to the newly created `crowdsec` database in Adminer, and then run `ALTER SCHEMA public OWNER TO crowdsec_app;`.

### Step 2 — Provision Config Templates on Ubuntu Server (`/srv/crowdsec/config`)

Download the zero-secret templates directly onto the Ubuntu Server (or copy them from `compose/crowdsec/config/`):

```bash
sudo mkdir -p /srv/crowdsec/config/acquis.d
sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/crowdsec/config/config.yaml.local -o /srv/crowdsec/config/config.yaml.local
sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/crowdsec/config/acquis.d/traefik.yaml -o /srv/crowdsec/config/acquis.d/traefik.yaml
```

*(Ensure `/srv/logs/traefik/access.log` already exists from [`compose/traefik`](../traefik/README.md).)*

### Step 3 — Generate Secrets (`setup_secrets.sh`)

```bash
curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/crowdsec/setup_secrets.sh | bash
```

Keep the output for Steps 1, 4, 5, 6, and 7.

### Step 4 — Deploy `compose/crowdsec` First (Dockhand)

In **Dockhand**, deploy `compose/crowdsec/compose.yaml` with `CROWDSEC_CONFIG_DIR=/srv/crowdsec/config`, `TRAEFIK_LOGS_DIR=/srv/logs/traefik`, `POSTGRES_PASSWORD`, `CROWDSEC_BOUNCER_API_KEY`, and `CROWDSEC_TM_API_KEY` (plus optional `CROWDSEC_ENROLL_KEY`).

Verify LAPI, auto-registered bouncers, and log acquisition:

```bash
docker exec crowdsec cscli lapi status
docker exec crowdsec cscli bouncers list   # Should show TRAEFIK and TRAEFIK_MANAGER
docker exec crowdsec cscli metrics         # Confirms /var/log/traefik/access.log parsing
```

### Step 5 — Register Traefik Manager Machine Login

Traefik Manager uses `CROWDSEC_TM_API_KEY` (bouncer key) to list active decisions, and a **machine login** to fetch alerts and unban IPs from the UI:

```bash
docker exec crowdsec cscli machines add traefik-manager --password '<CROWDSEC_MACHINE_PASSWORD>' --force
```

### Step 6 — Update & Redeploy `compose/traefik` (Dockhand)

In **Dockhand → `traefik` stack**, add to its encrypted vault and redeploy:
- `CROWDSEC_ENABLED=true` *(set `false` anytime as an instant bypass)*
- `CROWDSEC_BOUNCER_API_KEY=<from Step 3>`

> [!NOTE]
> `forwardedHeadersTrustedIPs` (Cloudflare IPv4 ranges) and `clientTrustedIPs` (`127.0.0.0/8`, `10.0.0.0/8`, `192.168.0.0/16` — intentionally excluding `172.16.0.0/12` Docker bridges) are declared directly as indexed labels in [`compose/traefik/compose.yaml`](../traefik/compose.yaml) so Traefik v3 unmarshals Go `[]string` plugin fields cleanly.

### Step 7 — Update `compose/traefik-manager` & `compose/prometheus`

1. In **Dockhand → `traefik-manager` stack**, add to its vault and redeploy:
   - `CROWDSEC_LAPI_URL=http://crowdsec:8080`
   - `CROWDSEC_API_KEY=<CROWDSEC_TM_API_KEY from Step 3>`
   - `CROWDSEC_MACHINE_ID=traefik-manager`
   - `CROWDSEC_MACHINE_PASSWORD=<from Step 3>`
2. In Traefik Manager (**Settings → System Monitoring**), toggle **CrowdSec** on.
3. Sync [`compose/prometheus/config/prometheus.yaml`](../prometheus/config/prometheus.yaml) to your Prometheus host config directory and reload Prometheus:
   ```bash
   curl -X POST http://127.0.0.1:9090/-/reload   # or restart prometheus via Dockhand
   ```
   *(In Grafana, import Dashboard ID **`21419`** — **CrowdSec Metrics** — which reads CrowdSec's native `:6060/metrics` Prometheus scrape directly.)*

### Step 8 — Safe End-to-End Verification

Test blocking, UI visibility, unbanning, and metrics without locking yourself out:

```bash
# 1. Inject a harmless TEST-NET-3 (RFC 5737) 2-minute ban
docker exec crowdsec cscli decisions add -i 203.0.113.10 -d 2m -r "205hlab verification"

# 2. Confirm it appears in Traefik Manager -> CrowdSec tab, then unban from UI (or CLI):
docker exec crowdsec cscli decisions delete -i 203.0.113.10

# 3. Confirm Prometheus scrape endpoint responds
docker exec prometheus wget -qO- http://crowdsec:6060/metrics | head -n 5
```

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone | `UTC` |
| `CROWDSEC_CONFIG_DIR` | Host path containing `config.yaml.local` & `acquis.d/` | `/srv/crowdsec/config` |
| `TRAEFIK_LOGS_DIR` | Shared host path to Traefik JSON `access.log` | `/srv/logs/traefik` |
| `POSTGRES_HOST` / `PORT` | Central PostgreSQL 18 endpoint | `postgres` / `5432` |
| `POSTGRES_USER` / `DB` | CrowdSec PostgreSQL role and database | `crowdsec_app` / `crowdsec` |
| `POSTGRES_PASSWORD` | PostgreSQL 18 password (`db-init.sql`) | *(generated via `setup_secrets.sh`)* |
| `CROWDSEC_BOUNCER_API_KEY` | Bouncer key registered as `TRAEFIK` | *(generated via `setup_secrets.sh`)* |
| `CROWDSEC_TM_API_KEY` | Bouncer key registered as `TRAEFIK_MANAGER` | *(generated via `setup_secrets.sh`)* |
| `CROWDSEC_ENROLL_KEY` | Optional CrowdSec Console enrollment key | *(empty)* |
| `CROWDSEC_ENROLL_NAME` | Instance display name in CrowdSec Console | `205hlab` |

---

## 💾 Backups & Healthcheck

- **Healthcheck:** Evaluates `cscli lapi status` every 30s (`start_period: 30s`).
- **Database Backups:** `crowdsec` in PostgreSQL 18 is automatically included in Databasus's nightly `pg_dump` + restore-verification cycle ([ADR-001](../../docs/adr/ADR-001-centralized-postgresql-18.md)).
- **Volume Backups:** Include `crowdsec-config` in Dockhand's Restic schedule to preserve LAPI machine keys (`local_api_credentials.yaml`).
