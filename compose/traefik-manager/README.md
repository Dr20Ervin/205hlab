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

## 🛠️ Prerequisites (Ubuntu Server)

### 1. Host Directories, Named Volumes & Ownership

Traefik Manager checks writability of `/app/config`, `/app/backups`, and `/app/traefik-dynamic` on startup as `PUID:PGID` (`1000:1000`) and intentionally does not `chown` mounted volumes. Prepare the host bind mounts and initialize ownership on the two named volumes once before first start:

```bash
sudo mkdir -p /srv/logs/traefik
sudo chown -R 1000:1000 /srv/traefik/dynamic
docker volume create traefik-manager-config && docker volume create traefik-manager-backups
docker run --rm -v traefik-manager-config:/c -v traefik-manager-backups:/b alpine chown 1000:1000 /c /b
```

> [!NOTE]
> Adjust `/srv/traefik/dynamic` above if your `DYNAMIC_PATH` in `compose/traefik` points to a different host directory (for example `/mnt/storage/traefik/dynamic`). Also ensure `/etc/logrotate.d/traefik-access` is installed per [`compose/traefik/README.md`](../traefik/README.md#json-access-logging--ssd-friendly-log-rotation) to keep `/srv/logs/traefik/access.log` bounded on your SSD.

### 2. Technitium DNS Record

In Technitium DNS (`internal.205hlab.com` authoritative zone), add an `A` record:
- **Name:** `traefik` (`traefik.internal.205hlab.com`)
- **IPv4 Address:** Ubuntu Server LAN IP *(automatically replicates to `technitium-aux` via Catalog Zone)*

### 3. Authentik OIDC Provisioning

1. **Create RBAC Group:** In Authentik (**Directory → Groups**), create `traefik_admins` and assign your administrator account(s).
2. **Create OAuth2/OIDC Provider & Application:**
   - **Name:** `Traefik Manager` · **Slug:** `traefik-manager` · **Group:** `Ingress & Management`
   - **Launch URL:** `https://traefik.internal.205hlab.com`
   - **Client Type:** `Confidential`
   - **Signing Key:** Select your default Authentik signing certificate
   - **Redirect URI (`Strict`):** `https://traefik.internal.205hlab.com/auth/oidc/callback`
   - **Selected Scopes:** `openid`, `email`, `profile` *(plus group claim scope if customized; Authentik includes `groups` in `profile` / default claims)*
3. **Policy / Group Bindings:** Bind `traefik_admins` to the `Traefik Manager` application.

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

---

## 🚀 Deployment & Post-Deploy Steps

> [!TIP]
> **Production GitOps CI/CD via Dockhand:**
> Generate credentials with `./setup_secrets.sh`, inject `SECRET_KEY`, `OTP_ENCRYPTION_KEY`, `TRAEFIK_API_USER`, `TRAEFIK_API_PASSWORD`, `OIDC_CLIENT_ID`, and `OIDC_CLIENT_SECRET` into the `traefik-manager` Dockhand vault, and inject `TRAEFIK_LOGS_DIR` + `TRAEFIK_API_BASICAUTH` into the `traefik` Dockhand vault.

1. **Generate Secrets:**
   ```bash
   cd compose/traefik-manager
   chmod +x setup_secrets.sh && ./setup_secrets.sh
   ```
2. **Deploy / Sync via Dockhand** (or manually `docker compose up -d` after updating `compose/traefik`).
3. **First Login & Enable Logs Tab:**
   - Open `https://traefik.internal.205hlab.com` — it automatically redirects to Authentik SSO and signs in members of `traefik_admins`.
   - The **Docker**, **Dashboard**, and **Route Map** tabs enable automatically when Traefik Manager polls `http://traefik:8081/api/overview`.
   - Go to **Settings → System Monitoring** and toggle **Logs** on to activate the JSON access log analytics tab (`/app/logs/access.log`).

---

## 💾 Backups & Healthcheck

- **Healthcheck:** Evaluates `curl -fsS http://127.0.0.1:5000/api/health` every 30s.
- **State Backups:** Include the `traefik-manager-config` named volume in Dockhand's encrypted Restic backup schedule to preserve `manager.yml`, `.secret_key`, and `.otp_key`. Dynamic YAML edits automatically snapshot into the `traefik-manager-backups` named volume (`BACKUP_KEEP_COUNT=20`).
