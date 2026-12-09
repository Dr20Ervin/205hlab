# Hardware & Infrastructure Dashboards (`hardware/`)

> **Folder UID:** `hlab-folder-hardware` · **Primary Backend:** Grafana Mimir 3.2 (`365d` RustFS S3) · **Collector:** Grafana Alloy v1.22

## Purpose & Scope

This folder hosts **USE (Utilization, Saturation, Errors)** metrics dashboards for `205hlab`'s physical compute, storage, networking, and power infrastructure: bare-metal hosts ([`node-exporter-host.json`](./node-exporter-host.json)), OpenZFS storage (`BinPool`) and S.M.A.R.T. health ([`zfs-storage.json`](./zfs-storage.json)), OpenWrt gateway routing ([`openwrt-router.json`](./openwrt-router.json)), and APC Back-UPS telemetry ([`apc-ups-power.json`](./apc-ups-power.json), [`peanut-nut-ups.json`](./peanut-nut-ups.json)).

### Hardware & Power Collector Boundaries

- **`apc-ups-power.json` vs. `peanut-nut-ups.json`:** Both monitor the physical `apc-950va` (APC Back-UPS XS 950U) connected to the decoupled **ASUS X540SA (HAOS)** node through distinct telemetry pipelines:
  - [`apc-ups-power.json`](./apc-ups-power.json) reads Home Assistant OS Prometheus integration entities (`hass` job) for unified smart-home power outage correlation.
  - [`peanut-nut-ups.json`](./peanut-nut-ups.json) reads direct **NUT `upsd` exporter** metrics from `compose/peanut` (`:8080/api/v1/metrics`, `peanut` job) including wattage, runtime, and utility cost estimation.
- **OpenZFS & Disk Health (`zfs-storage.json`):** Consumes `zfs-exporter` (`:9134`), `node-exporter` (`:9100`), and `smartctl-exporter` (`:9633`) metrics (which replaced retired Scrutiny).
- **Mimir `429` Query Protection (`node-exporter-host.json`):** Node Exporter Full (ID `1860`) ships with heavy diagnostic sections **collapsed by default** so Grafana defers non-essential panel queries until expanded, preventing fan-out spikes against Mimir `query_scheduler`.

## Triage & Cross-Signal Navigation

```mermaid
flowchart LR
    HostM["Linux Host — System Resources<br/>(./node-exporter-host.json)"] -->|svc:host| HostLogs["Loki — Platform & Host Logs<br/>(../logs/)"]
    ZFSM["OpenZFS — Pools & ARC Storage<br/>(./zfs-storage.json)"] -->|svc:host| HostLogs
    HostM -->|Power Peers| UPSM["APC UPS & PeaNUT<br/>(./apc-ups-power.json)"]
```

- **Metrics to Host Logs:** Jump to [`Logs (Loki)`](../logs/) via the top-bar `Host LGTM` (`svc:host`) dropdown to correlate ZFS `zed`, `nut/upsmon`, `docker`, `ssh`, and kernel `journald` events.
- **Lateral Peers:** Use `Hardware Peers` / `Power Peers` to pivot between host CPU/disk I/O, OpenZFS ARC stats, OpenWrt WAN/LAN traffic, and UPS battery telemetry.

## Dashboard Inventory

*(Relative `./` links open live dashboards inside Grafana 13.3 Git Sync and JSON manifests on GitHub.)*

| Dashboard | UID (`metadata.name`) | Datasource | Primary SLIs / Signals | Tags |
| :--- | :--- | :--- | :--- | :--- |
| [**Linux Host — System Resources**](./node-exporter-host.json) | `hlab-hw-node-exporter` | Mimir (`prometheus`) | CPU load/iowait, 32 GB DDR3 usage, SSD IOPS, TCP sockets, HAOS node stats | `metrics`, `hardware`, `compute`, `community-tuned`, `production`, `svc:host` |
| [**OpenZFS — Pools & ARC Storage**](./zfs-storage.json) | `hlab-hw-zfs` | Mimir (`prometheus`) | `BinPool` vdev health, ARC hit ratio, L2ARC, dataset compression, S.M.A.R.T. wear/temp | `metrics`, `hardware`, `storage`, `community-tuned`, `production`, `svc:host` |
| [**OpenWrt — Edge Router & Wi-Fi**](./openwrt-router.json) | `hlab-hw-openwrt` | Mimir (`prometheus`) | AX6S CPU/RAM, per-VLAN throughput, NAT conntrack table, Wi-Fi station stats | `metrics`, `hardware`, `network`, `community-tuned`, `production` |
| [**APC UPS — Power & Battery**](./apc-ups-power.json) | `hlab-hw-apc-ups` | Mimir (`prometheus`) | Battery charge %, AC input voltage, UPS load, runtime remaining (HAOS source) | `metrics`, `hardware`, `power`, `custom`, `production` |
| [**PeaNUT — NUT UPS Telemetry**](./peanut-nut-ups.json) | `hlab-hw-peanut-ups` | Mimir (`prometheus`) | Direct NUT `upsd` load watts, input/output voltage, nominal power, kWh cost | `metrics`, `hardware`, `power`, `community-tuned`, `production` |

## Variable Contracts

| Variable | Type | Visibility | Contract / Expected Label |
| :--- | :--- | :--- | :--- |
| `$DS_PROMETHEUS` / `$ds_prometheus` / `$datasource` | `datasource` (`prometheus`) | Hidden (`hideVariable`) | Resolves dynamically to Mimir 3.2 without hardcoded UIDs |
| `$instance` / `$job` / `$node` | `query` | Visible | Distinguishes `205hlab-ubuntu` (`node-exporter`), HAOS (`haos_node-exporter`), and OpenWrt |
| `$zpool` / `$dataset` / `$disk` | `query` | Visible | Filters `BinPool` ZFS datasets and `/dev/sda`–`/dev/sdd` S.M.A.R.T. metrics |
| `$device` | `query` | Visible | Selects `apc-950va` in [`peanut-nut-ups.json`](./peanut-nut-ups.json) |

## Upstream Provenance & Customizations

| Dashboard | Upstream Source / Provenance | Key `205hlab` Customizations |
| :--- | :--- | :--- |
| [`node-exporter-host.json`](./node-exporter-host.json) | Node Exporter Full (ID `1860`) | Renamed for kebab-case consistency, collapsed deep rows for Mimir, added `svc:host` links |
| [`zfs-storage.json`](./zfs-storage.json) | ZFS / Overview (ID `24987`) | Paired `zfs-exporter` + `smartctl-exporter`, wired `svc:host` LGTM navigation |
| [`openwrt-router.json`](./openwrt-router.json) | Community OpenWrt Exporter | Tuned for Redmi AX6S VLAN interfaces & conntrack metrics (`openwrt.mngt.205hlab.com:9100`) |
| [`apc-ups-power.json`](./apc-ups-power.json) | Custom Homelab (`205hlab`) | Built for HAOS NUT entity series (`hass` scrape job) |
| [`peanut-nut-ups.json`](./peanut-nut-ups.json) | `zephyr325/Grafana-for-PeaNUT` | Stripped spaces/legacy UID, hidden `$DS_PROMETHEUS`, set `Crosshair` tooltip sync |

## Operational Runbooks & ADRs

- [**ADR-005: Decouple Smart Home HAOS Appliance**](../../docs/adr/ADR-005-decouple-smart-home-haos-appliance.md) · [**ADR-011: Long-Term Mimir S3 Metrics**](../../docs/adr/ADR-011-long-term-mimir-s3-metrics.md)
- [**Runbook: Power Outage & Storage Health**](../../docs/runbooks/power-outage-and-storage-health.md)
- [**Runbook: DNS Failover & Sync**](../../docs/runbooks/dns-failover-and-sync.md)

## Maintenance & CI Validation

1. Store **dashboards and `_folder.json` manifests only** in this folder—never alert rules or library panels.
2. Keep filenames strictly lowercase ASCII kebab-case (`^[a-z0-9-]+\.json$`) and treat `metadata.name` (`hlab-hw-*`) as immutable once synced.
3. Keep secondary detail rows in [`node-exporter-host.json`](./node-exporter-host.json) collapsed to protect Mimir from burst queries.
