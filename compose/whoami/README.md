# whoami — Hardened Personal Engineering Portfolio (`me.205hlab.com`)

[![whoami](https://img.shields.io/badge/whoami-GHCR-24292F?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Dr20Ervin/whoami)
[![Nginx Unprivileged](https://img.shields.io/badge/Nginx%20Unprivileged-8080-009639?style=for-the-badge&logo=nginx&logoColor=white)](https://hub.docker.com/r/nginx/nginx-unprivileged)
[![Read-Only Rootfs](https://img.shields.io/badge/Security-Read--Only%20101%3A101-success?style=for-the-badge)](https://docs.docker.com/engine/security/)
[![Traefik v3](https://img.shields.io/badge/Traefik%20v3-HSTS%20%26%20RateLimit-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://traefik.io)
[![Public Ingress](https://img.shields.io/badge/Access-Public%20(ADR--008)-238636?style=for-the-badge)](../../docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md)

> **Public Ingress URL:** `https://me.205hlab.com`  
> **Auth Policy:** Public / Unauthenticated *(Deliberate bounded exception governed by [ADR-008](../../docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md))*  
> **Analytics:** Cookieless self-hosted Umami via `https://analytics.205hlab.com/pulse.js` *(Runtime-injected via `UMAMI_WEBSITE_ID` in `whoami v0.9.0+`; `umami-feeder@file` intentionally excluded)*  
> **Category:** Personal Portfolio & Static Web  
> **Related Docs:** [**ADR-002**](../../docs/adr/ADR-002-authentik-unified-iam.md), [**ADR-003**](../../docs/adr/ADR-003-split-horizon-technitium-dns.md), [**ADR-004**](../../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md), [**ADR-008**](../../docs/adr/ADR-008-self-hosted-public-portfolio-whoami.md), [**Traefik Runbook**](../traefik/README.md), and [**Umami Runbook**](../umami/README.md)

This stack deploys [`Dr20Ervin/whoami`](https://github.com/Dr20Ervin/whoami) (`ghcr.io/dr20ervin/whoami:latest`), the zero-application-JavaScript personal engineering portfolio served at `https://me.205hlab.com`. It runs as a completely stateless, non-root (`101:101`), read-only `nginx-unprivileged` container attached strictly to `traefik_network` with zero host-published ports and zero backend/database access, injecting only the self-hosted `https://analytics.205hlab.com/pulse.js` Umami tracker tag at container startup (`v0.9.0+`).

---

## 🏗️ Architecture & Defense-in-Depth Flow

```text
[ Public / LAN Client ]
          │ HTTPS
          ▼
[ Cloudflare Edge Proxy / WAF ]
          │ 443 (Origin Allowlist)
          ▼
[ OpenWrt Firewall: Cloudflare CIDRs & LAN Only ]
          │
          ▼
[ Traefik v3 (:443) ]
  • DNS-01 ACME Wildcard TLS (cloudflare)
  • HSTS Middleware (whoami_hsts@docker · max-age=31536000)
  • Rate Limit (whoami_ratelimit@docker · 50 req/s, 100 burst via CF-Connecting-IP)
  • Public Route: No authentik@docker · No umami-feeder@file
          │ traefik_network (:8080)
          ▼
[ whoami Container (nginx-unprivileged) ]
  • UID/GID 101:101 · read_only: true · cap_drop: ALL
  • Single tmpfs (/tmp, 16M, noexec,nosuid,nodev)
  • Strict Host allowlist (444 drop) · GET/HEAD only (405)
  • CSP: default-src 'none'; script-src/connect-src https://analytics.205hlab.com
  • Pre-compressed gzip_static · Runtime UMAMI_WEBSITE_ID injection
```

---

## 🛡️ Container, Nginx & Traefik Hardening

| Layer | Enforcement |
| :--- | :--- |
| **Container Sandbox** | `user: "101:101"`, `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, single `16m` `/tmp` `tmpfs` (`noexec,nosuid,nodev`), `SIGQUIT` graceful shutdown, and cgroup caps (`0.50` CPU, `64M` RAM, `64` PIDs). |
| **Network Microsegmentation** | Attached solely to `traefik_network` with **no `ports:`** published on the Ubuntu host and no access to `postgres_network`, `monitoring_network`, or `servarr_backend`. |
| **Nginx Request & Header Hardening** | `server_tokens off`, unknown `Host` catch-all returning `444`, `GET`/`HEAD` method restriction (`405` with `Allow: GET, HEAD`), strict `default-src 'none'; script-src https://analytics.205hlab.com; connect-src https://analytics.205hlab.com` CSP, and `gzip_static on` over pre-compressed assets. |
| **Traefik Edge Middlewares** | `whoami_hsts@docker` owns `Strict-Transport-Security` (`stsSeconds=31536000`, `forceSTSHeader=true`) on `websecure` (since the container's `security-headers.conf` defers HSTS to Traefik), while `whoami_ratelimit@docker` caps bursty requests per `CF-Connecting-IP`. |
| **Stealth Umami Analytics (Option B)** | Client-side cookieless telemetry loads `https://analytics.205hlab.com/pulse.js` via runtime `UMAMI_WEBSITE_ID` injection into `/tmp` (`v0.9.0+`), paired with `umami_collector_headers@docker` CORS/CORP headers on [`compose/umami/`](../umami/compose.yaml). Neither `authentik@docker` nor `umami-feeder@file` is attached (preventing double-counting). |

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain name (``Host(`me.${FQDN}`)``) | `205hlab.com` |
| `TZ` | Container timezone for Nginx JSON access logs | `UTC` |
| `UMAMI_WEBSITE_ID` | Website UUID from Umami (`https://umami.internal.205hlab.com`) injected at startup | *(Required secret in Dockhand vault)* |
| `UMAMI_DOMAINS` | Allowed `data-domains` attribute for the Umami tracker | `me.${FQDN}` |
| `UMAMI_SCRIPT_SRC` | Stealth Umami tracker script URL | `https://analytics.${FQDN}/pulse.js` |

*(This stack is completely stateless with zero persistent volumes; only `UMAMI_WEBSITE_ID` is stored in Dockhand's encrypted vault.)*

---

## 🚀 Deployment & Operations

> [!TIP]
> **Production GitOps CI/CD via Dockhand:**  
> In daily operations, this stack is deployed and maintained via **Dockhand** on the Ubuntu Server ([ADR-004](../../docs/adr/ADR-004-dockhand-gitops-continuous-deployment.md)). Register `compose/whoami/compose.yaml` in Dockhand with `FQDN=205hlab.com`, `TZ=UTC`, and the `UMAMI_WEBSITE_ID` UUID stored in Dockhand's encrypted vault.
>
> Currently, `compose.yaml` tracks `ghcr.io/dr20ervin/whoami:latest` for rapid initial rollout; later releases can be pinned manually to immutable semver tags (e.g., `v0.9.0`) once desired.

### 1. DNS, Umami & Cloudflare Prerequisites
- **Umami (`https://umami.internal.205hlab.com`):** Add website `whoami` (`me.205hlab.com`) and store its Website UUID as `UMAMI_WEBSITE_ID` in Dockhand's vault.
- **Cloudflare (Public WAN & Cache Rules):** Create proxied `A` / `CNAME` records for `me.205hlab.com` and `analytics.205hlab.com`. Configure Cloudflare Cache Rules so `https://analytics.205hlab.com/pulse.js` is edge-cached (e.g., 1 day TTL) while `https://analytics.205hlab.com/api/collect` is set to **Bypass cache**.
- **Technitium DNS (Split-Horizon LAN):** Add authoritative records for `me.205hlab.com` and `analytics.205hlab.com` resolving to Traefik's LAN IP so internal clients stay local ([ADR-003](../../docs/adr/ADR-003-split-horizon-technitium-dns.md)).

### 2. Manual CLI Bootstrap (Fallback)
```bash
cd compose/whoami
cp example.env .env
nano .env # Confirm FQDN=205hlab.com, TZ, and UMAMI_WEBSITE_ID
docker compose up -d
```

---

## 💾 Backup & Data Persistence

- **Zero Persistent State:** The container mounts no volumes and stores no user data or databases. All site assets, Nginx hardening configs, and build scripts are versioned in [`Dr20Ervin/whoami`](https://github.com/Dr20Ervin/whoami).
- **Disaster Recovery:** Re-pulling `ghcr.io/dr20ervin/whoami:latest` and running `docker compose up -d` restores full service immediately.

---

## 🩺 Healthcheck & Verification

- **Container Probe:** Evaluated every 30s via `wget -q -O /dev/null http://127.0.0.1:8080/healthz` (`200 OK`, `Cache-Control: no-store`).
- **Uptime Kuma Monitoring Note:** Nginx's `default.conf` enables a `default_server` catch-all that silently drops any request (`444`) whose `Host` header is not `me.205hlab.com`, `localhost`, or `127.0.0.1`. Because of this:
  - **Recommended:** Monitor `https://me.205hlab.com/healthz` via HTTP(S) blackbox check (and/or `whoami` Docker container healthcheck mode in Uptime Kuma).
  - **If probing internally over Docker DNS (`http://whoami:8080/healthz`):** You **must** pass an explicit `Host: me.205hlab.com` request header, otherwise Nginx will drop the connection with `444`.
- **Live Edge Verification:**
  ```bash
  # Expect 200 OK with HSTS + CSP headers and gzip content encoding
  curl -I -H 'Accept-Encoding: gzip' https://me.205hlab.com/

  # Expect injected stealth Umami tracker script
  curl -sS https://me.205hlab.com/ | grep 'pulse.js'

  # Expect 200 OK with Cross-Origin-Resource-Policy: cross-origin on collector, 404 on /login
  curl -I https://analytics.205hlab.com/pulse.js
  curl -I https://analytics.205hlab.com/login

  # Expect 200 OK with Cache-Control: no-store
  curl -i https://me.205hlab.com/healthz

  # Expect 405 Method Not Allowed (Allow: GET, HEAD)
  curl -i -X POST https://me.205hlab.com/
  ```
