# Network & Security Dashboards (`network/`)

> **Folder UID:** `hlab-folder-network` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder holds metrics dashboards for `205hlab`'s networking, edge ingress, security, and identity services: reverse proxy ingress ([`traefik-ingress.json`](./traefik-ingress.json)), identity & access ([`authentik-overview.json`](./authentik-overview.json)), intrusion prevention ([`crowdsec-security.json`](./crowdsec-security.json)), split-horizon DNS ([`technitium-dns.json`](./technitium-dns.json)), OpenWrt routing ([`openwrt-router.json`](./openwrt-router.json)), and WAN speedtests ([`speedtest-wan.json`](./speedtest-wan.json)).

Dashboards use **RED + Saturation** for request-driven services (`Traefik`, `Authentik`, `Technitium`, `CrowdSec`) and **USE** for gateway resources (`OpenWrt`), with shared crosshairs (`Crosshair` / `graphTooltip: 1`), explicit units, and hidden datasource variables.

## Cross-Signal Navigation

```mermaid
flowchart LR
    TraefikM["Traefik — Edge Ingress<br/>(./traefik-ingress.json)"] -->|svc:traefik| SecLogs["Loki — Security & Ingress Logs<br/>(../logs/)"]
    AuthentikM["Authentik — Identity & Access<br/>(./authentik-overview.json)"] -->|svc:authentik| SecLogs
    SecLogs -->|trace_id Derived Field| TempoT["Traces (Tempo)<br/>(../traces/)"]
    TraefikM -->|svc:traefik| TempoT
    AuthentikM -->|svc:authentik| TempoT
```

- **Metrics to Logs:** Jump to [`Logs (Loki)`](../logs/) via the top-bar `Traefik LGTM` (`svc:traefik`) or `Authentik LGTM` (`svc:authentik`) dropdowns to inspect edge/auth logs within the active time window.
- **Metrics to Traces:** Jump to [`Traces (Tempo)`](../traces/) to inspect tail-sampled OTLP `Traefik → Authentik → PostgreSQL` waterfalls.
- **Peer Dashboards:** Use each dashboard's dropdown (`Edge Peers`, `Security Peers`, `Network Peers`) to switch to related metrics dashboards.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.4 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Key Metrics | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Traefik — Edge Ingress**](./traefik-ingress.json) | `hlab-net-traefik` | Mimir (`prometheus`) | RPS, 2xx/4xx/5xx error %, router latency, TLS cert expiry, open conns | `metrics`, `edge`, `network`, `community-tuned`, `production`, `svc:traefik` |
| [**Authentik — Identity & Access**](./authentik-overview.json) | `hlab-net-authentik` | Mimir (`prometheus`) | Auth/flow latency, outpost health, policy timing, task errors | `metrics`, `iam`, `security`, `community-tuned`, `production`, `svc:authentik` |
| [**CrowdSec — Intrusion Prevention**](./crowdsec-security.json) | `hlab-net-crowdsec` | Mimir (`prometheus`) | Active bans/decisions, parser throughput, bucket overflows, LAPI calls | `metrics`, `security`, `edge`, `community-tuned`, `production` |
| [**Technitium — DNS Resolution**](./technitium-dns.json) | `hlab-net-technitium-dns` | Mimir (`prometheus`) | QPS, cache hit %, blocklist yield, `SERVFAIL`/`REFUSED` rates | `metrics`, `network`, `security`, `community-tuned`, `production` |
| [**OpenWrt — Edge Router & Wi-Fi**](./openwrt-router.json) | `hlab-net-openwrt` | Mimir (`prometheus`) | AX6S CPU/RAM, per-VLAN throughput, NAT conntrack table, Wi-Fi station stats | `metrics`, `hardware`, `network`, `community-tuned`, `production` |
| [**Speedtest Tracker — WAN Telemetry**](./speedtest-wan.json) | `hlab-net-speedtest` | Mimir (`prometheus`) | 3-hour scheduled ISP download/upload Mbps, ping latency, jitter | `metrics`, `network`, `community-tuned`, `production` |
| [**Uptime Kuma — Synthetic Monitoring**](./uptime-kuma.json) | `hlab-net-uptime-kuma` | Mimir (`prometheus`) | Dual-node (`primary` + `aux`) monitor status, latency, TLS cert expiry | `metrics`, `network`, `custom`, `draft` |

## Dashboard Variables

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_PROMETHEUS` / `$datasource` | `datasource` (`prometheus`) | Hidden (`hideVariable` / `2`) | Resolves dynamically to Mimir 3.2 without hardcoded UIDs |
| `$instance` / `$server` / `$node` | `query` | Visible | Matches Alloy scrape labels (`authentik`, `crowdsec`, `technitium`, `openwrt`) |
| `$service` / `$entrypoint` | `query` | Visible | Matches Traefik service & entrypoint labels shared with ingress logs |
| `$node` / `$monitor` | `query` | Visible | Filters Uptime Kuma instances (`primary` / `aux`) and monitors in [`uptime-kuma.json`](./uptime-kuma.json) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`traefik-ingress.json`](./traefik-ingress.json) | Official Traefik Standalone (ID `17346`) | Normalized title/UID, hidden `$DS_PROMETHEUS`, added `svc:traefik` & `Edge Peers` links |
| [`authentik-overview.json`](./authentik-overview.json) | Community Authentik (ID `23043`) | Tuned for Authentik `:9300` scrapes, wired `svc:authentik` LGTM cross-navigation |
| [`crowdsec-security.json`](./crowdsec-security.json) | CrowdSec Metrics (ID `21419`) | Tuned for CrowdSec v1.7+ (`cs_bucket_instantiation_total`), `vector(0)` fallbacks, fixed LAPI columns |
| [`technitium-dns.json`](./technitium-dns.json) | Community Technitium DNS | Aligned dual-node scrape labels (primary + HAOS Catalog replica) |
| [`openwrt-router.json`](./openwrt-router.json) | Community OpenWrt Exporter | Tuned for Redmi AX6S VLAN interfaces & conntrack metrics (`openwrt.mngt.205hlab.com:9100`) |
| [`speedtest-wan.json`](./speedtest-wan.json) | Speedtest Tracker (ID `24608`) | Retained `now-30d` macro view matching 3-hour test cadence (`23 */3 * * *`) |

## Operational Runbooks & ADRs

- [**ADR-002: Unified Authentik IAM**](../../docs/adr/ADR-002-authentik-unified-iam.md) · [**ADR-003: Split-Horizon Technitium DNS**](../../docs/adr/ADR-003-split-horizon-technitium-dns.md) · [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: IAM & Ingress Recovery**](../../docs/runbooks/iam-and-ingress-recovery.md)
- [**Runbook: DNS Failover & Sync**](../../docs/runbooks/dns-failover-and-sync.md)
- [**Runbook: Stack Upgrade & Rollback**](../../docs/runbooks/stack-upgrade-and-rollback.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels (Grafana Git Sync does not manage them and deletes/recreates remove unbacked alert rules).
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-net-*`) as immutable once synced.
3. Omit `spec.id`, `spec.uid`, `spec.version`, and folder annotations (`grafana.app/folder`) from committed manifests.
