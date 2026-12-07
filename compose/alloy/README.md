# Grafana Alloy — Curated Opt-In Telemetry & Log Collector

[![Alloy](https://img.shields.io/badge/Alloy-v1.22.0-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com/oss/alloy/)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20ForwardAuth-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../authentik/README.md)
[![Routing](https://img.shields.io/badge/Access-LAN--Only%20Split%20DNS-2ea44f?style=for-the-badge)](../technitium/README.md)
[![Metrics](https://img.shields.io/badge/Metrics-Prometheus%20%3A12345-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)](../prometheus/README.md)

> **Web UI (Component Graph):** `https://alloy.internal.205hlab.com` *(LAN-only + Authentik ForwardAuth)*  
> **Internal Metrics Endpoint:** `http://alloy:12345/metrics` *(Docker `monitoring_network`)*  
> **Loki Target:** `http://loki:3100/loki/api/v1/push` (`5s` / `1MiB` batching)  
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/alloy.svg`  
> **Related Architecture:** [`ADR-010`](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [`Grafana Loki`](../loki/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Alloy** replaces deprecated Promtail as the modular log pipeline collector for `205hlab`. It loads split pipeline modules from `/etc/alloy/alloy.d/` (`common.alloy`, `targets.alloy`, `logs_traefik.alloy`, `logs_docker.alloy`, `logs_journald.alloy`), enforces a strict 5-label low-cardinality budget, and ships curated logs to [`compose/loki`](../loki/README.md).

---

## 🏗️ Modular Pipeline Architecture (`/etc/alloy/alloy.d/`)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                         Curated Log Sources                             │
├─────────────────────────────────────────────────────────────────────────┤
│ 1. logs_traefik.alloy  ──► /var/log/traefik/access.log:ro (UTC JSON)   │
│ 2. logs_docker.alloy   ──► /var/run/docker.sock:ro (loki.enable=true)  │
│                            • RustFS filtered to warn/error/fatal only   │
│ 3. logs_journald.alloy ──► /var/log/journal:ro (ssh, sudo, docker,      │
│                            zfs/zed, nut/upsmon, kernel)                 │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼
                     [ targets.alloy (loki.write) ]
                       • 5s / 1 MiB batching
                       • host = constants.hostname (205hlab-ubuntu)
                       • Checkpoints persisted in alloy-data (/var/lib/alloy/data)
                                   │
                                   ▼
                     `http://loki:3100/loki/api/v1/push`
```

### Opt-In Container Contract & Cardinality Rules

- **Strict Opt-In (`loki.enable=true`):** Alloy drops all Docker containers unless `loki.enable=true` is explicitly set in their `compose.yaml` labels. High-volume media, DNS query, and utility containers (`jellyfin`, `servarr`, `qbittorrent`, `searxng`, `technitium`, `web-tools`, `wyoming`) are intentionally excluded to protect ADATA SU630 SSD endurance.
- **Currently Enabled Containers:** `traefik` (stdout errors), `crowdsec`, `authentik-server`, `authentik-worker`, `postgres`, `databasus`, `databasus-verifier`, and `rustfs` *(warn/error filtered)*.
- **Optional Label Override:** Add `loki.service=<name>` to override the default `com.docker.compose.service` label when needed.
- **5-Label Budget:** Streams use only `host`, `job`, `container`, `service`, and normalized `level` (`debug`, `info`, `warn`, `error`). High-cardinality JSON fields (`ClientHost`, `RequestPath`, `RouterName`, `User`) stay in the log line and are parsed at query time via LogQL `| json`.

---

## 🚀 Host Prerequisites & Deployment

### Step 1 — Provision Config Modules on Ubuntu Server (`/srv/alloy/config`)

```bash
sudo mkdir -p /srv/alloy/config
for f in common.alloy targets.alloy logs_traefik.alloy logs_docker.alloy logs_journald.alloy; do
  sudo curl -fsSL "https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/alloy/config/${f}" -o "/srv/alloy/config/${f}"
done
sudo chmod 0644 /srv/alloy/config/*.alloy
```

### Step 2 — Add Split-Horizon DNS & Authentik ForwardAuth

1. **Technitium DNS (`internal.205hlab.com`):** Add an `A` / `CNAME` record for `alloy.internal.205hlab.com` pointing to the Ubuntu Server LAN IP.
2. **Authentik (`https://authentik.205hlab.com`):** Create a **Proxy Provider (ForwardAuth single application)** for `https://alloy.internal.205hlab.com`, attach it to your Traefik embedded/outpost provider, and bind an admin access policy (e.g., `homelab_admins`).

### Step 3 — Deploy `compose/alloy` (Dockhand GitOps)

Ensure [`compose/loki`](../loki/README.md) is healthy first, then deploy `compose/alloy/compose.yaml` in **Dockhand** with:
- `FQDN=205hlab.com`
- `TZ=UTC`
- `ALLOY_CONFIG_DIR=/srv/alloy/config`
- `TRAEFIK_LOGS_DIR=/srv/logs/traefik`

### Step 4 — Verify Readiness & Component Graph

```bash
# 1. Confirm Alloy HTTP readiness inside container
docker exec alloy bash -c "exec 3<>/dev/tcp/127.0.0.1/12345 && printf 'GET /-/ready HTTP/1.1\r\nHost: localhost\r\n\r\n' >&3 && head -n 1 <&3"

# 2. Check active Docker targets & metrics from Prometheus container
docker exec prometheus wget -qO- http://alloy:12345/metrics | grep loki_write_sent_entries_total
```

Open `https://alloy.internal.205hlab.com` (Authentik ForwardAuth) to inspect live component health and drop counters (`rustfs_info_filtered`).

---

## 🔍 LogQL Quick Reference (Query-Time JSON Parsing)

```logql
# Traefik 5xx / 4xx errors with client IP, host, path, and status
{job="traefik", level=~"warn|error"} | json | line_format "{{.DownstreamStatus}} {{.RequestMethod}} {{.RequestHost}}{{.RequestPath}} ip={{.ClientHost}}"

# Top routers by request rate (last 15m)
topk(10, sum by (RouterName) (rate({job="traefik"} | json [15m])))

# CrowdSec decisions & alerts
{job="docker", service="crowdsec"} |= "ban"

# PostgreSQL 18 errors / warnings
{job="docker", service="postgres", level=~"warn|error"}

# Databasus nightly backup & verifier runs
{job="docker", service=~"databasus.*"}

# Ubuntu host SSH, sudo, ZFS, and NUT UPS events
{job="journald", service=~"ssh|sshd|sudo|zed|zfs.*|nut.*|upsmon|kernel"}
```

---

## ⚙️ Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain for Traefik ForwardAuth router (`alloy.internal.<FQDN>`) | `205hlab.com` |
| `TZ` | Container timezone (UTC) | `UTC` |
| `ALLOY_CONFIG_DIR` | Host directory holding modular `*.alloy` pipeline files | `/srv/alloy/config` |
| `TRAEFIK_LOGS_DIR` | Host directory containing Traefik `access.log` | `/srv/logs/traefik` |
