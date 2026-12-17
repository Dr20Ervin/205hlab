# Grafana Alloy — Unified Telemetry Collector (Logs, Metrics & Traces)

[![Alloy](https://img.shields.io/badge/Alloy-v1.22.1-F46800?style=for-the-badge&logo=grafana&logoColor=white)](https://grafana.com/oss/alloy/)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20ForwardAuth-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../authentik/README.md)
[![Routing](https://img.shields.io/badge/Access-LAN--Only%20Split%20DNS-2ea44f?style=for-the-badge)](../technitium/README.md)
[![Metrics](https://img.shields.io/badge/Metrics-Mimir%20%3A9009-F46800?style=for-the-badge&logo=grafana&logoColor=white)](../mimir/README.md)

> **Web UI (Component Graph):** `https://alloy.internal.205hlab.com` *(LAN-only + Authentik ForwardAuth)*  
> **Cloudflare OTLP Endpoint:** `https://otlp-cf.205hlab.com/v1/logs` *(HTTPS + Traefik BasicAuth → `:14318`)*  
> **Internal Metrics Endpoint:** `http://alloy:12345/metrics` *(Docker `monitoring_network`)*  
> **Loki Target:** `http://loki:3100/loki/api/v1/push` (`5s` / `1MiB` batching)  
> **Mimir Target:** `http://mimir:9009/api/v1/push` (`remote_write`)  
> **Tempo Target:** `tempo:4317` (OTLP gRPC tail-sampled traces)  
> **Brand Icon:** `https://cdn.jsdelivr.net/gh/Dr20Ervin/205hlab@main/assets/icons/alloy.svg`  
> **Related Architecture:** [`ADR-010`](../../docs/adr/ADR-010-centralized-loki-alloy-logging.md) · [`ADR-011`](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md) · [`ADR-012`](../../docs/adr/ADR-012-lightweight-tempo-otel-tracing.md) · [`Grafana Loki`](../loki/README.md) · [`Grafana Mimir`](../mimir/README.md) · [`Grafana Tempo`](../tempo/README.md) · [`Grafana`](../grafana/README.md)

**Grafana Alloy** is the unified collector for `205hlab`'s Full LGTM stack. It loads split pipeline modules from `/etc/alloy/alloy.d/` (`common.alloy`, `targets.alloy`, `logs_traefik.alloy`, `logs_docker.alloy`, `logs_journald.alloy`, `logs_cloudflare.alloy`, `metrics_targets.alloy`, `metrics_scrape.alloy`, `traces_tempo.alloy`), enforces a strict 5-label low-cardinality log budget for [`compose/loki`](../loki/README.md), scrapes all 21 Prometheus metric targets for [`compose/mimir`](../mimir/README.md), and tail-samples OTLP traces for [`compose/tempo`](../tempo/README.md).

---

## Modular Pipeline Architecture (`/etc/alloy/alloy.d/`)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                         Curated Log Sources                             │
├─────────────────────────────────────────────────────────────────────────┤
│ 1. logs_traefik.alloy  ──► /var/log/traefik/access.log:ro (UTC JSON)   │
│ 2. logs_docker.alloy   ──► /var/run/docker.sock:ro (loki.enable=true)  │
│                            • RustFS filtered to warn/error/fatal only   │
│ 3. logs_journald.alloy   ──► /var/log/journal:ro (ssh, sudo, docker,    │
│                              zfs/zed, nut/upsmon, kernel)               │
│ 4. logs_cloudflare.alloy ──► OTLP HTTP (:14318) via Traefik BasicAuth   │
│                              (otlp-cf.<FQDN>/v1/logs → Loki normalized) │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼
                     [ targets.alloy (loki.write) ]
                       • 5s / 1 MiB batching
                       • host = constants.hostname (205hlab-ubuntu)
                                   │
                                   ▼
                     http://loki:3100/loki/api/v1/push

┌─────────────────────────────────────────────────────────────────────────┐
│                       Prometheus Metric Scrapes                         │
├─────────────────────────────────────────────────────────────────────────┤
│ • metrics_scrape.alloy ──► 21 targets (Node, cAdvisor, ZFS, PG18,       │
│                            Traefik, CrowdSec, Authentik, Dockhand,      │
│                            HAOS/HASS, OpenWrt, Loki, Alloy, Mimir,      │
│                            Tempo) • Secrets injected via sys.env()      │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼
                [ metrics_targets.alloy (prometheus.remote_write) ]
                  • queue_config: 10000 capacity / 4 shards / 2000 batch
                                   │
                                   ▼
                    http://mimir:9009/api/v1/push

┌─────────────────────────────────────────────────────────────────────────┐
│                    OpenTelemetry Traces (Tail-Sampled)                  │
├─────────────────────────────────────────────────────────────────────────┤
│ • traces_tempo.alloy   ──► OTLP gRPC (:4317) / HTTP (:4318)             │
│                            • Traefik v3.8.2 (gRPC :4317, sampleRate=1.0)│
│                            • Authentik 2026.11 (HTTP :4318, rate=1.0)   │
│                            • tail_sampling: 100% ERR / >500ms, 10% OK   │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼
                              tempo:4317
```

### Opt-In Container Contract & Cardinality Rules

- **Strict Opt-In (`loki.enable=true`):** Alloy drops all Docker containers unless `loki.enable=true` is explicitly set in their `compose.yaml` labels. High-volume media, DNS query, and utility containers (`jellyfin`, `servarr`, `qbittorrent`, `searxng`, `technitium`, `web-tools`, `wyoming`) are intentionally excluded to protect ADATA SU630 SSD endurance.
- **Currently Enabled Containers:** `traefik` (stdout errors), `crowdsec`, `authentik-server`, `authentik-worker`, `postgres`, `databasus`, `databasus-verifier`, and `rustfs` *(warn/error filtered)*.
- **Optional Label Override:** Add `loki.service=<name>` to override the default `com.docker.compose.service` label when needed.
- **5-Label Budget:** Streams use only `host`, `job`, `container`, `service`, and normalized `level` (`debug`, `info`, `warn`, `error`). High-cardinality JSON fields (`ClientHost`, `RequestPath`, `RouterName`, `User`) stay in the log line and are parsed at query time via LogQL `| json`.

---

## Host Prerequisites & Deployment

### Step 1 — Provision Config Modules on Ubuntu Server (`/srv/config/alloy`)

```bash
sudo mkdir -p /srv/config/alloy
for f in common.alloy targets.alloy logs_traefik.alloy logs_docker.alloy logs_journald.alloy logs_cloudflare.alloy metrics_targets.alloy metrics_scrape.alloy traces_tempo.alloy; do
  sudo curl -fsSL "https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/alloy/config/${f}" -o "/srv/config/alloy/${f}"
done
sudo chmod 0644 /srv/config/alloy/*.alloy
```

### Step 2 — Generate Cloudflare OTLP BasicAuth Credentials (`setup_secrets.sh`)

Run from your local clone (`compose/alloy/setup_secrets.sh`) or directly on the Ubuntu Server:

```bash
curl -fsSL https://raw.githubusercontent.com/Dr20Ervin/205hlab/main/compose/alloy/setup_secrets.sh | bash
```

Keep both outputs:
- Paste `CF_OTLP_BASICAUTH` **verbatim** (with single `$` signs — do **not** double-escape `$$` in Dockhand env vars; wrap in single quotes `'...'` only if using a manual `.env` file) into **`alloy`**'s Dockhand encrypted vault.
- Copy the printed `Authorization` header value (`Basic <base64>`) for Cloudflare in Step 3.

### Step 3 — Configure DNS, Authentik ForwardAuth & Cloudflare Destination

1. **Technitium DNS (`internal.205hlab.com`):** Add an `A` / `CNAME` record for `alloy.internal.205hlab.com` pointing to the Ubuntu Server LAN IP.
2. **Authentik (`https://authentik.205hlab.com`):** Create a **Proxy Provider (ForwardAuth single application)** for `https://alloy.internal.205hlab.com`, attach it to your Traefik embedded/outpost provider, and bind an admin access policy (e.g., `homelab_admins`).
3. **Cloudflare Public DNS & OTLP Destination:**
   - Add an `A` / `CNAME` record for `otlp-cf.205hlab.com` pointing to your public edge ingress (behind Traefik `websecure` `:443`).
   - In **Cloudflare Dashboard → Workers & Pages → Observability → Destinations → Add Destination (Logs)**:
     - **Endpoint URL:** `https://otlp-cf.205hlab.com/v1/logs`
     - **Custom Headers:** Name `Authorization`, Value `Basic <base64-from-Step-2>`

### Step 4 — Deploy `compose/alloy` (Dockhand GitOps)

Ensure [`compose/loki`](../loki/README.md), [`compose/mimir`](../mimir/README.md), and [`compose/tempo`](../tempo/README.md) are healthy first, then deploy `compose/alloy/compose.yaml` in **Dockhand** with:
- `FQDN=205hlab.com`
- `TZ=UTC`
- `ALLOY_CONFIG_DIR=/srv/config/alloy`
- `TRAEFIK_LOGS_DIR=/srv/logs/traefik`
- `DOCKHAND_API_KEY`, `HASS_API_TOKEN`, `HAOS_EXPORTER_USER`, `HAOS_EXPORTER_PASSWORD`, `CF_OTLP_BASICAUTH` *(encrypted in Dockhand vault)*

### Step 5 — Verify Readiness, Component Graph & OTLP Auth

```bash
# 1. Confirm Alloy HTTP readiness inside container
docker exec alloy bash -c "exec 3<>/dev/tcp/127.0.0.1/12345 && printf 'GET /-/ready HTTP/1.1\r\nHost: localhost\r\n\r\n' >&3 && head -n 1 <&3"

# 2. Check Loki log pushes & Mimir remote_write samples via Grafana container on monitoring_network
docker exec grafana wget -qO- http://alloy:12345/metrics | grep -E 'loki_write_sent_entries_total|prometheus_remote_storage_samples_total'

# 3. Verify Traefik BasicAuth label preserved single '$' characters and rejects unauthenticated requests (401)
docker inspect alloy --format '{{index .Config.Labels "traefik.http.middlewares.cf_otlp_auth.basicauth.users"}}' | cut -c1-24
curl -s -o /dev/null -w "%{http_code}\n" -X POST https://otlp-cf.205hlab.com/v1/logs
# Expected: 401; authenticated check with your header from Step 2 should return 200:
curl -fsS -o /dev/null -w "%{http_code}\n" -X POST -H "Authorization: Basic <base64>" -H "Content-Type: application/json" -d '{"resourceLogs":[]}' https://otlp-cf.205hlab.com/v1/logs
```

Open `https://alloy.internal.205hlab.com` (Authentik ForwardAuth) to inspect live component health and drop counters (`rustfs_info_filtered`).

---

## LogQL Quick Reference (Query-Time JSON Parsing)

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

## Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base domain for Traefik ForwardAuth router (`alloy.internal.<FQDN>`) | `205hlab.com` |
| `TZ` | Container timezone (UTC) | `UTC` |
| `ALLOY_CONFIG_DIR` | Host directory holding modular `*.alloy` pipeline files | `/srv/config/alloy` |
| `TRAEFIK_LOGS_DIR` | Host directory containing Traefik `access.log` | `/srv/logs/traefik` |
| `DOCKHAND_API_KEY` | Bearer token for scraping `dockhand:3000/metrics` | *(Dockhand vault secret)* |
| `HASS_API_TOKEN` | Long-lived Bearer token for Home Assistant `/api/prometheus` | *(Dockhand vault secret)* |
| `HAOS_EXPORTER_USER` | Basic-auth username for `x540sa.mngt.205hlab.com:9100` | *(Dockhand vault secret)* |
| `HAOS_EXPORTER_PASSWORD` | Basic-auth password for `x540sa.mngt.205hlab.com:9100` | *(Dockhand vault secret)* |
| `CF_OTLP_BASICAUTH` | BasicAuth pair (`cf-otlp:<bcrypt-hash>`) for `otlp-cf.<FQDN>/v1/logs` | *(generated via `setup_secrets.sh`)* |
