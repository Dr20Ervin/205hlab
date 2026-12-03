# Vaultwarden — Internal Homelab Password & API Key Vault

[![Vaultwarden](https://img.shields.io/badge/Vaultwarden-1.37.5-175DDC?style=for-the-badge&logo=bitwarden&logoColor=white)](https://github.com/dani-garcia/vaultwarden)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](https://goauthentik.io)
[![Database](https://img.shields.io/badge/Database-PostgreSQL%2018-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](../postgres/)
[![Access](https://img.shields.io/badge/Access-LAN%20Only%20(*.internal)-2ea44f?style=for-the-badge)](../../docs/adr/ADR-003-split-horizon-technitium-dns.md)

> **Internal Ingress URL (LAN Only):** `https://vault.internal.205hlab.com`  
> **Container Image:** `ghcr.io/dani-garcia/vaultwarden:1.37.5` *(pinned manual release)*  
> **Category:** Security & Secrets Management  
> **Related Architecture:** [**ADR-001**](../../docs/adr/ADR-001-centralized-postgresql-18.md) (PostgreSQL 18) · [**ADR-002**](../../docs/adr/ADR-002-authentik-unified-iam.md) (Authentik OIDC) · [**ADR-003**](../../docs/adr/ADR-003-split-horizon-technitium-dns.md) (Split-Horizon DNS) · [**ADR-009**](../../docs/adr/ADR-009-centralized-rustfs-s3-object-storage.md) (RustFS S3 Backups)

**Vaultwarden** is a lightweight, Rust-based, Bitwarden-compatible server deployed strictly on the internal `*.internal.205hlab.com` zone to store homelab service credentials, API keys, and infrastructure secrets.

---

## 🏗️ Architecture & Security Model

```mermaid
flowchart TD
    LAN["LAN Client (Browser / Extension / bw CLI)"] --> Traefik["Traefik v3\nvault.internal.205hlab.com\n(DNS-01 ACME TLS)"]

    Traefik -->|"HTTPS (LAN-Only)"| VW["Vaultwarden (1.37.5)\nPort 80 · 0.5 CPU / 512M RAM"]
    VW <-->|"Method 1: Native OIDC\n/identity/connect/oidc-signin"| Authentik["Authentik SSO\n• OIDC Provider (vaultwarden)\n• Custom email_verified Scope"]

    VW -->|"postgres_network"| PG[("PostgreSQL 18\nvaultwarden DB\n(vaultwarden_app)")]
    VW -->|"Local Volume"| Vol["vaultwarden-data (/data)\nattachments · config.json · rsa_key.pem"]

    PG -.->|"Nightly pg_dump + Verifier"| Databasus["Databasus + Verifier"]
    Databasus -.->|"s3_network"| RustFS["RustFS S3 (BinPool/rustfs)\n• databasus-backups\n• dockhand-backups"]
    Vol -.->|"Scheduled Restic (05:15)"| Dockhand["Dockhand Restic Engine"]
    Dockhand -.->|"s3_network"| RustFS
```

- **LAN-Only Exposure:** `vault.internal.205hlab.com` exists exclusively in Technitium DNS's authoritative `internal.205hlab.com` zone (replicated to `technitium-aux` on HAOS) and is never published in Cloudflare DNS.
- **Method 1 — Native Authentik OIDC:** Vaultwarden natively integrates with Authentik via OpenID Connect so Web Vault, Bitwarden browser extensions, desktop/mobile apps, and the `bw` CLI all work without Traefik ForwardAuth breaking non-browser API calls.
- **Zero-Knowledge Encryption:** Authentik OIDC handles **authentication**, while your **Master Password** still encrypts and decrypts vault entries client-side.
- **Admin Panel (`/admin`):** Protected on the LAN-only route by an Argon2id PHC hash (`VW_ADMIN_TOKEN`) with Vaultwarden's built-in rate limiting.

> [!CAUTION]
> **Break-Glass / Circular Dependency Rule**
> Because Vaultwarden relies on **PostgreSQL 18**, **Traefik**, **Authentik**, and **Dockhand**, never store the *only* copy of bootstrap recovery credentials inside Vaultwarden. Keep an offline / iCloud Passwords break-glass copy of your Vaultwarden Master Password, Dockhand's master encryption key, and PostgreSQL/Authentik emergency credentials.

---

## 🔐 Authentik OIDC Configuration (Method 1)

Follow the official Authentik integration steps on `https://authentik.205hlab.com`:

### 1. Create Access Group
- Navigate to **Directory → Groups** and create `vaultwarden_users`, then add your authorized account(s).

### 2. Create Custom Email Scope Mapping
Vaultwarden requires the `email` scope to return `email_verified: True` (Authentik's default mapping returns `False`):
- Navigate to **Customization → Property Mappings → Create → Scope Mapping**:
  - **Name:** `Vaultwarden Email Scope`
  - **Scope name:** `email`
  - **Expression:**
    ```python
    return {
        "email": request.user.email,
        "email_verified": True
    }
    ```

### 3. Create OAuth2/OIDC Provider & Application
- Navigate to **Applications → Applications → New Application**:
  - **Name:** `Vaultwarden` · **Slug:** `vaultwarden`
  - **Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/vaultwarden.svg`
  - **Provider Type:** `OAuth2/OpenID Connect`
  - **Client Type:** `Confidential`
  - **Redirect URI (`Strict` · `Authorization`):**
    ```text
    https://vault.internal.205hlab.com/identity/connect/oidc-signin
    ```
  - **Signing Key:** Select your Authentik signing certificate.
  - **Advanced protocol settings:**
    - Set **Access token validity** to **more than 5 minutes** (e.g., `minutes=10` or `hours=1`).
    - Under **Scopes**, **remove** `authentik default OAuth Mapping: OpenID 'email'` and **add**:
      - `Vaultwarden Email Scope` *(custom mapping above)*
      - `authentik default OAuth Mapping: OpenID 'offline_access'`
      - `authentik default OAuth Mapping: OpenID 'openid'`
      - `authentik default OAuth Mapping: OpenID 'profile'`
  - **Policy / Group Bindings:** Bind to `vaultwarden_users`.
- Copy the generated **Client ID** and **Client Secret** into Dockhand's encrypted vault as `VW_SSO_CLIENT_ID` and `VW_SSO_CLIENT_SECRET`.

---

## 🗄️ PostgreSQL 18 Initialization

Execute [`db-init.sql`](db-init.sql) against the centralized PostgreSQL 18 instance before first launch (replace `your_secure_password` with the output of `./setup_secrets.sh`):

```bash
docker exec -i postgres psql -U postgres < compose/vaultwarden/db-init.sql
```

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain name | `205hlab.com` |
| `TZ` | Container timezone | `UTC` |
| `POSTGRES_HOST` | Central PostgreSQL 18 container hostname | `postgres` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `POSTGRES_DB` | Vaultwarden database name | `vaultwarden` |
| `POSTGRES_USER` | Least-privilege PostgreSQL role | `vaultwarden_app` |
| `POSTGRES_PASSWORD` | Role password *(Dockhand encrypted vault)* | *(Generated via `./setup_secrets.sh`)* |
| `VW_ADMIN_TOKEN` | Argon2id PHC hash for `/admin` *(Dockhand vault)* | `$argon2id$v=19$...` |
| `VW_SIGNUPS_ALLOWED` | Allow direct non-SSO signups | `false` |
| `VW_INVITATIONS_ALLOWED` | Allow admin invitations | `true` |
| `VW_SSO_ENABLED` | Enable native OIDC Single Sign-On | `true` |
| `VW_SSO_CLIENT_ID` | Authentik OIDC Client ID *(Dockhand vault)* | *(From Authentik Provider)* |
| `VW_SSO_CLIENT_SECRET` | Authentik OIDC Client Secret *(Dockhand vault)* | *(From Authentik Provider)* |
| `VW_SSO_SCOPES` | OIDC scopes requested from Authentik | `email profile offline_access` |
| `VW_SSO_ALLOW_UNKNOWN_EMAIL_VERIFICATION` | Reject unverified email claims | `false` |
| `VW_SSO_CLIENT_CACHE_EXPIRATION` | OIDC discovery/JWKS cache TTL (`0` = default) | `0` |
| `VW_SSO_ONLY` | Disable master-password-only login once OIDC works | `false` *(flip to `true` after testing)* |
| `VW_SSO_SIGNUPS_MATCH_EMAIL` | Match first SSO login to existing account by email | `true` |

---

## 🚀 First-Time Deployment & Verification

1. **Technitium DNS (`technitium.internal.205hlab.com`):** Add an `A` (or `CNAME`) record for `vault.internal.205hlab.com` in the local `internal.205hlab.com` zone.
2. **Database:** Run `db-init.sql` against `postgres`.
3. **Secrets:** Run `./setup_secrets.sh` for `POSTGRES_PASSWORD` and generate `VW_ADMIN_TOKEN` with:
   ```bash
   docker run --rm -it ghcr.io/dani-garcia/vaultwarden:1.37.5 /vaultwarden hash
   ```
4. **Deploy via Dockhand:** Add the `compose/vaultwarden/compose.yaml` stack, inject the encrypted secrets, and deploy.
5. **Verify OIDC Login:** Open `https://vault.internal.205hlab.com`, enter your verified Authentik email, click **Use single sign-on**, authenticate through Authentik, and set your Master Password. Once confirmed, optionally set `VW_SSO_ONLY=true` in Dockhand.

---

## 💾 Backups & Disaster Recovery

Vaultwarden state is protected across **both** automated backup tiers writing to **RustFS S3** (`BinPool/rustfs`):

1. **PostgreSQL 18 (`vaultwarden` DB) → Databasus + `databasus-verifier`:**
   - Register `vaultwarden` (`postgres:5432`) in **Databasus** (`databasus.internal.205hlab.com`) with nightly encrypted dumps to the `databasus-backups` bucket and **`After backup`** automated restore verification enabled.
   - Backs up all encrypted vault ciphers (passwords, API keys, secure notes), users, folders, and 2FA seeds.
2. **Data Volume (`vaultwarden-data` → `/data`) → Dockhand Restic:**
   - Add a scheduled encrypted **Restic** backup job in **Dockhand** targeting `vaultwarden-data` → RustFS `dockhand-backups` bucket (staggered at `05:15 AM`, `Keep 7d/4w/6m`).
   - Preserves encrypted file attachments (`attachments/` — SSH keys, WireGuard configs, recovery codes), `sends/`, `config.json`, and `rsa_key.pem`.
3. **Offline Break-Glass Export:** Periodically export an encrypted Bitwarden `.json` backup alongside your offline recovery archive.

See [**`docs/runbooks/disaster-recovery.md`**](../../docs/runbooks/disaster-recovery.md) for single-DB rollback and bare-metal recovery procedures.
