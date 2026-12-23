# Grafana — Metrics Visualization & Observability Platform

[![Grafana](https://img.shields.io/badge/Grafana-13.4.0-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com)
[![CI: Validate Alerts](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-alerts.yml/badge.svg)](https://github.com/Dr20Ervin/205hlab/actions/workflows/validate-alerts.yml)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20OIDC-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](https://goauthentik.io)
[![Telemetry](https://img.shields.io/badge/Metrics-Grafana%20Mimir-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../mimir/README.md)
[![Logs](https://img.shields.io/badge/Logs-Loki-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../loki/README.md)
[![Traces](https://img.shields.io/badge/Traces-Tempo-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../tempo/README.md)
[![Reverse Proxy](https://img.shields.io/badge/Ingress-Traefik%20v3-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://traefik.io)

> **Ingress URL:** `https://grafana.205hlab.com`  
> **Upstream Project:** [grafana/grafana](https://github.com/grafana/grafana)  
> **Category:** Observability & Telemetry

Grafana is the operational dashboard and visualization platform for the `205hlab` production homelab. It completes the **Full Grafana LGTM** stack—aggregating long-term metrics from Grafana Mimir (scraped by Grafana Alloy across host node exporters, container cAdvisor runtimes, PostgreSQL internals, Technitium DNS query statistics, OpenZFS pool storage, OpenWrt router throughput, and APC UPS power telemetry), centralized logs from Grafana Loki, and tail-sampled OpenTelemetry traces from Grafana Tempo. It features automated single sign-on (SSO) with fine-grained Role-Based Access Control (RBAC) powered by Authentik application entitlements.

---

## Architecture & Dependencies

```
[ Client Browser ]
        │ HTTPS (Cloudflare ACME TLS)
        ▼
[ Traefik Proxy (:443) ]
        │ Internal Docker Bridge (traefik_network)
        ▼
[ Grafana Container (:3000) ]
   ├── Generic OAuth / OIDC ──► Authentik Server (https://authentik.205hlab.com)
   ├── Metrics Data Source ──► Grafana Mimir (:9009/prometheus on monitoring_network)
   ├── Logs Data Source    ──► Grafana Loki (:3100 on monitoring_network)
   ├── Traces Data Source  ──► Grafana Tempo (:3200 on monitoring_network)
   └── Persistent Storage  ──► Named Volume: grafana-data (/var/lib/grafana)
```

- **Networks:**
  - `traefik_network` (external bridge): Receives routed HTTPS traffic from Traefik.
  - `monitoring_network` (external bridge): Direct communication with Grafana Mimir, Grafana Loki, Grafana Tempo, and internal exporters.
- **Resource Constraints:** Governed with `limits: cpus: '1.0'`, `memory: 2G`.
- **Storage:** Named volume `grafana_data` mapped to `/var/lib/grafana` for SQLite configuration state, users, and installed plugins.
- **Dashboard Backups & Version Control:** Version-controlled JSON dashboard exports organized by folder (`core`, `hardware`, `saas`, `logs`, `traces`) are maintained in the repository root at [`grafana-dashboards/`](../../grafana-dashboards/).
- **Declarative Unified Alerting:** 28 proactive alert rules (26 Mimir PromQL + 2 Loki LogQL), Discord/watchdog contact points, notification templates, and severity routing policies live under [`provisioning/alerting/`](provisioning/alerting/) and mount read-only at `/etc/grafana/provisioning/alerting`. All rules reside in a dedicated non-Git-Sync folder (`205hlab Alerts`) and are validated in CI via [`validate-alerts.yml`](../../.github/workflows/validate-alerts.yml).

---

## Authentik Integration (Method 1: Native OAuth2/OIDC)

Grafana integrates natively via Generic OAuth with Authentik using application entitlements to dynamically determine user roles (`Admin`, `Editor`, or `Viewer`).

### 1. Authentik Provider Setup
1. In the Authentik Admin Interface, navigate to **Applications** > **Providers** > **Create**.
2. Select **OAuth2/OpenID Connect Provider**:
   - **Name:** `Grafana Provider`
   - **Client Type:** `Confidential`
   - **Redirect URIs (Strict):** `https://grafana.205hlab.com/login/generic_oauth`
   - **Logout URI:** `https://grafana.205hlab.com/logout` (Front-channel logout)
   - **Signing Key:** Select your default certificate/signing key.
   - **Selected Scopes:**
     - `openid`
     - `profile`
     - `email`
     - `authentik default OAuth Mapping: Application Entitlements`
3. Click **Submit** and note the **Client ID** and **Client Secret**.

### 2. Authentik Application & Entitlements
1. Navigate to **Applications** > **Applications** > **Create**:
   - **Name:** `Grafana`
   - **Slug:** `grafana`
   - **Provider:** Select `Grafana Provider`.
2. Open the `Grafana` application and click the **Application entitlements** tab. Create three entitlements:
   - `Grafana Admins` → Bind to group `grafana_admins`
   - `Grafana Editors` → Bind to group `grafana_editors`
   - `Grafana Viewers` → Bind to group `grafana_viewers`

### 3. Container RBAC & OAuth Settings
These environment variables are pre-configured in `compose.yaml`:
```yaml
environment:
  - GF_AUTH_GENERIC_OAUTH_ENABLED=true
  - GF_AUTH_GENERIC_OAUTH_NAME=authentik
  - GF_AUTH_GENERIC_OAUTH_CLIENT_ID=${GRAFANA_OAUTH_CLIENT_ID}
  - GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET=${GRAFANA_OAUTH_CLIENT_SECRET}
  - GF_AUTH_GENERIC_OAUTH_SCOPES=openid profile email entitlements
  - GF_AUTH_GENERIC_OAUTH_AUTH_URL=https://authentik.205hlab.com/application/o/authorize/
  - GF_AUTH_GENERIC_OAUTH_TOKEN_URL=http://authentik-server:9000/application/o/token/
  - GF_AUTH_GENERIC_OAUTH_API_URL=http://authentik-server:9000/application/o/userinfo/
  - GF_AUTH_SIGNOUT_REDIRECT_URL=https://authentik.205hlab.com/application/o/grafana/end-session/
  - GF_AUTH_GENERIC_OAUTH_ROLE_ATTRIBUTE_PATH=contains(entitlements[*], 'Grafana Admins') && 'Admin' || contains(entitlements[*], 'Grafana Editors') && 'Editor' || 'Viewer'
  - GF_AUTH_OAUTH_AUTO_LOGIN=true
  - GF_SERVER_ROOT_URL=https://grafana.205hlab.com
```

> **RBAC Logic:** When a user logs in, Grafana evaluates the `entitlements` claim:
> - If the user has `Grafana Admins` → assigned **Admin** role.
> - If the user has `Grafana Editors` → assigned **Editor** role.
> - Otherwise → defaults safely to read-only **Viewer** role.

---

## Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain name | `205hlab.com` |
| `GRAFANA_OAUTH_ENABLED` | Enable generic OAuth SSO | `true` |
| `GRAFANA_OAUTH_AUTO_LOGIN` | Bypass default login prompt | `true` |
| `GRAFANA_OAUTH_CLIENT_ID` | Authentik OAuth2 Client ID | *(from Authentik provider)* |
| `GRAFANA_OAUTH_CLIENT_SECRET` | Authentik OAuth2 Client Secret | *(from Authentik provider)* |
| `GRAFANA_ALERTING_DIR` | Host directory containing `provisioning/alerting/*.yaml` | `/srv/config/grafana/alerting` |
| `GRAFANA_MIMIR_DS_UID` | UID of existing Grafana Mimir (Prometheus) datasource | *(from Grafana Data sources URL)* |
| `GRAFANA_LOKI_DS_UID` | UID of existing Grafana Loki datasource | *(from Grafana Data sources URL)* |
| `ALERT_DISCORD_CRITICAL_WEBHOOK_URL` | Discord webhook URL for `#p1-critical` (`critical` alerts, Dockhand vault secret) | *(secret)* |
| `ALERT_DISCORD_WARNING_WEBHOOK_URL` | Discord webhook URL for `#p2-warnings` (`warning`/default alerts, Dockhand vault secret) | *(secret)* |
| `ALERT_WATCHDOG_WEBHOOK_URL` | External HTTP `POST` deadman switch endpoint (e.g., Healthchecks.io ping URL or POST-to-GET bridge for `uptime-kuma-aux`) | `http://127.0.0.1:0` (disabled) |

---

## Deployment & First-Time Setup

> [!TIP]
> **Production GitOps CI/CD via Dockhand:**  
> In daily operations, this stack is deployed and maintained via **Dockhand** on the Ubuntu Server. Commits pushed to this repository are pulled automatically on a scheduled interval by Dockhand, triggering zero-downtime stack updates. (The auxiliary ASUS X540SA node running Home Assistant OS is connected via a **Hawser agent standard v0.2.52** for health observation and troubleshooting only).


1. **Provision Alerting Configs on Host (`/srv/config/grafana/alerting`)**:
   ```bash
   sudo mkdir -p /srv/config/grafana/alerting
   sudo curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/grafana/provisioning/alerting/{contact-points,policies,templates,rules-power,rules-storage-db,rules-platform-lgtm,rules-dns-ingress}.yaml \
     --output-dir /srv/config/grafana/alerting -O
   ```
   *(Or sync the `compose/grafana/provisioning/alerting/` directory via your Dockhand/GitOps host setup.)*

2. **Initialize Secrets & Environment**:
   ```bash
   cd compose/grafana
   cp example.env .env
   nano .env # Set FQDN, Authentik OAuth vars, GRAFANA_MIMIR_DS_UID, GRAFANA_LOKI_DS_UID, and both ALERT_DISCORD_*_WEBHOOK_URL secrets
   ```
   > **Finding Existing Datasource UIDs:** In Grafana, open **Connections → Data sources**, click your **Prometheus (Mimir)** and **Loki** datasources, and copy the UID segment from the browser URL (`/connections/datasources/edit/<UID>`).

3. **Start the Stack**:
   ```bash
   docker compose up -d
   ```

4. **Add Data Sources & Git Sync (UI)**:
   - Add **Prometheus (Mimir)** (`http://mimir:9009/prometheus`, Prometheus type: `Mimir`), **Loki** (`http://loki:3100`, with `TraceID` Derived Field), and **Tempo** (`http://tempo:3200`, with Trace to Logs) under **Connections → Data sources**.
   - Dashboards in [`grafana-dashboards/`](../../grafana-dashboards/) sync via Grafana 13 Git Sync.

5. **Verify SSO & Permissions**:
   Navigate to `https://grafana.205hlab.com`. Since `GF_AUTH_OAUTH_AUTO_LOGIN=true` is enabled, you are immediately routed through Authentik.
   - Users belonging to `grafana_admins` will have full Server Administration rights.
   - Users belonging to `grafana_editors` can build and edit dashboards.
   - All other authenticated users can browse and view dashboards without write privileges.

---

## Backup & Data Persistence

- **State Storage**: User preferences, local dashboards, and alerting rules reside in the `grafana_data` named volume (`/var/lib/grafana/grafana.db`).
- **Dashboard Synchronization**: Custom dashboards should be exported as JSON and committed to [`grafana-dashboards/`](../../grafana-dashboards/) for version-controlled disaster recovery.

---

## Healthcheck & Monitoring

- **Container Health**: Evaluated every 30s via `wget --spider http://localhost:3000/api/health`.
- **Prometheus Metrics**: Grafana internally exports runtime metrics at `:3000/metrics`.

---

## Unified Alerting (Mimir + Loki → Discord)

Grafana 13 Unified Alerting evaluates **28 provisioned alert rules** (`26` Mimir PromQL + `2` Loki LogQL) inside the dedicated non-Git-Sync **`205hlab Alerts`** folder and routes notifications via [`provisioning/alerting/`](provisioning/alerting/).

### Notification Routing & Hysteresis

| Severity / Category | Contact Point | Destination | `group_wait` | `group_interval` | `repeat_interval` | Behavior |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`category=watchdog`** | `205hlab-watchdog-webhook` | External `POST` deadman switch | `10s` | `1m` | `1m` | Continuous 1-minute heartbeat for `hlab-alert-watchdog`. Note: Uptime Kuma Push monitors expect HTTP `GET`; use a lightweight POST-to-GET bridge for `uptime-kuma-aux` or a Healthchecks.io ping URL (supports `POST` natively). |
| **`critical`** | `205hlab-discord-critical` | `#p1-critical` | `15s` | `2m` | `1h` | Immediate page for power loss, ZFS/PG corruption, target/node/router down, backup failure, drive temp `> 58C`, or TLS `< 14d`. |
| **`warning`** | `205hlab-discord-warning` | `#p2-warnings` | `1m` | `5m` | `12h` | Actionable capacity (`keepFiringFor: 5m`), saturation, 5xx, `SERVFAIL`, drive temp `> 52C`, or container restart alerts without noisy paging. |

### Alert Rule Catalog (28 Rules)

| Rule UID | Category | Severity | Backend | Condition & Hysteresis (`for:`) | Dashboard & Runbook |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `hlab-alert-ups-on-battery` | `power` | `critical` | Mimir | `ups_input_voltage < ups_input_transfer_low` (`30s`) | `hlab-hw-peanut-ups` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-ups-low-runtime` | `power` | `critical` | Mimir | `ups_battery_runtime < 600s` on battery (`1m`) | `hlab-hw-peanut-ups` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-ups-low-battery` | `power` | `critical` | Mimir | `ups_battery_charge < 70%` (`1m`) | `hlab-hw-peanut-ups` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-ups-input-voltage` | `power` | `warning` | Mimir | Online mains `< 205V` or `> 250V` (`2m`) | `hlab-hw-peanut-ups` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-zfs-pool-unhealthy` | `storage` | `critical` | Mimir | `zfs_pool_health > 0` (`1m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-zfs-zed-errors` | `storage` | `critical` | Loki | ZED/ZFS `journald` checksum/I/O errors in `15m` (`0s`) | `hlab-logs-platform-host` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-zfs-pool-capacity` | `storage` | `warning` | Mimir | `BinPool` allocated `> 85%` (`10m`, `keepFiringFor: 5m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-zfs-pool-capacity-critical` | `storage` | `critical` | Mimir | `BinPool` allocated `> 92%` (`10m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-host-disk-capacity` | `storage` | `warning` | Mimir | `/` or `/srv` filesystem `> 85%` (`30m`, `keepFiringFor: 5m`) | `hlab-hw-node-exporter` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-host-disk-capacity-critical` | `storage` | `critical` | Mimir | `/` or `/srv` filesystem `> 95%` (`5m`) | `hlab-hw-node-exporter` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-smart-sector-errors` | `storage` | `critical` | Mimir | Pending or uncorrectable S.M.A.R.T. sectors `> 0` (`5m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-smart-reallocated-rising` | `storage` | `warning` | Mimir | `Reallocated_Sector_Ct` `increase(...[24h]) > 0` (`10m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-smart-temp-warning` | `storage` | `warning` | Mimir | `smartctl_device_temperature > 52C` (`10m`, `keepFiringFor: 5m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-smart-temp-critical` | `storage` | `critical` | Mimir | `smartctl_device_temperature > 58C` (`5m`) | `hlab-hw-zfs` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-pg-checksum-failures` | `database` | `critical` | Mimir | `pg_stat_database_checksum_failures_total > 0` (`0s`) | `hlab-core-postgresql` · [`disaster-recovery.md`](../../docs/runbooks/disaster-recovery.md) |
| `hlab-alert-pg-conn-saturation` | `database` | `warning` | Mimir | PG18 used/max connections `> 85%` (`5m`) | `hlab-core-postgresql` · [`disaster-recovery.md`](../../docs/runbooks/disaster-recovery.md) |
| `hlab-alert-rustfs-offline-drives` | `storage` | `critical` | Mimir | RustFS erasure set offline drives `> 0` (`2m`) | `hlab-saas-rustfs` · [`disaster-recovery.md`](../../docs/runbooks/disaster-recovery.md) |
| `hlab-alert-core-target-down` | `platform` | `critical` | Mimir | Core/LGTM `up < 1` or `NoData` (`2m`) | `hlab-hw-node-exporter` · [`stack-upgrade-and-rollback.md`](../../docs/runbooks/stack-upgrade-and-rollback.md) |
| `hlab-alert-haos-node-down` | `platform` | `critical` | Mimir | `up{job="haos_node-exporter"} < 1` or `NoData` (`2m`) | `hlab-hw-node-exporter` · [`power-outage-and-storage-health.md`](../../docs/runbooks/power-outage-and-storage-health.md) |
| `hlab-alert-openwrt-router-down` | `network` | `critical` | Mimir | `up{job="openwrt"} < 1` or `NoData` (`2m`) | `hlab-hw-openwrt` · [`dns-failover-and-sync.md`](../../docs/runbooks/dns-failover-and-sync.md) |
| `hlab-alert-container-oom-memory` | `platform` | `warning` | Mimir | Container working set `> 90%` of limit (`5m`) | `hlab-core-cadvisor` · [`stack-upgrade-and-rollback.md`](../../docs/runbooks/stack-upgrade-and-rollback.md) |
| `hlab-alert-container-crashloop` | `platform` | `warning` | Mimir | Container start-time changes `> 2` in `15m` (`2m`) | `hlab-core-cadvisor` · [`stack-upgrade-and-rollback.md`](../../docs/runbooks/stack-upgrade-and-rollback.md) |
| `hlab-alert-databasus-backup-error` | `backup` | `critical` | Loki | `service=~"databasus.*"` `level="error"` in `15m` (`0s`) | `hlab-logs-platform-host` · [`disaster-recovery.md`](../../docs/runbooks/disaster-recovery.md) |
| `hlab-alert-watchdog` | `watchdog` | `info` | Mimir | Always-firing `vector(1)` deadman heartbeat (`0s`) | `hlab-hw-node-exporter` · [`stack-upgrade-and-rollback.md`](../../docs/runbooks/stack-upgrade-and-rollback.md) |
| `hlab-alert-technitium-node-down` | `dns` | `critical` | Mimir | `technitium_up < 1` (`2m`) | `hlab-core-technitium-dns` · [`dns-failover-and-sync.md`](../../docs/runbooks/dns-failover-and-sync.md) |
| `hlab-alert-technitium-servfail-spike` | `dns` | `warning` | Mimir | `SERVFAIL` rate `> 0.5/s` over `5m` (`5m`) | `hlab-core-technitium-dns` · [`dns-failover-and-sync.md`](../../docs/runbooks/dns-failover-and-sync.md) |
| `hlab-alert-traefik-5xx-spike` | `ingress` | `warning` | Mimir | Traefik service 5xx `> 10%` (`> 0.5` RPS) (`10m`, `keepFiringFor: 5m`) | `hlab-core-traefik` · [`iam-and-ingress-recovery.md`](../../docs/runbooks/iam-and-ingress-recovery.md) |
| `hlab-alert-traefik-tls-expiry` | `ingress` | `critical` | Mimir | ACME TLS cert remaining `< 14` days (`10m`) | `hlab-core-traefik` · [`iam-and-ingress-recovery.md`](../../docs/runbooks/iam-and-ingress-recovery.md) |

### Silencing & Synthetic Test Notification

- **Planned Maintenance Silences:** Open **Alerting → Silences → Add silence** in Grafana (`https://grafana.205hlab.com/alerting/silences`), set the maintenance window duration, and match on label `category` (e.g., `category=power` during a UPS battery test) or `alertname`. Provisioned rules and policies are read-only in the UI while silences remain editable at runtime.
- **Synthetic End-to-End Test (UI):** Navigate to **Alerting → Contact points**, click **Edit / Test** on `205hlab-discord-critical` (or `205hlab-discord-warning`), select **Custom** message, and click **Send test notification** to verify Discord webhook delivery and Go template rendering.
- **Synthetic End-to-End Test (CLI via Alertmanager API):**
  ```bash
  # Trigger a temporary 1-minute synthetic test alert inside Grafana's embedded Alertmanager
  docker exec grafana sh -c 'wget -qO- --header="Content-Type: application/json" \
    --post-data="[{\"labels\":{\"alertname\":\"SyntheticAlertTest\",\"severity\":\"warning\",\"category\":\"platform\"},\"annotations\":{\"summary\":\"Synthetic end-to-end Discord routing verification\",\"description\":\"Triggered manually to validate Grafana -> Discord pipeline.\",\"dashboard_url\":\"https://grafana.205hlab.com/d/hlab-hw-node-exporter\",\"runbook_url\":\"https://github.com/Dr20Ervin/205hlab/blob/main/docs/runbooks/stack-upgrade-and-rollback.md\"}}]" \
    http://localhost:3000/api/alertmanager/grafana/api/v2/alerts'
  ```
