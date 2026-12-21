# Authentik — Identity & Access Management (IAM) Hub

[![Authentik](https://img.shields.io/badge/Authentik-2026.11.0-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](https://goauthentik.io)
[![Architecture](https://img.shields.io/badge/Architecture-Server%20%2B%20Worker-blue?style=for-the-badge)](../../docs/adr/ADR-002-authentik-unified-iam.md)
[![Zero Trust](https://img.shields.io/badge/Policy-Zero--Trust%20Gateway-green?style=for-the-badge)](https://docs.goauthentik.io/add-secure-apps/providers/proxy/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL%2018-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)

> **Identity & Access Management (IAM) Hub** for the `205hlab` production homelab.  
> Authentik acts as the centralized single sign-on (SSO), OAuth2/OIDC identity provider (IdP), and Traefik ForwardAuth security perimeter for **39 active homelab services**.
> **Architecture Decision Record:** See [**ADR-002: Enforce Unified Zero-Trust IAM with Authentik (Native OIDC & Traefik ForwardAuth)**](../../docs/adr/ADR-002-authentik-unified-iam.md) for the security rationale behind this stack.

---

## Architectural Overview

Every service exposed in `205hlab` is strictly gated behind Authentik. The architecture employs a **two-tier authentication strategy**:

```mermaid
flowchart TD
    WAN["🌐 Client Request (WAN / LAN)"] --> Traefik["Traefik v3 Reverse Proxy"]

    subgraph AuthentikCore ["Authentik Identity Engine"]
        Server["authentik-server (:9000)"]
        Worker["authentik-worker"]
        Postgres[("PostgreSQL 18<br/>authentik DB")]
        Outpost["authentik Embedded Outpost<br/>ForwardAuth Handler"]
        
        Server <--> Postgres
        Worker <--> Postgres
        Server <--> Outpost
    end

    Traefik <-->|1. ForwardAuth Check<br/>/outpost.goauthentik.io/auth/traefik| Outpost

    subgraph NativeOIDC ["Tier 1: Native OAuth2 / OIDC"]
        Grafana["Grafana 13"]
        Mealie["Mealie"]
        Paperless["Paperless-ngx"]
        Kavita["Kavita"]
        Jellyfin["Jellyfin (SSO Plugin)"]
        FreshRSS["FreshRSS"]
        Resume["Reactive Resume"]
        Qui["qui"]
        Profilarr["Profilarr"]
        Technitium["Technitium DNS"]
        TraefikManager["Traefik Manager"]
        Dockhand["Dockhand"]
        RustFS["RustFS Console"]
        Vikunja["Vikunja"]
        Vaultwarden["Vaultwarden"]
    end

    subgraph ProxyAuth ["Tier 2: Traefik ForwardAuth (Proxy Providers)"]
        Servarr["Sonarr · Radarr · Lidarr · Bazarr · Prowlarr · Chaptarr"]
        WebTools["IT-Tools · Omni-Tools · Draw.io · BentoPDF"]
        NetMon["Speedtest Tracker · MyIP"]
        InternalOps["Adminer · Alloy · Databasus · PeaNUT · ChangeDetection · SearXNG · Seerr · Tracearr · Uptime Kuma · Umami"]
    end

    Traefik -->|2a. Authenticated Header Injection| ProxyAuth
    Traefik -->|2b. Route to OIDC App| NativeOIDC
    NativeOIDC <-->|3. Token & UserInfo Exchange<br/>/application/o/token/| Server
```

1. **Tier 1 — Native OAuth2 / OIDC (15 Services)**: For applications with built-in SSO capabilities (e.g. Mealie, Grafana, Paperless-ngx, Kavita, Jellyfin, Vikunja, RustFS Console, Vaultwarden, Traefik Manager). The user authenticates against Authentik directly via OIDC flows, and permissions are mapped using tokens, scopes, and group claims.
2. **Tier 2 — Traefik ForwardAuth / Proxy Providers (24 Active Services)**: For applications without native OIDC or where uniform pre-authentication is required (e.g. Sonarr, Radarr, IT-Tools, Adminer, Alloy). Traefik intercepts incoming HTTP/S requests and checks session validity with Authentik's embedded outpost before proxying the request to the upstream container.

---

## Traefik ForwardAuth Middleware Configuration

The core ForwardAuth middleware is declared directly in `compose/authentik/compose.yaml` and attached to Traefik routers across all compose stacks:

```yaml
labels:
  - "traefik.enable=true"
  - "traefik.docker.network=traefik_network"
  - "traefik.http.services.authentik_web.loadBalancer.server.port=9000"
  
  # ForwardAuth Middleware Definition
  - "traefik.http.middlewares.authentik.forwardauth.address=http://authentik-server:9000/outpost.goauthentik.io/auth/traefik"
  - "traefik.http.middlewares.authentik.forwardauth.trustForwardHeader=true"
  - "traefik.http.middlewares.authentik.forwardauth.maxResponseBodySize=4194304"
  - "traefik.http.middlewares.authentik.forwardauth.authResponseHeaders=X-authentik-username,X-authentik-groups,X-authentik-entitlements,X-authentik-email,X-authentik-name,X-authentik-uid,X-authentik-jwt,X-authentik-meta-jwks,X-authentik-meta-outpost,X-authentik-meta-provider,X-authentik-meta-app,X-authentik-meta-version"
```

### Applying ForwardAuth to Any Upstream Stack
To protect any upstream service (e.g., `sonarr`, `radarr`, `speedtest`), add this single label to its Traefik router in `compose.yaml`:
```yaml
labels:
  - "traefik.http.routers.<service>_https.middlewares=authentik@docker"
```

---

## Authentik Group & RBAC Taxonomy

Access to applications, administrative privileges, and internal role mappings are governed strictly by Authentik Groups:

| Domain | Group Name | Description & In-App Role Mapping |
| :--- | :--- | :--- |
| **IAM Core** | `authentik Admins` | Full administrative control over Authentik server, flows, outposts, and policies |
| | `authentik Agent-Users` | System integration accounts & automated agent service principals |
| | `authentik Read-only` | Read-only auditor access to Authentik administration |
| **Databases & Ops** | `pgdb_admins` | Access to central PostgreSQL administration tools (Adminer, Databasus) |
| | `dockhand_admins` | Administrator access to Dockhand Docker container management UI |
| | `technitium_admins` | Full administrator rights on primary and auxiliary Technitium DNS servers |
| | `technitium_dns-admins` | DNS record management & zone editing rights on Technitium |
| | `traefik_admins` | Administrator access to Traefik Manager UI (`traefik.internal.205hlab.com`) via Native OIDC |
| | `rustfs_admins` | Administrator access to RustFS S3 Console (`s3-console.internal.205hlab.com`) via Native OIDC |
| | `vaultwarden_users` | Access to internal Vaultwarden password & API key vault (`vault.internal.205hlab.com`) via OIDC |
| **Observability** | `grafana_admins` | Mapped to Grafana **Admin** role via `entitlements` claim |
| | `grafana_editors` | Mapped to Grafana **Editor** role (create/edit dashboards and alert rules) |
| | `grafana_viewers` | Mapped to Grafana **Viewer** role (read-only telemetry viewing) |
| | `umami_admins` | Access to self-hosted Umami v3 analytics admin dashboard (`umami.internal.205hlab.com`) |
| | `kuma_admins` | Access to primary Uptime Kuma monitoring dashboard (`uptime.205hlab.com`) |
| **Household SaaS** | `mealie_admins` | Mapped to Mealie **Admin** role (system settings, recipe management, household control) |
| | `mealie_users` | Mapped to Mealie **User** role (view recipes, generate shopping lists, log meals) |
| | `paperless_admins` | Document management administrator (system settings, global tags, users) |
| | `paperless_users` | Standard document viewing, tagging, and archiving permissions |
| | `freshrss_users` | Access to personal RSS feed reader & subscription dashboard |
| | `reactive-resume_users` | Access to Reactive Resume builder, resume creation, and PDF export |
| | `vikunja_users` | Access to Vikunja task management, kanban boards, and maintenance checklist |
| **Media & Library** | `jellyfin-admins` | Jellyfin media server administrator (libraries, hardware transcoding, plugins) |
| | `jellyfin-users` | Standard streaming access for household members |
| | `jellyfin-kids` | Curated children's profile access with rating restrictions |
| | `jellyfin-users-hun` | Hungarian-localized library access profile |
| | `kavita_users` | Access to Kavita digital book, comic, and manga libraries |
| | `servarr_users` | Access to media automation suite (Sonarr, Radarr, Lidarr, Bazarr, Chaptarr, Prowlarr) |
| | `qui_users` | Access to qui (qBittorrent WebUI) download manager |
| | `metube_users` | Access to MeTube video/audio downloader |
| **Utilities & Net** | `it-tools_users` | Access to developer & sysadmin client-side utilities |
| | `web-tools_users` | Access to Web Tools suite (Omni-Tools, Draw.io, BentoPDF) |
| | `searxng_users` | Access to SearXNG private metasearch engine |
| | `speedtest_users` | Access to Speedtest Tracker network performance dashboard |
| | `myip_users` | Access to MyIP IP & DNS leak detection tool |
| | `changedetection_admins` | Access to ChangeDetection.io webpage monitoring & alerting |

---

## Master Integration Matrix (39 Active Services)

### 1. Native OAuth2 / OpenID Connect (OIDC) Applications

These services use native OIDC authentication flows against Authentik's OAuth2 endpoints (`/application/o/<slug>/.well-known/openid-configuration`):

| Service | Ingress URL | Auth Type | Primary Group | Detailed Guide |
| :--- | :--- | :--- | :--- | :--- |
| **Dockhand** | `dockhand.internal.205hlab.com` | OAuth2 / OIDC | `dockhand_admins` | *(internal)* |
| **FreshRSS** | `freshrss.205hlab.com` | OAuth2 / OIDC | `freshrss_users` | [`compose/freshrss/`](../freshrss/) |
| **Grafana** | `grafana.205hlab.com` | OAuth2 / OIDC | `grafana_admins` / `editors` | [`compose/grafana/`](../grafana/) |
| **Jellyfin** | `jellyfin.205hlab.com` | OIDC (SSO Plugin) | `jellyfin-users` / `admins` | [`compose/jelly/`](../jelly/) |
| **Kavita** | `kavita.205hlab.com` | OAuth2 / OIDC | `kavita_users` | [`compose/kavita/`](../kavita/) |
| **Mealie** | `mealie.205hlab.com` | OAuth2 / OIDC | `mealie_admins` / `users` | [`compose/mealie/`](../mealie/) |
| **Paperless-ngx**| `paperless.205hlab.com` | OAuth2 / OIDC | `paperless_admins` / `users` | [`compose/paperless/`](../paperless/) |
| **Profilarr** | `profilarr.205hlab.com` | OAuth2 / OIDC | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **Qui** | `qui.205hlab.com` | OAuth2 / OIDC | `qui_users` | [`compose/downloaderr/`](../downloaderr/) |
| **Reactive Resume**| `resume.205hlab.com` | OAuth2 / OIDC | `reactive-resume_users` | [`compose/reactive-resume/`](../reactive-resume/) |
| **RustFS Console** | `s3-console.internal.205hlab.com` | OAuth2 / OIDC | `rustfs_admins` | [`compose/rustfs/`](../rustfs/) |
| **Technitium DNS**| `technitium.internal.205hlab.com`| OAuth2 / OIDC | `technitium_admins` | [`compose/technitium/`](../technitium/) |
| **Traefik Manager**| `traefik.internal.205hlab.com`| OAuth2 / OIDC | `traefik_admins` | [`compose/traefik-manager/`](../traefik-manager/) |
| **Vaultwarden** | `vault.internal.205hlab.com` | OAuth2 / OIDC | `vaultwarden_users` | [`compose/vaultwarden/`](../vaultwarden/) |
| **Vikunja** | `vikunja.205hlab.com` | OAuth2 / OIDC | `vikunja_users` | [`compose/vikunja/`](../vikunja/) |

### 2. Traefik ForwardAuth (Proxy Providers)

These services do not implement native OIDC or are hardened by enforcing zero-trust pre-authentication at the Traefik edge via Authentik Proxy Providers:

| Service | Ingress URL | Auth Type | Primary Group | Stack Folder |
| :--- | :--- | :--- | :--- | :--- |
| **Adminer** | `adminer.internal.205hlab.com` | ForwardAuth | `pgdb_admins` | [`compose/postgres/`](../postgres/) |
| **Alloy** | `alloy.internal.205hlab.com` | ForwardAuth | `homelab_admins` | [`compose/alloy/`](../alloy/) |
| **Bazarr** | `bazarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **BentoPDF** | `pdf.205hlab.com` | ForwardAuth | `web-tools_users` | [`compose/web-tools/`](../web-tools/) |
| **Changedetection**| `changedetection.internal.205hlab.com` | ForwardAuth | `changedetection_admins` | [`compose/changedetection/`](../changedetection/) |
| **Chaptarr** | `chaptarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **Databasus** | `databasus.internal.205hlab.com` | ForwardAuth | `pgdb_admins` | [`compose/databasus/`](../databasus/) |
| **Draw.io** | `draw.205hlab.com` | ForwardAuth | `web-tools_users` | [`compose/web-tools/`](../web-tools/) |
| **IT-Tools** | `it-tools.205hlab.com` | ForwardAuth | `it-tools_users` | [`compose/web-tools/`](../web-tools/) |
| **Lidarr** | `lidarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **MeTube** | `metube.205hlab.com` | ForwardAuth | `metube_users` | [`compose/downloaderr/`](../downloaderr/) |
| **MyIP** | `myip.internal.205hlab.com` | ForwardAuth | `myip_users` | [`compose/network-mon/`](../network-mon/) |
| **Omni-Tools** | `omni.205hlab.com` | ForwardAuth | `web-tools_users` | [`compose/web-tools/`](../web-tools/) |
| **PeaNUT** | `nut.internal.205hlab.com` | ForwardAuth | `grafana_admins` | [`compose/peanut/`](../peanut/) |
| **Prometheus** *(Archived)* | `prometheus.internal.205hlab.com` | ForwardAuth | `grafana_admins` | [`archived/compose/prometheus/`](../../archived/compose/prometheus/) |
| **Prowlarr** | `prowlarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **qBittorrent** | *(internal / gluetun)* | ForwardAuth | `qui_users` | [`compose/downloaderr/`](../downloaderr/) |
| **Radarr** | `radarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **SearXNG** | `search.205hlab.com` | ForwardAuth | `searxng_users` | [`compose/searxng/`](../searxng/) |
| **Seer** | `seer.205hlab.com` | ForwardAuth | `jellyfin-users` | [`compose/jelly/`](../jelly/) |
| **Sonarr** | `sonarr.205hlab.com` | ForwardAuth | `servarr_users` | [`compose/servarr/`](../servarr/) |
| **Speedtest Tracker**| `speedtest.205hlab.com` | ForwardAuth | `speedtest_users` | [`compose/network-mon/`](../network-mon/) |
| **Tracearr** | `tracearr.205hlab.com` | ForwardAuth | `jellyfin-users` | [`compose/tracearr/`](../tracearr/) |
| **Umami** | `umami.internal.205hlab.com` | ForwardAuth | `umami_admins` | [`compose/umami/`](../umami/) |
| **Uptime Kuma** | `uptime.205hlab.com` | ForwardAuth | `kuma_admins` | [`compose/uptime-kuma/`](../uptime-kuma/) |

---

## Standard Integration Methods

Authentik integration follows a strict two-tier hierarchy: **Method 1 (Native OIDC)** is preferred whenever supported by the upstream application; **Method 2 (Proxy Provider)** serves as the zero-trust fallback whenever native SSO is absent.

```
Is native OIDC/SSO supported by application?
       ├── YES ──► Method 1: Native OAuth2 / OpenID Connect (OIDC) [Preferred]
       └── NO  ──► Method 2: Traefik ForwardAuth / Proxy Provider  [Fallback]
```

### Method 1: Native OAuth2 / OpenID Connect (OIDC) — Preferred

Use this method whenever an upstream service provides native OAuth2 or OpenID Connect support (e.g., Mealie, Grafana, Paperless-ngx, Kavita, Jellyfin). This enables full in-app identity integration, automatic user provisioning, and role mapping via group claims.

1. **In Authentik Admin Interface**:
   * Navigate to **Applications** > **Applications** > **New Application**.
   * Set **Name** (e.g. `Mealie`), **Slug** (e.g. `mealie`), and group.
   * **Provider Type**: Select `OAuth2/OpenID Connect`.
   * **Client Type**: `Confidential`.
   * **Signing Key**: Select your default certificate/signing key.
   * **Redirect URIs**: Add the exact callback URL specified in the service's documentation.
   * **Advanced Settings**: Under **Selected Scopes**, ensure `openid`, `email`, `profile`, and `authentik default OAuth Mapping: Application Entitlements` are selected.
2. **Bind Access Policy**:
   * Under **Application** > **Policy / Group Bindings**, bind the corresponding group (e.g., `mealie_users` or `mealie_admins`).
3. **Configure the Service `.env`**:
   * Supply the `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, and OIDC discovery URL:  
     `https://authentik.205hlab.com/application/o/<slug>/.well-known/openid-configuration`

#### Detailed Reference: Vikunja OIDC Integration
To integrate **Vikunja** (`compose/vikunja/`) with Authentik:
1. **Create Application & Provider Pair**:
   - **Application Name:** `Vikunja` (Slug: `vikunja`, Group: `Household SaaS`)
   - **Launch URL:** `https://vikunja.205hlab.com/login?redirectToProvider=authentik` *(triggers automatic redirect to Authentik on login)*
   - **Provider Type:** `OAuth2/OpenID Connect`
   - **Client Type:** `Confidential`
   - **Signing Key:** Select your default certificate/signing key
   - **Redirect URIs**:
     - Web Login (`Strict` · `Authorization`): `https://vikunja.205hlab.com/auth/openid/authentik`
     - Desktop Client (`Regex` · `Authorization`): `^http://127\.0\.0\.1:[0-9]+/auth/openid/authentik$`
   - **Scopes:** `openid`, `email`, `profile` *(optionally add `groups` if syncing teams via the standard groups claim in Vikunja 2.8+)*
2. **Policy Bindings**:
   - Bind group `vikunja_users` under **Application** > **Policy / Group Bindings**.
3. **Provider Key Mapping**:
   - Because Vikunja matches the provider key against the redirect URI (`/auth/openid/<provider_key>`), declare the provider key in `config.yml` on the host under `${VIKUNJA_CONFIG_DIR}/config.yml` (e.g., `/srv/vikunja/config/config.yml` mounted at `/etc/vikunja:ro`):
     ```yaml
     auth:
       openid:
         providers:
           authentik: {}
     ```
   - Inject the credentials into Vikunja's environment (`.env` or Dockhand):
     ```env
     VIKUNJA_AUTH_OPENID_ENABLED=true
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_NAME="authentik Login"
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_AUTHURL=https://authentik.205hlab.com/application/o/vikunja/
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_LOGOUTURL=https://authentik.205hlab.com/application/o/vikunja/end-session/
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_CLIENTID=<Client ID from authentik>
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_CLIENTSECRET=<Client Secret from authentik>
     VIKUNJA_AUTH_OPENID_PROVIDERS_AUTHENTIK_SCOPE="openid email profile"
     VIKUNJA_AUTH_LOCAL_ENABLED=false
     ```
   - Setting `VIKUNJA_AUTH_LOCAL_ENABLED=false` disables local database authentication, mandating Authentik SSO.

---

### Method 2: Traefik ForwardAuth / Proxy Provider — Fallback

Use this method as a hardened fallback whenever an application does not natively support SSO/OIDC (e.g., Sonarr, Radarr, IT-Tools, Adminer, Speedtest Tracker), or for internal management interfaces requiring edge pre-authentication. Traefik intercepts incoming HTTP/S requests and verifies session validity with the Authentik Embedded Outpost before forwarding traffic upstream.

1. **In Authentik Admin Interface**:
   * Navigate to **Applications** > **Applications** > **New Application**.
   * **Provider Type**: Select `Proxy Provider`.
   * **Mode**: `Forward auth (single application)`.
   * **External Host**: `https://<service>.205hlab.com` (or `.internal.205hlab.com`).
2. **Assign to Outpost**:
   * Navigate to **Applications** > **Outposts**.
   * Edit the **authentik Embedded Outpost** and add the newly created application to **Selected Applications**.
3. **Configure Upstream Service**:
   * If the service supports external auth trust (like Sonarr, Radarr, Prowlarr), configure its internal authentication method to `External`.
   * In the service's `compose.yaml`, attach the Traefik router middleware:
     ```yaml
     - "traefik.http.routers.<service>_https.middlewares=authentik@docker"
     ```

---

## Deployment & Operations

> [!TIP]
> **Production GitOps CI/CD via Dockhand:**  
> In daily operations, this stack is deployed and maintained via **Dockhand** on the Ubuntu Server. Commits pushed to this repository are pulled automatically on a scheduled interval by Dockhand, triggering zero-downtime stack updates. (The auxiliary ASUS X540SA node running Home Assistant OS is connected via a **Hawser agent standard v0.2.52** for health observation and troubleshooting only).


1. **Initialize Secrets & Environment**:
   ```bash
   cd compose/authentik
   cp example.env .env
   chmod +x setup_secrets.sh && ./setup_secrets.sh
   nano .env
   ```

2. **Start the Stack**:
   ```bash
   docker compose up -d
   ```

---

## Security Best Practices

1. **Mandatory MFA**: All administrator accounts (`authentik Admins`) enforce TOTP / FIDO2 WebAuthn multi-factor authentication.
2. **Secret Generation**: The `AUTHENTIK_SECRET_KEY` and all database credentials are generated using high-entropy random bytes via `setup_secrets.sh`:
   ```bash
   openssl rand -base64 36
   ```
3. **Network Isolation**: The Authentik server container connects exclusively to `traefik_network`, `authentik_backend`, `postgres_network`, and `monitoring_network`. The database is not exposed to host ports.
4. **Token Expiry**: Default session tokens are configured with strict lifespans to limit replay exposure.
5. **Local-Only OpenTelemetry Tracing (Privacy Guardrails):** Authentik `2026.11.0` exports internal OTLP/HTTP traces (`http://alloy:4318` → [`compose/tempo`](../tempo/README.md)) over `monitoring_network` using `ParentBased` W3C `traceparent` propagation from Traefik (`1.0` head sample rate, tail-sampled by Alloy). Setting `otel_endpoint` automatically disables Sentry performance tracing (`SentryTracer(tracing=_otel_tracer is None)`), and external error reporting, startup analytics, and update checks are disabled by default (`AUTHENTIK_ERROR_REPORTING__ENABLED=false`, `AUTHENTIK_DISABLE_STARTUP_ANALYTICS=true`, `AUTHENTIK_DISABLE_UPDATE_CHECK=true`) alongside `AUTHENTIK_ERROR_REPORTING__SEND_PII=false`. *(Do **not** set `AUTHENTIK_ERROR_REPORTING__SENTRY_DSN=""`: `authentik_common`'s Rust `sentry-core` parser panics on an empty DSN URL at startup; block `authentik.error-reporting.a7k.io` in Technitium DNS if strict zero-egress exception blocking is desired.)*
