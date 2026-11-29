# ADR-008: Self-Host Hardened Static Portfolio (`whoami`) on Public Traefik Ingress (`me.205hlab.com`)

| Field | Value |
| :--- | :--- |
| **Status** | `Accepted` |
| **Date** | `2026-11` |
| **Deciders** | Vajda Ervin-Oliver |
| **Domain** | Edge Ingress & Security |
| **Related Stacks & Docs** | [`compose/whoami/`](../../compose/whoami/), [`compose/traefik/`](../../compose/traefik/), [`compose/authentik/`](../../compose/authentik/), [`compose/umami/`](../../compose/umami/), [`ADR-002`](ADR-002-authentik-unified-iam.md), [`ADR-004`](ADR-004-dockhand-gitops-continuous-deployment.md) |

---

## Context and Problem Statement

In [ADR-002](ADR-002-authentik-unified-iam.md), `205hlab` established a strict zero-trust perimeter requiring **Authentik** authentication (native OIDC or Traefik `ForwardAuth`) on every WAN-exposed `*.205hlab.com` endpoint. That immutable baseline intentionally protects private household applications and administrative dashboards from anonymous internet traffic.

However, the personal engineering portfolio ([`Dr20Ervin/whoami`](https://github.com/Dr20Ervin/whoami), served at `https://me.205hlab.com`) is designed for public access by recruiters, peers, and visitors without credentials. Deploying a public-facing service directly on the primary `205hlab` host introduces specific architectural tensions:

1. **Bounded Exception to ADR-002:** A public portfolio cannot sit behind `authentik@docker`, yet it must not weaken the authentication boundary around any private `*.205hlab.com` stack.
2. **Blast-Radius Containment:** Because the route accepts unauthenticated WAN requests, a compromise or resource spike must not allow lateral movement into `postgres_network`, `monitoring_network`, `servarr_backend`, or host filesystems.
3. **Header, Caching & Analytics Sovereignty:** `whoami` ships with **0 B of application JavaScript**, strict CSP (`default-src 'none'; script-src https://analytics.205hlab.com; connect-src https://analytics.205hlab.com`), and `security-headers.conf` that explicitly defers HSTS to Traefik (`websecure`). In `v0.9.0`, `whoami` integrates cookieless client-side telemetry against the stealth collector at `https://analytics.205hlab.com/pulse.js` via runtime `UMAMI_WEBSITE_ID` env injection rather than `umami-feeder@file`.

## Decision Drivers

- **Full HTTP & Security Header Sovereignty:** Retain complete control over Nginx hardening, strict CSP (`default-src 'none'`), `Host` allowlisting (`444`), pre-compressed `gzip_static`, immutable asset caching, and Traefik-owned HSTS.
- **Zero Backend / Database Blast Radius:** Isolate the public portfolio onto a stateless, non-root, read-only container with zero databases, zero secrets (beyond the public `UMAMI_WEBSITE_ID` UUID injected into `/tmp`), zero host ports, and connectivity restricted to `traefik_network`.
- **Minimal Host Resource Budget:** Fit cleanly inside the 32 GB Fujitsu ESPRIMO P710 host (`0.50` CPU / `64M` RAM / `64` PIDs limit).
- **Uniform GitOps Lifecycle:** Build and scan the OCI image in `Dr20Ervin/whoami` CI (Trivy + read-only smoke tests) and deploy it via `205hlab`'s Dockhand GitOps pipeline ([ADR-004](ADR-004-dockhand-gitops-continuous-deployment.md)).
- **Clean Client-Side Analytics (Option B):** Integrate cookieless Umami tracking (`https://analytics.205hlab.com/pulse.js`) via runtime `UMAMI_WEBSITE_ID` injection with strict `CORS`/`CORP` headers on `compose/umami/`, while keeping `umami-feeder@file` detached so hits are never double-counted.

## Considered Options

1. **Option 1 (Chosen):** Self-host a hardened, rootless, read-only `nginx-unprivileged` container (`ghcr.io/dr20ervin/whoami`) in `compose/whoami/` behind Cloudflare Proxy/WAF, OpenWrt CIDR allowlisting, and Traefik v3 (`whoami_hsts@docker`, `whoami_ratelimit@docker`, no `authentik@docker`, no `umami-feeder@file`)
2. **Option 2:** Host `me.205hlab.com` on external managed static hosting (Cloudflare Pages / GitHub Pages)
3. **Option 3:** Serve static HTML/CSS from a shared multi-purpose Nginx container or host bind-mount

### Options Analysis

#### Option 1 — Self-Hosted Hardened Container (`compose/whoami/`)
- **Pros:**
  - **Complete Edge & Header Control:** Enforces exact `nginx/default.conf` rules (`444` unknown `Host` catch-all, `405` on non-`GET`/`HEAD`, `default-src 'none'` CSP, JSON access logs to `stdout`, `/healthz`, RFC 9116 `security.txt`) paired with Traefik HSTS and `CF-Connecting-IP` rate limiting.
  - **Defense-in-Depth Sandbox:** Runs as UID/GID `101:101` with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, a single `16m` `noexec,nosuid,nodev` `/tmp` `tmpfs`, `64M` memory cap, and zero host ports.
  - **Architectural Cohesion:** Deploys through the same Dockhand GitOps workflow ([ADR-004](ADR-004-dockhand-gitops-continuous-deployment.md)), Cloudflare/OpenWrt perimeter, and dual-instance Uptime Kuma monitoring ([ADR-006](ADR-006-dual-instance-uptime-kuma-monitoring.md)) as the rest of `205hlab`.
- **Cons:**
  - Availability of `me.205hlab.com` depends on residential power, WAN uptime, and primary Ubuntu host maintenance windows.
  - Exposes one public HTTP route on Traefik without Authentik SSO.

#### Option 2 — External Managed Static Hosting (Cloudflare Pages / GitHub Pages)
- **Pros:**
  - Offloads residential uptime risk and bandwidth to a global edge network with zero local CPU/RAM cost.
- **Cons:**
  - Loses Nginx-level hardening (`444` Host drop, custom `405`, `gzip_static` control, JSON container logs) and places a core engineering portfolio artifact outside the self-hosted `205hlab` architecture it showcases.
  - Requires separate deployment credentials/pipelines instead of unifying under GHCR + Dockhand GitOps.

#### Option 3 — Shared Multi-Purpose Nginx Container or Host Bind-Mount
- **Pros:**
  - Avoids adding a dedicated Compose stack directory.
- **Cons:**
  - Violates single-responsibility isolation by mixing public unauthenticated static hosting with other workloads or host paths.
  - Complicates read-only rootfs guarantees, asset content-hashing (`styles.css?v=<sha8>`), and independent rollbacks.

## Decision Outcome

**Chosen Option:** **Option 1 — Self-Hosted Hardened `whoami` Container (`compose/whoami/`)**

In accordance with [ADR-002](ADR-002-authentik-unified-iam.md)'s governance model, `me.205hlab.com` is recorded as an explicit, bounded public exception alongside `uptime.205hlab.com/status/public` ([ADR-006](ADR-006-dual-instance-uptime-kuma-monitoring.md)) and `analytics.205hlab.com`:

1. **Container & Network Isolation (`compose/whoami/compose.yaml`):**
   - Deploys `ghcr.io/dr20ervin/whoami:latest` (tracking `:latest` initially with manual semver pinning planned for later releases) as `user: "101:101"`, `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `/tmp` `tmpfs` (`16m`), and `64M` / `0.50` CPU / `64` PIDs cgroup limits, injecting `UMAMI_WEBSITE_ID`, `UMAMI_DOMAINS`, and `UMAMI_SCRIPT_SRC` at container startup.
   - Attached exclusively to `traefik_network` with zero host-bound ports and zero access to `postgres_network`, `monitoring_network`, or `servarr_backend`.
2. **Traefik Public Ingress & Edge Middlewares:**
   - Routes ``Host(`me.${FQDN:?FQDN Not defined}`)`` on `web` and `websecure` (Cloudflare DNS-01 ACME TLS).
   - Attaches `whoami_hsts@docker` (`stsSeconds=31536000`, `forceSTSHeader=true`) so Traefik owns HSTS on `websecure` as expected by `whoami`'s `security-headers.conf`.
   - Attaches `whoami_ratelimit@docker` (`average=50`, `burst=100`, keyed by `CF-Connecting-IP`).
   - Intentionally omits `authentik@docker` (public portfolio) and `umami-feeder@file` (uses Option B client-side `https://analytics.205hlab.com/pulse.js` instead, avoiding double-counting).
3. **Stealth Collector CORS & CORP (`compose/umami/compose.yaml`):**
   - `umami_collector_https` chains `umami_collector_headers@docker` to set `Cross-Origin-Resource-Policy: cross-origin`, `Vary: Origin`, and strict `Access-Control-Allow-Origin: https://me.${FQDN}` (`GET,POST,OPTIONS`, allowing `Content-Type,X-Umami-Cache`) while keeping `analytics.${FQDN}` path-restricted to `/pulse.js` and `/api/collect`.

## Consequences

### Positive Consequences
- **Minimal Public Attack Surface:** Static-only `nginx-unprivileged` container with zero application JS, zero writable rootfs, zero database connections, and zero host ports.
- **Consistent Edge & GitOps Operations:** Fully integrated into `205hlab` Compose CI validation, Dockhand GitOps, FreshRSS release tracking, and `whoami`'s automated `sync_205hlab_docs.py` / `sync_205hlab_services.py` pipelines.
- **Scoped Cookieless Telemetry (Option B):** Client-side telemetry (`https://analytics.205hlab.com/pulse.js`) operates under strict CSP (`script-src` / `connect-src` scoped solely to `https://analytics.205hlab.com`) and strict `Access-Control-Allow-Origin: https://me.205hlab.com` without `umami-feeder@file` double-counting.

### Negative Consequences & Mitigations
- **Trade-off (Public Unauthenticated WAN Route):** `me.205hlab.com` accepts anonymous traffic directly to `whoami:8080`.  
  *Mitigation:* Traffic passes through Cloudflare WAF/Proxy, OpenWrt's Cloudflare CIDR allowlist, Traefik rate limiting (`whoami_ratelimit@docker`), Nginx's `Host` catch-all (`444`) and `GET`/`HEAD` cap (`405`), inside a `64M` read-only `101:101` container isolated on `traefik_network`.
- **Trade-off (Residential Host Availability):** Primary server reboots or WAN outages affect origin reachability.  
  *Mitigation:* Cloudflare edge caching covers static assets, NUT/UPS orchestrates graceful shutdowns ([ADR-005](ADR-005-decouple-smart-home-haos-appliance.md)), and dual-instance Uptime Kuma ([ADR-006](ADR-006-dual-instance-uptime-kuma-monitoring.md)) alerts immediately on downtime.
- **Trade-off (Initial `:latest` Image Tag):** Tracking `:latest` during initial rollout risks unreviewed pulls on container recreation.  
  *Mitigation:* `Dr20Ervin/whoami` CI runs Trivy (`CRITICAL`/`HIGH` fail) and `--read-only` smoke tests before pushing to GHCR, FreshRSS monitors `Dr20Ervin/whoami` releases, and the tag will be pinned manually to semver releases (`vX.Y.Z`) once stabilized.

## Compliance & Verification (Fitness Functions)

- **Compose Validation:** `compose/whoami/compose.yaml` validates cleanly in `.github/workflows/validate-compose.yml` (`docker compose config --quiet`).
- **Runtime Hardening:** `compose/whoami/compose.yaml` enforces `user: "101:101"`, `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, `limits.memory: 64M`, `limits.cpus: "0.50"`, `limits.pids: 64`, and attaches solely to `traefik_network`.
- **Edge Policy Enforcement:** `whoami_https` attaches `whoami_hsts@docker` and `whoami_ratelimit@docker` while omitting `authentik@docker` and `umami-feeder@file`.
- **Sync Script Compatibility:** `docs/adr/README.md` and `compose/whoami/` parse cleanly with `whoami`'s `sync_205hlab_docs.py` and `sync_205hlab_services.py`.
