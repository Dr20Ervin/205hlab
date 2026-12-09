# PeaNUT — Real-Time Network UPS Tools (NUT) Dashboard

[![PeaNUT](https://img.shields.io/badge/PeaNUT-latest-D97706?style=for-the-badge)](https://github.com/Brandawg93/PeaNUT)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20ForwardAuth-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](https://goauthentik.io)
[![Access](https://img.shields.io/badge/Access-LAN%20Only%20(*.internal)-2ea44f?style=for-the-badge)](../../docs/adr/ADR-003-split-horizon-technitium-dns.md)

> **Internal Ingress URL (LAN Only):** `https://nut.internal.205hlab.com`  
> **Container Image:** `docker.io/brandawg93/peanut:latest` *(rolling automatic release)*  
> **Category:** Observability & Power Telemetry  
> **Related Architecture:** [**ADR-002**](../../docs/adr/ADR-002-authentik-unified-iam.md) (Authentik ForwardAuth) · [**ADR-003**](../../docs/adr/ADR-003-split-horizon-technitium-dns.md) (Split-Horizon DNS) · [**ADR-005**](../../docs/adr/ADR-005-decouple-smart-home-haos-appliance.md) (Decoupled HAOS NUT Server) · [**Power Outage Runbook**](../../docs/runbooks/power-outage-and-storage-health.md)

**PeaNUT** is a lightweight, real-time web interface for **Network UPS Tools (NUT)** deployed on the internal `*.internal.205hlab.com` zone. It connects directly to the NUT `upsd` daemon running on the decoupled **ASUS X540SA (HAOS)** appliance (`apc-950va`, APC Back-UPS XS 950U) for live raw variable inspection and instant commands (quick battery tests, beeper control), feeding [`PeaNUT — NUT UPS Telemetry`](../../grafana-dashboards/hardware/peanut-nut-ups.json) alongside the HAOS-sourced [`APC UPS — Power & Battery`](../../grafana-dashboards/hardware/apc-ups-power.json) dashboard.

---

## 🏗️ Architecture & Security Model

```mermaid
flowchart TD
    LAN["LAN Operator Browser"] --> Traefik["Traefik v3\nnut.internal.205hlab.com\n(DNS-01 ACME TLS)"]

    Traefik <-->|"Method 2: ForwardAuth\nauthentik@docker"| Authentik["Authentik Embedded Outpost\n• Proxy Provider (peanut)\n• Group RBAC (grafana_admins)"]
    Traefik -->|"Authenticated HTTPS"| PeaNUT["PeaNUT (latest)\nPort 8080 · 0.5 CPU / 512M RAM"]
    PeaNUT -->|"TCP :3493 (upsd)"| HAOS["ASUS X540SA (HAOS Appliance)\nNUT Server (apc-950va)\nAPC Back-UPS XS 950U (USB HID)"]
    PeaNUT -->|"Local Volume"| Vol["peanut-config (/config)\nsettings.yml"]
    Prom["Prometheus v3\n(monitoring_network)"] -->|"Scrape /api/v1/metrics"| PeaNUT
```

- **Direct Raw Telemetry:** Reads directly from `upsd` on port `3493`, bypassing Home Assistant entity polling/caching so raw `upsc` variables, input voltage, load, and battery state are always visible in real time.
- **LAN-Only Exposure:** `nut.internal.205hlab.com` exists exclusively in Technitium DNS's local `internal.205hlab.com` zone (replicated to `technitium-aux` on HAOS) and is never published in Cloudflare DNS.
- **Method 2 — Authentik ForwardAuth:** Because PeaNUT exposes UPS instant commands (`instcmds`), Traefik intercepts every request with `authentik@docker` before traffic reaches the container. No separate in-app web login is required.

---

## 🔐 Authentik ForwardAuth Configuration (Method 2)

Configure the Proxy Provider on `https://authentik.205hlab.com`:

1. **Create Proxy Provider & Application:**
   - Navigate to **Applications → Applications → New Application**:
     - **Name:** `PeaNUT` · **Slug:** `peanut` · **Group:** `Observability`
     - **Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/peanut.svg`
     - **Provider Type:** `Proxy Provider`
     - **Mode:** `Forward auth (single application)`
     - **External Host:** `https://nut.internal.205hlab.com`
   - **Policy / Group Bindings:** Bind to `grafana_admins` (or a dedicated admin group).
2. **Attach to Embedded Outpost:**
   - Navigate to **Applications → Outposts**, edit **`authentik Embedded Outpost`**, and add **`PeaNUT`** to **Selected Applications**.

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain name | `205hlab.com` |
| `TZ` | Container timezone | `UTC` |
| `NUT_HOST` | IP or hostname of the HAOS NUT server (`upsd`) | *(Required — Dockhand vault)* |
| `NUT_PORT` | NUT server TCP port | `3493` |
| `NUT_USERNAME` | NUT user with `instcmds` permissions *(Dockhand vault)* | *(Optional for read-only; required for test buttons)* |
| `NUT_PASSWORD` | NUT user password *(Dockhand vault)* | *(Optional for read-only; required for test buttons)* |
| `PEANUT_AUTH_DISABLED` | Disable built-in Basic Auth (Traefik/Authentik handles edge auth; enables internal Prometheus `/api/v1/metrics` scraping) | `true` |
| `PEANUT_DEBUG` | Enable verbose debug logging | `false` |

> [!TIP]
> **Enabling Quick Test Buttons (`instcmds`):**
> On the Home Assistant OS NUT add-on, ensure the account configured in `NUT_USERNAME` / `NUT_PASSWORD` has `instcmds: [all]` (or specific commands such as `test.battery.start.quick` and `beeper.toggle`) so PeaNUT can execute battery tests and commands directly from the UI.

---

## 🚀 First-Time Deployment & Verification

1. **Technitium DNS (`technitium.internal.205hlab.com`):** Add an `A` (or `CNAME`) record for `nut.internal.205hlab.com` in the local `internal.205hlab.com` zone.
2. **Authentik:** Create the `PeaNUT` ForwardAuth Proxy Provider and attach it to the Embedded Outpost (above).
3. **Deploy via Dockhand:** Add the `compose/peanut/compose.yaml` stack, inject `NUT_HOST`, `NUT_USERNAME`, and `NUT_PASSWORD` via Dockhand's encrypted vault, and deploy.
4. **Verify:** Open `https://nut.internal.205hlab.com`, authenticate via Authentik, and confirm live `apc-950va` telemetry and instant command controls load cleanly.
