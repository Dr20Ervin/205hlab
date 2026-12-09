# Traefik v3 — Edge Reverse Proxy & Automated TLS Ingress

[![Traefik](https://img.shields.io/badge/Traefik-v3.8.0-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://traefik.io)
[![TLS](https://img.shields.io/badge/TLS-Let's%20Encrypt%20(DNS--01)-success?style=for-the-badge&logo=letsencrypt&logoColor=white)](https://letsencrypt.org/)
[![Cloudflare](https://img.shields.io/badge/DNS-Cloudflare%20API-F38020?style=for-the-badge&logo=cloudflare&logoColor=white)](https://www.cloudflare.com/)
[![Observability](https://img.shields.io/badge/Metrics-Prometheus%20Export-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)](https://prometheus.io)

> **Public Ingress Ports:** `80:80` (HTTP → HTTPS Redirect), `443:443` (HTTPS)
> **Management Dashboard:** `${MNGT_IP}:8080` *(Management VLAN only)*
> **Internal API Entrypoint:** `:8081` *(BasicAuth, `traefik_network` only — not published to host)*
> **Metrics Port:** `:9090` *(Internal monitoring_network)*
> **Health Probe:** `:8082` (`/ping`)
> **Category:** Core Ingress & Edge Security

Traefik v3 is the primary edge reverse proxy for the entire `205hlab` infrastructure. It handles all inbound HTTP/HTTPS traffic, terminates TLS with automated Let's Encrypt wildcard certificates via Cloudflare DNS-01 ACME challenges, chains security and ForwardAuth middlewares, routes internal and public subdomains dynamically from Docker labels, and exports live metrics and OpenTelemetry traces into the Grafana LGTM stack (`Alloy` → `Mimir`, `Loki`, and `Tempo`).

---

## 🏗️ Architecture & Ingress Flow

```
[ Client Traffic (WAN / LAN) ]
              │
              ▼
    [ Traefik Proxy (:80 / :443) ]
    • Global HTTP -> HTTPS Redirection
    • Cloudflare DNS-01 Automated TLS (acme.json)
    • Trusted Proxy CIDRs: ${TRAEFIK_TRUSTED_IPS}
    • Docker Socket Mount: /var/run/docker.sock:ro
              │
     ┌────────┴──────────────────────────┐
     │ 1. ForwardAuth Middleware Check   │ 2. Direct HTTPS Route
     ▼                                   ▼
[ Authentik SSO (:9000) ]       [ Native OIDC & Direct Apps ]
(Validates Session / Injects    (Jellyfin, Technitium, etc.)
 X-authentik-* Headers)
     │
     ▼
[ Upstream Backend Stacks ]
(Sonarr, Mealie, Paperless, Web Tools, etc.)
```

- **Zero Direct Exposure:** Docker services are hidden by default (`--providers.docker.exposedByDefault=false`). Containers must explicitly declare `traefik.enable=true` to receive traffic.
- **Dynamic Configuration:** Supports file-based dynamic routing from `${DYNAMIC_PATH}` (`/etc/traefik/dynamic`) with hot-reloading (`--providers.file.watch=true`).
- **Header-Alias Spoofing Protection:** Enables `--global.aliasHeadersStrategy=delete` to strip non-standard header aliases (such as underscore or dot variants) before requests reach `authentik@docker` ForwardAuth backends.
- **Internal API Entrypoint (`:8081`):** Serves `api@internal` exclusively on the internal `api` entrypoint (never published in `ports:`) behind `traefik_api_auth@docker` BasicAuth (`TRAEFIK_API_BASICAUTH`) for [`traefik-manager`](../traefik-manager/), keeping `--api.insecure=false`.
- **Security Hardening:** Launched with `security_opt: no-new-privileges:true` and read-only Docker socket binding (`/var/run/docker.sock:ro`).

---

## 🔐 TLS Automation via Cloudflare DNS-01 ACME

All SSL/TLS certificates are acquired and renewed automatically using Cloudflare DNS-01 challenges. **No inbound port 80 validation is required**, meaning the server never needs to open unauthenticated HTTP verification endpoints to the public internet:

```yaml
command:
  - "--certificatesresolvers.cloudflare.acme.email=${ACME_EMAIL}"
  - "--certificatesresolvers.cloudflare.acme.caServer=https://acme-v02.api.letsencrypt.org/directory"
  - "--certificatesresolvers.cloudflare.acme.storage=/var/traefik/certs/acme.json"
  - "--certificatesresolvers.cloudflare.acme.dnsChallenge.provider=cloudflare"
  - "--certificatesresolvers.cloudflare.acme.dnsChallenge.resolvers=1.1.1.1:53,8.8.8.8:53"
```

### Trusted Proxy Headers
Traefik trusts forwarded headers strictly from verified Cloudflare IP blocks and private homelab subnets (`${TRAEFIK_TRUSTED_IPS}`). Real client IP addresses are preserved and passed down to Authentik, logging daemons, and fail2ban filters.

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `TZ` | Container timezone | `UTC` |
| `MNGT_IP` | Management VLAN interface IP | `MNGT_VLAN` |
| `ACME_EMAIL` | Let's Encrypt registration email | `admin@205hlab.com` |
| `CF_DNS_API_TOKEN` | Cloudflare API token (`Zone:DNS:Edit`) | *(secret Cloudflare token)* |
| `DYNAMIC_PATH` | Host path for dynamic file configs | `/srv/traefik/dynamic` |
| `TRAEFIK_LOGS_DIR` | Host path for JSON access logs | `/srv/logs/traefik` |
| `TRAEFIK_TRUSTED_IPS`| Cloudflare CIDRs + LAN subnets | `173.245.48.0/20,10.0.0.0/8...` |
| `TRAEFIK_API_INSECURE`| Enable insecure dashboard (leave false) | `false` |
| `TRAEFIK_API_BASICAUTH` | BasicAuth credential pair (`<user>:<bcrypt-hash>`) for internal `:8081` API | *(generated via `traefik-manager/setup_secrets.sh`)* |
| `CROWDSEC_ENABLED` | Enable/disable `crowdsec@docker` entrypoint middleware (kill switch) | `true` |
| `CROWDSEC_BOUNCER_API_KEY` | Bouncer API key registered in CrowdSec as `TRAEFIK` | *(generated via `crowdsec/setup_secrets.sh`)* |

---

## 🚀 Deployment & Operations

> [!TIP]
> **Production GitOps CI/CD via Dockhand:**  
> In daily operations, this stack is deployed and maintained via **Dockhand** on the Ubuntu Server. Commits pushed to this repository are pulled automatically on a scheduled interval by Dockhand, triggering zero-downtime stack updates. (The auxiliary ASUS X540SA node running Home Assistant OS is connected via a **Hawser agent standard v0.2.52** for health observation and troubleshooting only).


1. **Initialize Secrets & Environment**:
   ```bash
   cd compose/traefik
   cp example.env .env
   nano .env # Set ACME_EMAIL, CF_DNS_API_TOKEN, MNGT_IP, and TRAEFIK_TRUSTED_IPS
   ```

2. **Verify Network Exists**:
   ```bash
   docker network create traefik_network
   docker network create monitoring_network
   ```

3. **Start Traefik**:
   ```bash
   docker compose up -d
   ```

4. **Verify TLS Generation**:
   Inspect container logs to confirm ACME certificate acquisition:
   ```bash
   docker logs -f traefik
   ```

---

## 💾 Backup & Data Persistence

- **Certificate Storage:** SSL certificates and private keys are saved in named volume `traefik_certs` (`/var/traefik/certs/acme.json`).
- **Permissions:** `acme.json` strictly enforces file permissions `600`.

---

## 📊 Server-Side Analytics Middleware (`traefik-umami-feeder`)

Traefik loads [`github.com/astappiev/traefik-umami-feeder`](https://github.com/astappiev/traefik-umami-feeder) (`v1.5.0`) via static `--experimental.plugins.umami-feeder.*` flags in [`compose.yaml`](compose.yaml) so non-portfolio services can stream server-side pageviews to the internal Umami collector (`http://umami:3000`) without altering upstream HTML or CSP policies. See [`../umami/README.md`](../umami/README.md) for the full hybrid telemetry topology.

1. **Provision the Host Dynamic File First:**  
   Copy [`dynamic/umami.example.yml`](dynamic/umami.example.yml) to `${DYNAMIC_PATH}/umami.yml` on the Ubuntu Server and populate the `websites:` hostname-to-UUID map after creating each site in Umami.
   > [!IMPORTANT]
   > Ensure `${DYNAMIC_PATH}/umami.yml` exists on the host **before** attaching `umami-feeder@file` to any router label; otherwise Traefik marks that router invalid until the file middleware is defined.
2. **Middleware Chaining Rules:**
   - **Public apps (non-portfolio):** `traefik.http.routers.<service>_https.middlewares=umami-feeder@file` (e.g., `uptime_kuma_status_https` on `uptime.205hlab.com`).
   - **Authentik-protected apps:** Chain Authentik **first** (`authentik@docker,umami-feeder@file`) so unauthenticated probes bounced by SSO are never recorded.
   - **Exclusions (never attach):** Do not attach `umami-feeder@file` to `me.205hlab.com` (uses client-side `pulse.js` — avoids double-counting), `analytics.205hlab.com`, `umami.internal.205hlab.com`, or `authentik.205hlab.com`.

---

## 🛡️ CrowdSec Bouncer Plugin (`crowdsec-bouncer`)

Traefik loads [`github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin`](https://github.com/maxlerebourg/crowdsec-bouncer-traefik-plugin) (`v1.8.2`) and attaches `crowdsec@docker` globally to the `websecure` entrypoint (`--entrypoints.websecure.http.middlewares=crowdsec@docker`) in [`compose.yaml`](compose.yaml):

- **Stream Mode (`60s` sync):** Caches active CrowdSec bans locally in RAM against `http://crowdsec:8080` (`crowdsec_network` / `traefik_network`) for zero per-request LAPI latency and fail-open resilience during CrowdSec restarts.
- **Real Client IP Extraction:** Trusts `CF-Connecting-IP` exclusively from Cloudflare's IPv4 CIDR ranges (`forwardedHeadersTrustedIPs[0..14]`), ensuring Cloudflare edge IPs are never evaluated as attacker IPs.
- **LAN Bypass (`clientTrustedIPs`):** Bypasses private LAN ranges (`clientTrustedIPs[0..2]`: `127.0.0.0/8`, `10.0.0.0/8`, `192.168.0.0/16`) so household devices and `*.internal.205hlab.com` traffic are never blocked. Indexed Docker labels are used so Traefik unmarshals `[]string` plugin fields cleanly without including Docker bridge ranges (`172.16.0.0/12`).
- **Instant Kill Switch:** Set `CROWDSEC_ENABLED=false` in Dockhand and redeploy `traefik` to bypass CrowdSec enforcement immediately without altering routers. See [`../crowdsec/README.md`](../crowdsec/README.md) for full deployment steps.

---

## 🩺 Healthcheck, Access Logging & Monitoring

- **Ping Healthcheck:** Evaluated every 30s via `wget --spider -q http://127.0.0.1:8082/ping`.
- **Metrics & OTLP Tracing (`LGTM`):** Live request throughput, HTTP response codes (2xx, 4xx, 5xx), and backend latencies are exported on `:9090` (scraped by Alloy → Mimir and graphed in [`Traefik — Edge Ingress`](../../grafana-dashboards/core/traefik-ingress.json)), while OTLP gRPC spans (`--tracing.sampleRate=1.0`) ship to `alloy:4317` for tail-sampling into [`compose/tempo`](../tempo/README.md) and inject `"TraceId"` / `"trace_id"` into JSON access logs for Grafana **Loki ↔ Tempo** correlation.

### JSON Access Logging & SSD-Friendly Log Rotation

Traefik writes structured JSON access logs to `/var/traefik/logs/access.log` (bind-mounted from `${TRAEFIK_LOGS_DIR}`) with `--accesslog.bufferingSize=100` to batch disk writes and reduce SSD wear, consumed read-only by [`traefik-manager`](../traefik-manager/).

Because Traefik v3 does not support native `maxSize` rotation on `accessLog`, install `/etc/logrotate.d/traefik-access` on the Ubuntu Server to keep retention short and bounded:

```text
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
```
