# Scrutiny — S.M.A.R.T. Hard Drive Health Dashboard (Archived)

> [!NOTE]
> **Archived Stack (`2026-11-14` · `d51a0c4`):** This stack was retired in favor of the lightweight stateless [`smartctl-exporter`](../../../compose/prom-exporters/README.md) (`:9633`, scraped by [`compose/alloy/`](../../../compose/alloy/README.md) into [`compose/mimir/`](../../../compose/mimir/README.md)), eliminating Scrutiny's bundled InfluxDB database overhead (`1G` RAM cap + standalone `scrutiny-exporter` sidecar).

[![Scrutiny](https://img.shields.io/badge/Scrutiny-Omnibus%20(Archived)-6e7681?style=for-the-badge)](https://github.com/AnalogJ/scrutiny)
[![Auth](https://img.shields.io/badge/Auth-Authentik%20ForwardAuth-fd4b2d?style=for-the-badge&logo=authentik&logoColor=white)](../../../compose/authentik/README.md)
[![Ingress](https://img.shields.io/badge/Ingress-Traefik%20v3-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](../../../compose/traefik/README.md)

> **Historical Ingress URL:** `https://scrutiny.internal.205hlab.com` *(Internal LAN Only)*  
> **Historical Exporter Endpoint:** `http://scrutiny-exporter:9900` *(Docker `monitoring_network`)*  
> **Replacement:** [`compose/prom-exporters`](../../../compose/prom-exporters/README.md) (`smartctl-exporter` `:9633`)

**Scrutiny** provided web-based S.M.A.R.T. disk monitoring and InfluxDB historical wear tracking across the Ubuntu Server's four physical drives (`/dev/sda`–`/dev/sdd`) before being superseded by direct Prometheus `smartctl_exporter` scraping in Grafana.

---

## 🏗️ Historical Architecture

```text
[ /dev/sda..sdd + /run/udev:ro ]
              │ (SYS_RAWIO + SYS_ADMIN)
              ▼
[ scrutiny (master-omnibus :8080) ] ◄──── Authentik ForwardAuth + Traefik (scrutiny.internal.205hlab.com)
   • Bundled InfluxDB (/opt/scrutiny/influxdb)
   • Config (/opt/scrutiny/config)
              │
              ▼
[ scrutiny-exporter (:9900) ] ────► Legacy Prometheus (:9090)
```

- **Omnibus Image (`ghcr.io/analogj/scrutiny:master-omnibus`):** Ran web UI, collector, and InfluxDB in one container (`1.0 CPU / 1G RAM` limit) with `/dev/sda`–`/dev/sdd` device passthrough and `/run/udev:ro`.
- **Prometheus Bridge (`ghcr.io/jianyun8023/scrutiny-exporter:latest`):** Polled `http://scrutiny:8080` every `60s` (`0.2 CPU / 128M RAM` limit) to expose S.M.A.R.T. metrics on `:9900`.

---

## ⚙️ Historical Environment Configuration

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FQDN` | Base homelab domain for `scrutiny.internal.${FQDN}` router | `205hlab.com` |
| `TZ` | Container timezone | `UTC` |
