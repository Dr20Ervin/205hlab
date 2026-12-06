# Traefik Manager — Reverse Proxy Management UI & Log Analytics

[![Traefik Manager](https://img.shields.io/badge/Traefik%20Manager-v1.16.0-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://github.com/chr0nzz/traefik-manager)
[![Authentik](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../authentik/README.md)
[![Access](https://img.shields.io/badge/Access-LAN%20Only%20(ADR--003)-2ea44f?style=for-the-badge)](../../docs/adr/ADR-003-split-horizon-technitium-dns.md)
[![Runtime](https://img.shields.io/badge/User-Non--Root%20PUID%2FPGID-blue?style=for-the-badge)](#security-posture--least-privilege)

> **Primary Ingress URL:** `https://traefik.internal.205hlab.com` *(LAN-only via Split-Horizon DNS)*
> **Authentication:** Method 1 — Native Authentik OIDC (`AUTH_ENABLED=false`, `traefik_admins` group)
> **Category:** Ingress & Management
> **Pinned Version:** `ghcr.io/chr0nzz/traefik-manager:1.16.0`

**Traefik Manager** provides a unified management and observability dashboard for the primary `205hlab` Traefik v3 instance—giving you a live Docker router/service inventory, topology Route Map, dynamic YAML route/middleware editor, and interactive JSON access log analytics without exposing the Traefik dashboard or API to the public internet.

---

## 🏗️ Architecture & Network Flow

```text
[ LAN Client ]
      │ HTTPS (:443)
      ▼
[ Traefik v3 (traefik_network) ]
  ├── Routes https://traefik.internal.205hlab.com ──► [ Traefik Manager (:5000) ]
  └── Serves api@internal on :8081 (BasicAuth)    ◄── Polls /api/* internally
                                                       ├── Reads/writes ${DYNAMIC_PATH} (/app/traefik-dynamic:rw)
                                                       ├── Reads ${TRAEFIK_LOGS_DIR} (/app/logs:ro)
                                                       └── Authenticates users via Authentik OIDC (PKCE + JWKS)
```

### Security Posture & Least Privilege

- **Split-Horizon LAN-Only ([ADR-003](../../docs/adr/ADR-003-split-horizon-technitium-dns.md)):** Like Dockhand, Technitium DNS, Vaultwarden, and RustFS Console, Traefik Manager is bound strictly to `traefik.internal.205hlab.com` and never exists in public Cloudflare DNS.
- **Native Authentik OIDC ([ADR-002](../../docs/adr/ADR-002-authentik-unified-iam.md)):** Built-in password login is disabled (`AUTH_ENABLED=false`), forcing Authentik SSO (`OIDC_AUTO_LOGIN=true`) with PKCE `S256`, JWKS verification, and strict group gating (`OIDC_ALLOWED_GROUPS=traefik_admins`).
- **Non-Root Execution (`PUID`/`PGID`):** Runs unprivileged (`1000:1000`) with `security_opt: no-new-privileges:true` and strict cgroup limits (`1.0` CPU / `512M` RAM).
- **Minimal Blast Radius (Intentionally Omitted Mounts):**
  - **No `acme.json` mount:** TLS private keys inside `traefik-certs` remain completely inaccessible to the web UI (also avoids requiring `root` to read `0600` key material).
  - **No `traefik.yml` or Docker socket:** Static Traefik configuration remains declaratively version-controlled in [`compose/traefik/compose.yaml`](../traefik/compose.yaml) and deployed via Dockhand GitOps.
  - **Internal-Only API (`:8081`):** Traefik keeps `--api.insecure=false`; `api@internal` is reachable solely over `traefik_network` behind `traefik_api_auth@docker` BasicAuth and is never published in `ports:`.
- **Separated State vs. Dynamic Config:** Application state (`manager.yml`, `.secret_key`, `.otp_key`) lives in the `traefik-manager-config` named volume (`/app/config`), isolated from Traefik's live dynamic YAML directory bind-mounted at `/app/traefik-dynamic` (`CONFIG_DIR`).

---

## 🚀 End-to-End Setup & Rebuild Runbook

Follow these steps in order when deploying from scratch or rebuilding on a fresh Ubuntu Server.

### Step 1 — Host Directories, Named Volumes & Logrotate

Traefik Manager checks writability of `/app/config`, `/app/backups`, and `/app/traefik-dynamic` on startup as `PUID:PGID` (`1000:1000`) and intentionally does not `chown` mounted volumes.

> [!IMPORTANT]
> **Prevent Empty-Volume Ownership Reset:** Because `/app/config` already exists inside the container image as `root:root`, Docker's default volume copy-up overwrites ownership back to `root:root` if a brand-new named volume is completely empty. Creating `/c/cache` and `/b/.keep` before `chown` keeps both volumes non-empty so `1000:1000` ownership sticks across container recreates.

```bash
# 1. Create log directory and make Traefik's dynamic YAML directory writable by 1000:1000
#    (Adjust /srv/traefik/dynamic if your DYNAMIC_PATH uses another host path)
sudo mkdir -p /srv/logs/traefik
sudo chown -R 1000:1000 /srv/traefik/dynamic

# 2. Create named volumes and initialize non-empty 1000:1000 ownership
docker volume create traefik-manager-config
docker volume create traefik-manager-backups
docker run --rm -v traefik-manager-config:/c -v traefik-manager-backups:/b alpine \
  sh -c 'mkdir -p /c/cache && touch /b/.keep && chown -R 1000:1000 /c /b'

# 3. Install SSD-friendly access log rotation (3 days max, 10M cap)
sudo tee /etc/logrotate.d/traefik-access > /dev/null <<'EOF'
/srv/logs/traefik/access.log {
    daily
    rotate 3
    maxsize 10M
    missingok
    notifempty
    compress
    delaycompress
    postrotate
        docker kill --signal=USR1 traefik >/dev/null 2>&1 || true
    endscript
}
EOF
```

### Step 2 — Generate Secrets (`setup_secrets.sh`)

Run from your local clone (`compose/traefik-manager/setup_secrets.sh`) or directly on the Ubuntu Server:

```bash
curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/traefik-manager/setup_secrets.sh | bash
```

Keep the output for Steps 5 and 6:
- Paste `TRAEFIK_API_BASICAUTH` **verbatim** (with single `$` signs — do **not** double-escape `$$` in Dockhand env vars) into **`traefik`**'s Dockhand vault.
- Paste `SECRET_KEY`, `OTP_ENCRYPTION_KEY`, `TRAEFIK_API_USER`, and `TRAEFIK_API_PASSWORD` into **`traefik-manager`**'s Dockhand vault.

### Step 3 — Technitium DNS Record

In Technitium DNS (`internal.205hlab.com` authoritative zone), add an `A` record:
- **Name:** `traefik` (`traefik.internal.205hlab.com`)
- **IPv4 Address:** Ubuntu Server LAN IP *(automatically replicates to `technitium-aux` via Catalog Zone)*

### Step 4 — Authentik OIDC Provisioning

1. **Create RBAC Group:** In Authentik (**Directory → Groups**), create `traefik_admins` and assign your administrator account(s).
2. **Create OAuth2/OIDC Provider & Application:**
   - **Name:** `Traefik Manager` · **Slug:** `traefik-manager` · **Group:** `Ingress & Management`
   - **Launch URL:** `https://traefik.internal.205hlab.com`
   - **Provider Type:** `OAuth2/OpenID Provider` · **Client Type:** `Confidential`
   - **Signing Key:** Select your default Authentik signing certificate
   - **Redirect URI (`Strict`):** `https://traefik.internal.205hlab.com/auth/oidc/callback`
   - **Selected Scopes:** `openid`, `email`, `profile` *(plus group claim scope if customized; Authentik includes `groups` in `profile` / default claims)*
3. **Policy / Group Bindings:** Bind `traefik_admins` to the `Traefik Manager` application.

### Step 5 — Update & Redeploy `compose/traefik` First (Dockhand)

In **Dockhand → `traefik` stack**:
1. Add `TRAEFIK_LOGS_DIR=/srv/logs/traefik` and `TRAEFIK_API_BASICAUTH=<from Step 2>` to `traefik`'s encrypted vault.
2. Redeploy `traefik` and verify the BasicAuth `$` characters survived intact and `:8081` is not exposed on the host:
   ```bash
   docker inspect traefik --format '{{index .Config.Labels "traefik.http.middlewares.traefik_api_auth.basicauth.users"}}' | cut -c1-24
   ss -tulpn | grep 8081   # Expect empty output (internal Docker network only)
   ```

### Step 6 — Deploy `compose/traefik-manager` (Dockhand)

In **Dockhand**, deploy `compose/traefik-manager/compose.yaml` with `FQDN`, `TZ`, `PUID=1000`, `PGID=1000`, `DYNAMIC_PATH`, `TRAEFIK_LOGS_DIR=/srv/logs/traefik`, the secrets from Step 2, and the Authentik `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` from Step 4 (or copy `example.env` to `.env` for manual CLI fallback).

### Step 7 — Verify & Enable Logs Tab

```bash
# 1. Confirm container is healthy and running non-root (UID 1000)
docker ps --filter name=traefik-manager
docker exec traefik-manager ps -o user,comm

# 2. Confirm internal :8081 API rejects unauthenticated calls (401) and accepts BasicAuth (200)
docker exec traefik-manager curl -s -o /dev/null -w "%{http_code}\n" http://traefik:8081/api/overview
docker exec traefik-manager sh -c 'curl -fsS -u "$TRAEFIK_API_USER:$TRAEFIK_API_PASSWORD" http://traefik:8081/api/version'

# 3. Confirm internal FQDN does not exist in public DNS (expect empty/NXDOMAIN)
dig @1.1.1.1 traefik.internal.205hlab.com +short
```

Open **`https://traefik.internal.205hlab.com`**:
- Confirm automatic redirect to Authentik SSO and login as a member of `traefik_admins`.
- **Docker**, **Dashboard**, and **Route Map** tabs enable automatically when Traefik Manager polls `http://traefik:8081/api/overview`.
- Go to **Settings → System Monitoring** and toggle **Logs** on to activate the JSON access log analytics tab (`/app/logs/access.log`).
- Once [`compose/crowdsec/`](../crowdsec/README.md) is deployed and `CROWDSEC_API_KEY` / `CROWDSEC_MACHINE_*` are set in Dockhand, toggle **CrowdSec** on under **Settings → System Monitoring** to enable live decisions, alerts, and unbanning.

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Primary homelab domain | `205hlab.com` |
| `TZ` | Container timezone | `UTC` |
| `PUID` / `PGID` | Non-root runtime UID/GID owning host dirs & named volumes | `1000` |
| `DYNAMIC_PATH` | Shared host path to Traefik dynamic YAML files | `/srv/traefik/dynamic` |
| `TRAEFIK_LOGS_DIR` | Host path to Traefik JSON access log directory | `/srv/logs/traefik` |
| `INACTIVITY_TIMEOUT_MINUTES` | Idle session expiry in minutes | `120` |
| `BACKUP_KEEP_COUNT` | Timestamped dynamic config backups retained | `20` |
| `SECRET_KEY` | Flask session signing key (`>= 32` chars) | *(generated via `setup_secrets.sh`)* |
| `OTP_ENCRYPTION_KEY` | 32-byte URL-safe base64 Fernet encryption key | *(generated via `setup_secrets.sh`)* |
| `TRAEFIK_API_USER` | Username for Traefik `:8081` internal BasicAuth | `traefik-manager` |
| `TRAEFIK_API_PASSWORD` | Password matching `TRAEFIK_API_BASICAUTH` | *(generated via `setup_secrets.sh`)* |
| `OIDC_SLUG` | Authentik application slug | `traefik-manager` |
| `OIDC_CLIENT_ID` | Authentik OAuth2 Client ID | *(from Authentik)* |
| `OIDC_CLIENT_SECRET` | Authentik OAuth2 Client Secret | *(from Authentik)* |
| `OIDC_DISPLAY_NAME` | Login button label | `Authentik SSO` |
| `OIDC_GROUPS_CLAIM` | Token claim carrying group membership | `groups` |
| `OIDC_ALLOWED_GROUPS` | Comma-separated groups permitted to log in | `traefik_admins` |
| `OIDC_AUTO_LOGIN` | Automatically redirect `/login` to Authentik | `true` |
| `CROWDSEC_LAPI_URL` | Optional CrowdSec LAPI endpoint (`crowdsec` stack) | `http://crowdsec:8080` |
| `CROWDSEC_API_KEY` | Optional CrowdSec bouncer API key (`TRAEFIK_MANAGER`) | *(generated via `crowdsec/setup_secrets.sh`)* |
| `CROWDSEC_MACHINE_ID` | Optional CrowdSec machine username (for alerts & unbanning) | `traefik-manager` |
| `CROWDSEC_MACHINE_PASSWORD` | Optional CrowdSec machine password (`cscli machines add`) | *(generated via `crowdsec/setup_secrets.sh`)* |

---

## 💾 Backups & Healthcheck

- **Healthcheck:** Evaluates `curl -fsS http://127.0.0.1:5000/api/health` every 30s.
- **State Backups:** Include the `traefik-manager-config` named volume in Dockhand's encrypted Restic backup schedule to preserve `manager.yml`, `.secret_key`, and `.otp_key`. Dynamic YAML edits automatically snapshot into the `traefik-manager-backups` named volume (`BACKUP_KEEP_COUNT=20`).
